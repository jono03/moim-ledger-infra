"""S1 측정 로그 정리. 사용: python3 tests/s1_report.py <k6 로그> <DB에 있는 제목 목록 파일> [장애 시각 epoch초]
- 요청 결과 줄: R <ms> <read|write> <status> <응답ms> <k6 오류 코드> <프로토콜>
- 응답받은 쓰기: ACK <제목>
"""
import re
import sys
from collections import Counter
from datetime import datetime

log, titles_file = sys.argv[1], sys.argv[2]
t_fail = float(sys.argv[3]) * 1000 if len(sys.argv) > 3 else None

reqs, acked = [], set()
for line in open(log, encoding="utf-8", errors="replace"):
    m = re.search(r'R (\d+) (read|write) (\d+) (\d+)(?: (\d+))?', line)
    if m:
        reqs.append((int(m[1]), m[2], int(m[3]), int(m[4]), int(m[5] or 0)))
        continue
    m = re.search(r'ACK ([^"\s]+)', line)
    if m:
        acked.add(m[1])
in_db = {l.strip() for l in open(titles_file, encoding="utf-8") if l.strip()}

def hms(ms):
    return datetime.fromtimestamp(ms / 1000).strftime("%H:%M:%S")

print(f"요청 {len(reqs)}건  {hms(reqs[0][0])} ~ {hms(reqs[-1][0])}")
for kind in ("read", "write"):
    rs = [r for r in reqs if r[1] == kind]
    bad = [r for r in rs if r[2] != 200]
    print(f"{kind}: {len(rs)}건, 실패 {len(bad)}건 {dict(Counter(r[2] for r in bad))}")
    # k6 오류 코드: 1220 연결 끊김(RST, LB 구간), 1050 시간 초과. 상태 코드가 있으면 앱·Nginx 응답
    kinds = Counter('LB 연결 끊김' if r[4] == 1220 else '시간 초과' if r[4] == 1050 else f'응답 {r[2]}' if r[2] else f'기타 {r[4]}' for r in bad)
    if bad:
        print(f"  종류: {dict(kinds)}")
    if bad:
        print(f"  첫 실패 {hms(bad[0][0])}, 마지막 실패 {hms(bad[-1][0])}")
    ok = [r[0] for r in rs if r[2] == 200]
    if t_fail and ok:
        after = [t for t in ok if t > t_fail]
        if after:
            print(f"  장애 후 첫 성공까지 {(after[0] - t_fail) / 1000:.1f}초 ({hms(after[0])})")
    gaps = [(b - a, a, b) for a, b in zip(ok, ok[1:])]
    if gaps:
        g = max(gaps)
        print(f"  성공 응답 사이 가장 긴 공백 {g[0] / 1000:.1f}초 ({hms(g[1])} ~ {hms(g[2])})")

mine = {t for t in in_db if t.split("-")[0] == next(iter(acked), "x-").split("-")[0]} if acked else in_db
lost = acked - in_db
extra = mine - acked
print(f"쓰기 응답 200: {len(acked)}건, DB에 있음: {len(acked & in_db)}건, 유실: {len(lost)}건")
print(f"응답은 실패했지만 DB에 들어간 쓰기: {len(extra)}건 (시간 초과 뒤 커밋된 것)")
if lost:
    print("유실 목록:", sorted(lost)[:20])
