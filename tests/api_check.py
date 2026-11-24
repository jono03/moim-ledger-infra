"""모임장부 서버 규칙 점검. 프론트 가짜 API 때 쓰던 31개 점검을 실제 서버 상대로 돌린다.

사용: MOIM_SEED_PASSWORD=... python tests/api_check.py [앱 주소] [은행 주소]
처음 데이터 상태(seed --reset 직후)에서 돌려야 한다. 마지막에 로그인 실패 제한을 시험하므로
끝난 뒤 5분 동안은 같은 주소에서 로그인이 막힌다.
"""

import os
import sys
from datetime import date, timedelta

import httpx

APP = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
BANK = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8090"
PW = os.environ["MOIM_SEED_PASSWORD"]
VERIFY = os.environ.get("MOIM_TLS_VERIFY", "true") == "true"

fails = 0


def check(label, resp, want_status, want_text=None):
    global fails
    ok = resp.status_code == want_status and (want_text is None or want_text in resp.text)
    if not ok:
        fails += 1
    print("PASS" if ok else "FAIL", label, "→", resp.status_code, resp.text[:100])
    return resp


def client():
    return httpx.Client(base_url=APP, timeout=15, verify=VERIFY)


bank = httpx.Client(base_url=BANK, timeout=15, verify=VERIFY)
anon, mem, tr = client(), client(), client()

check("로그인 없이 현황", anon.get("/api/dashboard"), 401)
check("없는 아이디", anon.post("/api/login", json={"loginId": "nobody", "password": "x"}), 401)
check("빈 비밀번호", anon.post("/api/login", json={"loginId": "member", "password": ""}), 400)
check("회원 로그인", mem.post("/api/login", json={"loginId": "member", "password": PW}), 200)
check("회원이 현황", mem.get("/api/dashboard"), 403)
check("회원이 지출 기록", mem.post("/api/expenses", json={"date": "2026-01-01", "title": "x", "amount": 1}), 403)
check("회원이 키 교체", mem.post("/api/bank/rotate-key"), 403)
my = mem.get("/api/my").json()
print("     회원 화면:", "납부" if my["dues"]["paid"] else "미납", "잔액", my["balance"], f"{my['progress']['paid']}/{my['progress']['total']}")

check("총무 로그인", tr.post("/api/login", json={"loginId": "chongmu", "password": PW}), 200)
r = tr.post("/api/deposits/sync")
# 앱은 켜질 때 한 번 조회하므로 시드 입금 9건이 이미 들어와 있을 수 있다
check("처음 조회: 시드 입금 9건 (이미 들어왔으면 0건)", r, 200,
      '"imported":9' if '"imported":9' in r.text else '"imported":0')
d = tr.get("/api/dashboard").json()
check("시드 입금 반영: 8/12 납부", tr.get("/api/dashboard"), 200, '"paidCount":8')
print("     시작:", f"{d['paidCount']}/{d['total']}", "모임", d["collected"], "지출", d["spent"], "잔액", d["balance"], "확인필요", d["bank"]["reviewCount"])

for name, amount in [("이서준", 30000), ("이서준", 30000), ("모르는사람", 30000), ("임건우", 12345)]:
    bank.post("/sim/deposit", json={"name": name, "amount": amount})
check("조회: 4건 → 자동1, 확인2, 제외1", tr.post("/api/deposits/sync"), 200, '{"imported":4,"matched":1,"review":2,"ignored":1}')
check("다시 조회해도 중복 없음", tr.post("/api/deposits/sync"), 200, '"imported":0')

