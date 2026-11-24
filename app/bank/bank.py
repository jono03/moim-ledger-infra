"""가람은행 테스트 서버 (가짜 은행). 실제 돈은 움직이지 않는다.

모임장부와는 별개의 서버다. 외부 기관 VPC에 따로 올라간다.
- /v1/...  : 모임장부가 연결 키(X-API-Key)로 부르는 API
- /sim/... : 시연용. 입금을 만들고 장애를 흉내 낸다(키 없음, 시연 화면 전용)

사용: BANK_DB=bank.db BANK_INITIAL_KEY=... uvicorn bank:app --port 8090
"""

import json
import logging
import os
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

DB_PATH = os.environ.get("BANK_DB", "bank.db")
INITIAL_KEY = os.environ.get("BANK_INITIAL_KEY")
# 이 고객(모임장부)이 등록한 호출 주소. 실제 은행 API의 IP 허용 목록 역할. 비어 있으면 구분하지 않는다
REGISTERED = {a.strip() for a in os.environ.get("BANK_REGISTERED_SOURCES", "").split(",") if a.strip()}
ACCOUNT = "900-12-345678"
HOLDER = "단국 산악부"
STATIC = Path(__file__).parent / "static"

log = logging.getLogger("bank.access")
_h = logging.StreamHandler()
_h.setFormatter(logging.Formatter("%(asctime)s %(name)s %(message)s"))
log.addHandler(_h)
log.setLevel(logging.INFO)
log.propagate = False

_lock = threading.Lock()
# /metrics용 카운터: (출발지 구분, 경로 묶음, 상태) → 횟수
_calls: dict[tuple[str, str, int], int] = {}


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def now() -> datetime:
    return datetime.now(timezone.utc)


