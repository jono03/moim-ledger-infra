"""모임장부 API 서버.

응답 모양은 프론트 api.js가 기대하는 것과 같다. 규칙(대조, 잔액, 권한)도 api.js와 같다.
"""

import json
import logging
import threading
import time
from contextlib import asynccontextmanager
from datetime import date

import bcrypt
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel

from . import config, sessions
from .db import pool, tx
from .reconcile import BankUnavailable, pull, rotate_key

COOKIE = "moim_sid"

access_log = logging.getLogger("moim.access")
app_log = logging.getLogger("moim")

_handler = logging.StreamHandler()
_handler.setFormatter(logging.Formatter("%(asctime)s %(name)s %(message)s"))
for _lg in (access_log, app_log):
    _lg.setLevel(logging.INFO)
    if not _lg.handlers:
        _lg.addHandler(_handler)
access_log.propagate = False

REQUESTS = Counter("moim_http_requests_total", "HTTP 요청 수", ["method", "route", "status"])
LATENCY = Histogram("moim_http_request_seconds", "HTTP 응답 시간", ["method", "route"])
SYNC_RUNS = Counter("moim_bank_sync_total", "은행 조회 횟수", ["result"])


# ---------- 은행 주기 조회 (앱 서버 여러 대 중 한 대만) ----------

def sync_loop(stop: threading.Event) -> None:
    # 서버가 뜨자마자 한 번, 그다음부터 주기마다
    first = True
    while first or not stop.wait(config.SYNC_INTERVAL):
        first = False
        try:
            if not sessions.try_lock("bank-sync", config.SYNC_INTERVAL - 1):
                continue
            pull()
            SYNC_RUNS.labels("ok").inc()
        except BankUnavailable:
            SYNC_RUNS.labels("bank_fail").inc()
        except Exception:  # 다음 주기에 다시 시도
            SYNC_RUNS.labels("error").inc()
            app_log.exception("bank sync failed")


@asynccontextmanager
async def lifespan(_app):
    pool.open()
    stop = threading.Event()
    t = threading.Thread(target=sync_loop, args=(stop,), daemon=True)
    t.start()
    yield
    stop.set()
    pool.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


# ---------- 접근 기록: 언제, 누가, 어디서, 무엇을 ----------

def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "-"


@app.middleware("http")
async def access(request: Request, call_next):
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        # 처리하지 못한 예외도 500으로 세고 기록한다. 안 그러면 5xx 지표와 접근 로그에서 빠진다
        logging.getLogger("moim.error").exception("처리 중 오류: %s %s", request.method, request.url.path)
        response = JSONResponse({"detail": "서버 오류"}, status_code=500)
    elapsed = time.perf_counter() - start
    route = request.scope.get("route")
    route_path = getattr(route, "path", "other")
    if route_path not in ("/metrics",):
        REQUESTS.labels(request.method, route_path, response.status_code).inc()
        LATENCY.labels(request.method, route_path).observe(elapsed)
        access_log.info(json.dumps({
            "node": config.NODE_NAME,
            "ip": client_ip(request),
            "user": getattr(request.state, "user_id", None),
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "ms": round(elapsed * 1000, 1),
        }, ensure_ascii=False))
    return response


@app.exception_handler(HTTPException)
async def http_error(_request, exc: HTTPException):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


# ---------- 인증 ----------

def current_user(request: Request) -> dict:
    user_id = sessions.get(request.cookies.get(COOKIE))
    if user_id is None:
        raise HTTPException(401, "로그인이 필요합니다")
    with pool.connection() as conn:
        user = conn.execute("SELECT id, name, role FROM users WHERE id = %s", (user_id,)).fetchone()
    if user is None:
        raise HTTPException(401, "로그인이 필요합니다")
    request.state.user_id = user["id"]
    return user