r = tr.get("/api/reconcile").json()
yuna = next(x for x in r["deposits"] if x["name"] == "유나회비")
print("     유나회비 첫 후보:", yuna["candidates"][0]["name"], "(이름 비슷)" if yuna["candidates"][0]["likely"] else "")
check("회원 안 고르고 확정", tr.post(f"/api/deposits/{yuna['id']}/confirm", json={"userId": None}), 400)
check("유나회비 → 최유나 확정", tr.post(f"/api/deposits/{yuna['id']}/confirm", json={"userId": yuna["candidates"][0]["userId"]}), 200)
check("같은 입금 다시 확정", tr.post(f"/api/deposits/{yuna['id']}/confirm", json={"userId": yuna["candidates"][0]["userId"]}), 409)
stranger = next(x for x in r["deposits"] if x["name"] == "모르는사람")
check("모르는사람 → 회비 아님", tr.post(f"/api/deposits/{stranger['id']}/ignore"), 200)
check("이미 처리한 입금 회비 아님", tr.post(f"/api/deposits/{stranger['id']}/ignore"), 409)
dup = next(x for x in tr.get("/api/reconcile").json()["deposits"] if x["name"] == "이서준" and x["status"] == "review")
me_id = mem.get("/api/me").json()["id"]
check("이미 납부한 회원으로 확정", tr.post(f"/api/deposits/{dup['id']}/confirm", json={"userId": me_id}), 409)

d = tr.get("/api/dashboard").json()
unpaid = next(m for m in d["members"] if not m["paid"])
check(f"수동 납부 ({unpaid['name']})", tr.post(f"/api/members/{unpaid['userId']}/pay"), 200)
check("같은 회원 다시 수동 납부", tr.post(f"/api/members/{unpaid['userId']}/pay"), 409)

today = date.today().isoformat()
check("잔액 초과 지출", tr.post("/api/expenses", json={"date": today, "title": "큰 지출", "amount": 99999999}), 400, "잔액")
check("미래 날짜 지출", tr.post("/api/expenses", json={"date": (date.today() + timedelta(days=30)).isoformat(), "title": "x", "amount": 1}), 400, "미래")
check("내용 없는 지출", tr.post("/api/expenses", json={"date": today, "title": "", "amount": 1000}), 400, "내용")
check("지출 기록", tr.post("/api/expenses", json={"date": today, "title": "로프 구입", "amount": 50000, "category": "운영"}), 200)
rope = next(x for x in tr.get("/api/ledger").json()["expenses"] if x["title"] == "로프 구입")
check("지출 취소", tr.post(f"/api/expenses/{rope['id']}/cancel"), 200)
check("같은 지출 다시 취소", tr.post(f"/api/expenses/{rope['id']}/cancel"), 404)
check("키 교체", tr.post("/api/bank/rotate-key"), 200)
check("교체 후에도 조회됨 (새 키 사용)", tr.post("/api/deposits/sync"), 200)

bank.post("/sim/state", json={"state": "down"})
check("은행 중단 중 조회", tr.post("/api/deposits/sync"), 502)
print("     은행 상태 표시:", tr.get("/api/dashboard").json()["bank"]["status"])
bank.post("/sim/state", json={"state": "ok"})
check("은행 복구 후 조회", tr.post("/api/deposits/sync"), 200)

left = [m["name"] for m in tr.get("/api/dashboard").json()["members"] if not m["paid"]]
check("미납 전원 입금 (은행)", bank.post("/sim/deposits", json={"names": left, "amount": 30000}), 200)
check("조회하면 전원 자동 납부", tr.post("/api/deposits/sync"), 200, f'"matched":{len(left)}')
d = tr.get("/api/dashboard").json()
led = tr.get("/api/ledger").json()
print("     끝:", f"{d['paidCount']}/{d['total']}", "모임", d["collected"], "지출", d["spent"], "잔액", d["balance"], "| 장부 잔액", led["balance"])
print("     변경 기록 최근 3건:", " / ".join(c["text"] for c in led["changes"][:3]))
check("잘못된 은행 상태값", bank.post("/sim/state", json={"state": "weird"}), 400)
check("로그아웃 후 접근", tr.post("/api/logout"), 200) and check("로그아웃 뒤 현황", tr.get("/api/dashboard"), 401)

# 로그인 실패 제한: 5번 실패하면 막힌다
for _ in range(5):
    anon.post("/api/login", json={"loginId": "chongmu", "password": "wrong"})
check("5번 실패 뒤에는 맞는 비밀번호도 막힘", anon.post("/api/login", json={"loginId": "chongmu", "password": PW}), 429)

print(f"\n{fails}건 실패" if fails else "\n전부 통과")
sys.exit(1 if fails else 0)