def init() -> None:
    if not INITIAL_KEY:
        raise RuntimeError("BANK_INITIAL_KEY 환경 변수가 필요합니다")
    with _lock, db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tx (
              seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL,
              account TEXT NOT NULL, at TEXT NOT NULL, name TEXT NOT NULL, amount INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS keys (key TEXT PRIMARY KEY, active INTEGER NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS state (k TEXT PRIMARY KEY, v TEXT NOT NULL);
        """)
        if conn.execute("SELECT count(*) FROM keys").fetchone()[0] == 0:
            conn.execute("INSERT INTO keys VALUES (?, 1, ?)", (INITIAL_KEY, now().isoformat()))
            conn.execute("INSERT OR IGNORE INTO state VALUES ('mode', 'ok')")
            # 처음 입금 내역: 회원 7명의 회비, 이름이 다른 입금 1건, 금액이 다른 입금 1건
            seeded = [("김하늘", 30000, 300), ("박도윤", 30000, 473), ("한지우", 30000, 819),
                      ("강예린", 30000, 992), ("윤지호", 30000, 1165), ("장수아", 30000, 1338),
                      ("오세린", 30000, 1511), ("유나회비", 30000, 95), ("가을산행 참가비", 15000, 60 * 24 * 4)]
            for name, amount, minutes_ago in sorted(seeded, key=lambda s: -s[2]):
                at = (now() - timedelta(minutes=minutes_ago)).isoformat()
                conn.execute("INSERT INTO tx (id, account, at, name, amount) VALUES (?, ?, ?, ?, ?)",
                             ("tx_" + secrets.token_hex(6), ACCOUNT, at, name, amount))


init()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


def mode() -> str:
    with db() as conn:
        return conn.execute("SELECT v FROM state WHERE k = 'mode'").fetchone()[0]


@app.middleware("http")
async def access(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    if request.url.path.startswith("/v1/"):
        # 출발지는 TCP 주소로만 판단한다(X-Forwarded-For는 누구나 꾸밀 수 있음)
        src = request.client.host if request.client else "-"
        cls = "registered" if not REGISTERED or src in REGISTERED else "unregistered"
        k = (cls, "keys" if "/keys/" in request.url.path else "transactions", response.status_code)
        with _lock:
            _calls[k] = _calls.get(k, 0) + 1
    if request.url.path.startswith(("/v1/", "/sim/")):
        key = request.headers.get("x-api-key")
        log.info(json.dumps({
            "ip": request.headers.get("x-forwarded-for", request.client.host if request.client else "-"),
            "key": key[:6] + "…" if key else None,  # 키 전체는 남기지 않는다
            "method": request.method, "path": request.url.path, "status": response.status_code,
            "ms": round((time.perf_counter() - start) * 1000, 1),
        }, ensure_ascii=False))
    return response


@app.exception_handler(HTTPException)
async def http_error(_request, exc: HTTPException):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


def check_key(key: str | None) -> None:
    if not key:
        raise HTTPException(401, "연결 키가 없습니다")
    with db() as conn:
        row = conn.execute("SELECT active FROM keys WHERE key = ?", (key,)).fetchone()
    if row is None or not row["active"]:
        raise HTTPException(401, "유효하지 않은 연결 키입니다")


def simulate_state() -> None:
    m = mode()
    if m == "down":
        raise HTTPException(503, "은행 서버 점검 중")
    if m == "slow":
        time.sleep(3)


@app.get("/health")
def health():
    return {"status": "ok", "mode": mode()}


@app.get("/metrics")
def metrics():
    """Prometheus 형식. 등록되지 않은 주소에서 연결 키로 호출하면 unregistered로 센다."""
    from fastapi.responses import PlainTextResponse
    lines = ["# TYPE bank_api_requests_total counter"]
    with _lock:
        for (cls, kind, status), n in sorted(_calls.items()):
            lines.append(f'bank_api_requests_total{{source="{cls}",api="{kind}",status="{status}"}} {n}')
    return PlainTextResponse("\n".join(lines) + "\n")


# ---------- 모임장부가 쓰는 API ----------

@app.get("/v1/accounts/{account}/transactions")
def transactions(account: str, after: int = 0, x_api_key: str | None = Header(None)):
    check_key(x_api_key)
    simulate_state()
    with db() as conn:
        rows = conn.execute(
            "SELECT seq, id, at, name, amount FROM tx WHERE account = ? AND seq > ? ORDER BY seq LIMIT 500",
            (account, after),
        ).fetchall()
    return {"account": account, "transactions": [dict(r) for r in rows]}


@app.post("/v1/keys/rotate")
def rotate(x_api_key: str | None = Header(None)):
    check_key(x_api_key)
    simulate_state()
    new_key = "garam_" + secrets.token_urlsafe(24)
    with _lock, db() as conn:
        conn.execute("UPDATE keys SET active = 0")
        conn.execute("INSERT INTO keys VALUES (?, 1, ?)", (new_key, now().isoformat()))
    return {"key": new_key}


# ---------- 시연 화면용 ----------

class Deposit(BaseModel):
    name: str = ""
    amount: str | int = ""


class Batch(BaseModel):
    names: list[str] = []
    amount: str | int = ""


class Mode(BaseModel):
    state: str


def amount_of(v) -> int:
    try:
        n = int(str(v))
    except ValueError:
        n = 0
    if n < 1:
        raise HTTPException(400, "금액은 1원 이상의 정수로 입력하세요")
    return n


def add_tx(conn, name: str, amount: int) -> None:
    conn.execute("INSERT INTO tx (id, account, at, name, amount) VALUES (?, ?, ?, ?, ?)",
                 ("tx_" + secrets.token_hex(6), ACCOUNT, now().isoformat(), name, amount))


@app.get("/sim/status")
def status():
    with db() as conn:
        rows = conn.execute("SELECT name, amount, at FROM tx ORDER BY seq DESC LIMIT 6").fetchall()
    return {"state": mode(), "accounts": [{"account": ACCOUNT, "holder": HOLDER}], "tx": [dict(r) for r in rows]}


@app.post("/sim/deposit")
def deposit(body: Deposit):
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "입금자명을 입력하세요")
    amount = amount_of(body.amount)
    with _lock, db() as conn:
        add_tx(conn, name, amount)
    return {}


@app.post("/sim/deposits")
def deposits(body: Batch):
    names = [n.strip() for n in body.names if n.strip()]
    if not names:
        raise HTTPException(400, "입금자명을 한 줄에 한 명씩 입력하세요")
    amount = amount_of(body.amount)
    with _lock, db() as conn:
        for n in names:
            add_tx(conn, n, amount)
    return {"count": len(names)}


@app.post("/sim/state")
def set_state(body: Mode):
    if body.state not in ("ok", "slow", "down"):
        raise HTTPException(400, "알 수 없는 상태입니다")
    with _lock, db() as conn:
        conn.execute("UPDATE state SET v = ? WHERE k = 'mode'", (body.state,))
    return {}


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