def treasurer(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "treasurer":
        raise HTTPException(403, "총무만 할 수 있는 작업입니다")
    return user


# ---------- 공통 계산 ----------

def mask(account: str) -> str:
    parts = account.split("-")
    if len(parts) != 3:
        return account
    a, b, c = parts
    return f"{a}-{'*' * len(b)}-{'*' * (len(c) - 4)}{c[-4:]}"


def iso(v):
    return v.isoformat() if v is not None else None


def money(conn) -> dict:
    row = conn.execute(
        """SELECT (SELECT count(*) FROM payments) * (SELECT amount FROM club WHERE id = 1) AS income,
                  (SELECT coalesce(sum(amount), 0) FROM expenses WHERE NOT canceled) AS spent"""
    ).fetchone()
    return {"income": row["income"], "spent": row["spent"], "balance": row["income"] - row["spent"]}


def bank_view(conn) -> dict:
    b = conn.execute("SELECT * FROM bank_link WHERE id = 1").fetchone()
    return {
        "bank": b["bank"], "account": mask(b["account"]), "holder": b["holder"],
        "keyRotatedAt": iso(b["key_rotated_at"]), "status": b["status"],
        "lastSyncAt": iso(b["last_sync_at"] or b["key_rotated_at"]),
    }


def expense_view(e: dict) -> dict:
    return {
        "id": e["id"], "date": e["date"].isoformat(), "title": e["title"], "category": e["category"],
        "amount": e["amount"], "memo": e["memo"], "createdBy": e["created_by"], "canceled": e["canceled"],
    }


def recent_expenses(conn, n: int = 3) -> list:
    rows = conn.execute(
        "SELECT * FROM expenses WHERE NOT canceled ORDER BY date DESC, id DESC LIMIT %s", (n,)
    ).fetchall()
    return [expense_view(e) for e in rows]


def log_change(conn, who: str, text: str) -> None:
    conn.execute("INSERT INTO changes (who, text) VALUES (%s, %s)", (who, text))


def won(n: int) -> str:
    return f"{n:,}원"


# ---------- 상태 확인과 지표 ----------

@app.get("/health")
def health():
    try:
        with pool.connection() as conn:
            conn.execute("SELECT 1")
        sessions.r.ping()
    except Exception as e:  # 로드 밸런서·Nginx가 이 응답으로 이 서버를 뺀다
        return JSONResponse({"status": "fail", "error": type(e).__name__}, status_code=503)
    return {"status": "ok", "node": config.NODE_NAME}


@app.get("/metrics")
def metrics():
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ---------- 로그인 ----------

class LoginBody(BaseModel):
    loginId: str = ""
    password: str = ""


@app.post("/api/login")
def login(body: LoginBody, request: Request, response: Response):
    if not body.loginId.strip():
        raise HTTPException(400, "아이디를 입력하세요")
    if not body.password:
        raise HTTPException(400, "비밀번호를 입력하세요")
    ip = client_ip(request)
    if sessions.login_blocked(ip):
        raise HTTPException(429, "로그인 실패가 많아 잠시 막혔습니다. 몇 분 뒤 다시 시도하세요")
    with pool.connection() as conn:
        user = conn.execute(
            "SELECT id, name, role, password_hash FROM users WHERE login_id = %s", (body.loginId.strip(),)
        ).fetchone()
    if user is None or not bcrypt.checkpw(body.password.encode(), user["password_hash"].encode()):
        sessions.login_failed(ip)
        raise HTTPException(401, "아이디 또는 비밀번호가 맞지 않습니다")
    sessions.login_ok(ip)
    token = sessions.create(user["id"])
    response.set_cookie(COOKIE, token, httponly=True, secure=config.COOKIE_SECURE, samesite="lax",
                        max_age=config.SESSION_TTL, path="/")
    request.state.user_id = user["id"]
    return {"id": user["id"], "name": user["name"], "role": user["role"]}


@app.post("/api/logout")
def logout(request: Request, response: Response):
    sessions.delete(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/")
    return {}


@app.get("/api/me")
def me(user: dict = Depends(current_user)):
    with pool.connection() as conn:
        club = conn.execute("SELECT name FROM club WHERE id = 1").fetchone()
    return {"id": user["id"], "name": user["name"], "role": user["role"], "club": club["name"]}


# ---------- 총무: 회비 현황 ----------

@app.get("/api/dashboard")
def dashboard(_user: dict = Depends(treasurer)):
    with pool.connection() as conn:
        club = conn.execute("SELECT * FROM club WHERE id = 1").fetchone()
        rows = conn.execute(
            """SELECT u.id, u.name, u.student_id, p.method, p.at
               FROM users u LEFT JOIN payments p ON p.user_id = u.id"""
        ).fetchall()
        review = conn.execute("SELECT count(*) AS n FROM deposits WHERE status = 'review'").fetchone()["n"]
        expense_count = conn.execute("SELECT count(*) AS n FROM expenses WHERE NOT canceled").fetchone()["n"]
        members = sorted(
            ({"userId": r["id"], "name": r["name"], "studentId": r["student_id"], "paid": r["method"] is not None,
              "method": r["method"], "at": iso(r["at"])} for r in rows),
            key=lambda m: (m["paid"], m["name"]),
        )
        paid = sum(1 for m in members if m["paid"])
        return {
            "dues": {"title": club["title"], "amount": club["amount"], "dueDate": club["due_date"].isoformat()},
            "members": members, "paidCount": paid, "total": len(members),
            "collected": paid * club["amount"], "goal": len(members) * club["amount"],
            "expenseCount": expense_count, "recentExpenses": recent_expenses(conn),
            "bank": {**bank_view(conn), "reviewCount": review},
            **money(conn),
        }


@app.post("/api/members/{user_id}/pay")
def mark_paid(user_id: int, user: dict = Depends(treasurer)):
    with tx() as conn:
        target = conn.execute("SELECT name FROM users WHERE id = %s", (user_id,)).fetchone()
        if target is None:
            raise HTTPException(404, "회원이 아닙니다")
        row = conn.execute(
            "INSERT INTO payments (user_id, method) VALUES (%s, 'manual') ON CONFLICT DO NOTHING RETURNING user_id",
            (user_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(409, "이미 납부 처리된 회원입니다")
        log_change(conn, user["name"], f"수동 납부 처리: {target['name']}")
    return {}


# ---------- 총무: 입금 대조 ----------

@app.post("/api/deposits/sync")
def sync(_user: dict = Depends(treasurer)):
    try:
        result = pull()
        SYNC_RUNS.labels("ok").inc()
        return result
    except BankUnavailable:
        SYNC_RUNS.labels("bank_fail").inc()
        raise HTTPException(502, "은행이 응답하지 않습니다. 마지막으로 가져온 내역을 보여 줍니다")


@app.get("/api/reconcile")
def reconcile_view(_user: dict = Depends(treasurer)):
    with pool.connection() as conn:
        deps = conn.execute(
            """SELECT d.*, u.name AS user_name FROM deposits d LEFT JOIN users u ON u.id = d.user_id
               ORDER BY d.at DESC, d.id DESC LIMIT 60"""
        ).fetchall()
        unpaid = conn.execute(
            "SELECT id, name FROM users WHERE id NOT IN (SELECT user_id FROM payments) ORDER BY name"
        ).fetchall()
        counts = conn.execute(
            "SELECT count(*) FILTER (WHERE status = 'matched') AS auto, count(*) FILTER (WHERE status = 'review') AS review FROM deposits"
        ).fetchone()
        out = []
        for d in deps:
            item = {
                "id": d["id"], "txId": d["tx_id"], "at": iso(d["at"]), "name": d["name"], "amount": d["amount"],
                "status": d["status"], "reason": d["reason"], "userId": d["user_id"], "userName": d["user_name"],
            }
            if d["status"] == "review":
                cands = [{"userId": u["id"], "name": u["name"], "likely": u["name"][1:] in d["name"]} for u in unpaid]
                item["candidates"] = sorted(cands, key=lambda c: (not c["likely"], c["name"]))
            out.append(item)
        return {"bank": bank_view(conn), "autoCount": counts["auto"], "reviewCount": counts["review"], "deposits": out}


class ConfirmBody(BaseModel):
    userId: int | None = None


@app.post("/api/deposits/{deposit_id}/confirm")
def confirm(deposit_id: int, body: ConfirmBody, user: dict = Depends(treasurer)):
    if not body.userId:
        raise HTTPException(400, "회원을 고르세요")
    with tx() as conn:
        dep = conn.execute("SELECT * FROM deposits WHERE id = %s FOR UPDATE", (deposit_id,)).fetchone()
        if dep is None or dep["status"] != "review":
            raise HTTPException(409, "이미 처리된 입금입니다")
        target = conn.execute("SELECT name FROM users WHERE id = %s", (body.userId,)).fetchone()
        if target is None:
            raise HTTPException(404, "회원이 아닙니다")
        row = conn.execute(
            """INSERT INTO payments (user_id, method, deposit_id) VALUES (%s, 'confirmed', %s)
               ON CONFLICT DO NOTHING RETURNING user_id""",
            (body.userId, deposit_id),
        ).fetchone()
        if row is None:
            raise HTTPException(409, "이미 납부 처리된 회원입니다")
        conn.execute(
            "UPDATE deposits SET status = 'matched', reason = '총무 확정', user_id = %s WHERE id = %s",
            (body.userId, deposit_id),
        )
        log_change(conn, user["name"], f"입금 확정: \"{dep['name']}\" {won(dep['amount'])} → {target['name']}")
    return {}


@app.post("/api/deposits/{deposit_id}/ignore")
def ignore(deposit_id: int, user: dict = Depends(treasurer)):
    with tx() as conn:
        dep = conn.execute("SELECT * FROM deposits WHERE id = %s FOR UPDATE", (deposit_id,)).fetchone()
        if dep is None or dep["status"] != "review":
            raise HTTPException(409, "이미 처리된 입금입니다")
        conn.execute("UPDATE deposits SET status = 'ignored', reason = '총무가 회비 아님으로 처리' WHERE id = %s", (deposit_id,))
        log_change(conn, user["name"], f"입금 제외: \"{dep['name']}\" {won(dep['amount'])}")
    return {}


@app.post("/api/bank/rotate-key")
def rotate(user: dict = Depends(treasurer)):
    try:
        rotate_key()
    except BankUnavailable:
        raise HTTPException(502, "은행이 응답하지 않아 키를 교체하지 못했습니다")
    with tx() as conn:
        log_change(conn, user["name"], "은행 연결 키 교체")
    return {}


# ---------- 장부 ----------

@app.get("/api/ledger")
def ledger(user: dict = Depends(current_user)):
    with pool.connection() as conn:
        expenses = conn.execute("SELECT * FROM expenses ORDER BY date DESC, id DESC").fetchall()
        changes = conn.execute("SELECT at, who, text FROM changes ORDER BY at DESC, id DESC LIMIT 30").fetchall()
        member_count = conn.execute("SELECT count(*) AS n FROM users").fetchone()["n"]
        return {
            "canEdit": user["role"] == "treasurer", "memberCount": member_count, **money(conn),
            "expenses": [expense_view(e) for e in expenses],
            "changes": [{"at": iso(c["at"]), "who": c["who"], "text": c["text"]} for c in changes],
        }


class ExpenseBody(BaseModel):
    date: str = ""
    title: str = ""
    category: str = "기타"
    amount: str | int = ""
    memo: str = ""


@app.post("/api/expenses")
def add_expense(body: ExpenseBody, user: dict = Depends(treasurer)):
    if not body.date:
        raise HTTPException(400, "날짜를 고르세요")
    try:
        d = date.fromisoformat(body.date)
    except ValueError:
        raise HTTPException(400, "날짜 형식이 맞지 않습니다")
    if d > date.today():
        raise HTTPException(400, "미래 날짜의 지출은 기록할 수 없습니다")
    title = body.title.strip()
    if not title:
        raise HTTPException(400, "내용을 입력하세요")
    try:
        amount = int(str(body.amount))
    except ValueError:
        amount = 0
    if amount < 1:
        raise HTTPException(400, "금액은 1원 이상의 정수로 입력하세요")
    category = body.category if body.category in ("행사", "운영", "홍보", "기타") else "기타"
    with tx() as conn:
        conn.execute("LOCK TABLE expenses IN SHARE ROW EXCLUSIVE MODE")  # 동시 기록으로 잔액을 넘지 않게
        balance = money(conn)["balance"]
        if amount > balance:
            raise HTTPException(400, f"잔액({won(balance)})보다 큰 지출은 기록할 수 없습니다")
        row = conn.execute(
            """INSERT INTO expenses (date, title, category, amount, memo, created_by)
               VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
            (d, title, category, amount, body.memo.strip(), user["name"]),
        ).fetchone()
        log_change(conn, user["name"], f"지출 기록: {title} {won(amount)}")
    return {"id": row["id"]}


@app.post("/api/expenses/{expense_id}/cancel")
def cancel_expense(expense_id: int, user: dict = Depends(treasurer)):
    with tx() as conn:
        e = conn.execute(
            "UPDATE expenses SET canceled = true WHERE id = %s AND NOT canceled RETURNING title, amount", (expense_id,)
        ).fetchone()
        if e is None:
            raise HTTPException(404, "취소할 수 없는 지출입니다")
        log_change(conn, user["name"], f"지출 취소: {e['title']} {won(e['amount'])}")
    return {}


# ---------- 회원: 내 회비 ----------

@app.get("/api/my")
def my_page(user: dict = Depends(current_user)):
    with pool.connection() as conn:
        club = conn.execute("SELECT * FROM club WHERE id = 1").fetchone()
        b = conn.execute("SELECT bank, account, holder FROM bank_link WHERE id = 1").fetchone()
        p = conn.execute("SELECT at FROM payments WHERE user_id = %s", (user["id"],)).fetchone()
        counts = conn.execute(
            "SELECT (SELECT count(*) FROM users) AS total, (SELECT count(*) FROM payments) AS paid"
        ).fetchone()
        return {
            "name": user["name"], "club": club["name"],
            "account": {"bank": b["bank"], "account": b["account"], "holder": b["holder"]},
            "dues": {"title": club["title"], "amount": club["amount"], "dueDate": club["due_date"].isoformat(),
                     "paid": p is not None, "paidAt": iso(p["at"]) if p else None},
            "balance": money(conn)["balance"],
            "progress": {"total": counts["total"], "paid": counts["paid"]},
            "recentExpenses": recent_expenses(conn),
        }


# 로컬 개발용: 화면 파일을 같은 주소에서 내보낸다(쿠키가 같은 출처에서 동작하도록).
if config.STATIC_DIR:
    app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="static")
