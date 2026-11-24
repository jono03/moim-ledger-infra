"""은행 지연·중단 시험 정리. 사용: python3 tests/bank_report.py <결과 폴더>
- timeline.txt: "<시각> <epoch초> 은행 느림/중단/정상 ..." 줄로 구간을 나눈다
- k6.log: R <ms> <read|write> <상태> <응답ms> <k6 오류 코드> <프로토콜>
- sync.log: S <ms> <상태> <응답ms> <본문>
"""
import re
import sys
from collections import Counter

d = sys.argv[1]
marks = []
for line in open(f"{d}/timeline.txt", encoding="utf-8"):
    p = line.split()
    if len(p) > 2 and p[2] in ("시작:", "은행"):
        name = "정상(전)" if p[2] == "시작:" else {"느림(3초)": "느림", "중단(503)": "중단", "정상": "정상(후)"}.get(p[3], p[3])
        marks.append((int(p[1]) * 1000, name))
bounds = [(t, marks[i + 1][0] if i + 1 < len(marks) else 10**15, n) for i, (t, n) in enumerate(marks)]


def phase(ms):
    for a, b, n in bounds:
        if a <= ms < b:
            return n
    return None


def p95(v):
    v = sorted(v)
    return v[int(len(v) * 0.95) - 1] if v else 0


reqs = []
for line in open(f"{d}/k6.log", encoding="utf-8", errors="replace"):
    m = re.search(r"R (\d+) (read|write) (\d+) (\d+) (\d+)", line)
    if m:
        reqs.append((int(m[1]), m[2], int(m[3]), int(m[4]), int(m[5])))
syncs = []
for line in open(f"{d}/sync.log", encoding="utf-8", errors="replace"):
    m = re.match(r"S (\d+) (\d+) (\d+) ?(.*)", line)
    if m:
        syncs.append((int(m[1]), int(m[2]), int(m[3]), m[4]))

print("사용자 요청 (LB 연결 끊김(k6 오류 코드 1220)은 은행과 무관해 따로 셈)")
print(f"{'구간':8} {'종류':6} {'요청':>5} {'실패':>4} {'LB끊김':>6} {'p95 ms':>7}")
for _, _, n in bounds:
    for kind in ("read", "write"):
        rs = [r for r in reqs if r[1] == kind and phase(r[0]) == n]
        lb = [r for r in rs if r[4] == 1220]
        bad = [r for r in rs if r[2] != 200 and r[4] != 1220]
        ok = [r[3] for r in rs if r[2] == 200]
        print(f"{n:8} {kind:6} {len(rs):5} {len(bad):4} {len(lb):6} {p95(ok):7}")
        if bad:
            print(f"{'':15}실패 종류 {dict(Counter(r[2] or r[4] for r in bad))}")

print("\n총무 입금 조회 (5초마다)")
for _, _, n in bounds:
    ss = [s for s in syncs if phase(s[0]) == n]
    if not ss:
        continue
    ms = sorted(s[2] for s in ss)
    print(f"{n:8} {len(ss):3}회  상태 {dict(Counter(s[1] for s in ss))}  응답 중앙값 {ms[len(ms) // 2]}ms 최대 {ms[-1]}ms")
imp = [s for s in syncs if phase(s[0]) == "정상(후)" and '"imported":' in s[3] and '"imported":0' not in s[3]]
print("복구 뒤 첫 조회에서 가져온 것:", imp[0][3] if imp else "없음")
dep = [l.strip() for l in open(f"{d}/deposits-after.txt", encoding="utf-8") if l.strip()]
print(f"중단 중 입금 3건 → 장부에 {len(dep)}건: {dep}")
