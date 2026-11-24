"""부하 시험 결과(k6 요약 JSON)를 단계별 표로 보여 준다.
사용: python3 tests/load_table.py evidence/load/final-cap"""
import glob, json, re, sys

out = sys.argv[1]
rates = sorted(int(re.search(r"k6-(\d+)\.json", f).group(1)) for f in glob.glob(out + "/k6-*.json"))
print(f"{'요청/초':>6} {'처리/초':>6} {'p95 읽기':>8} {'p95 쓰기':>8} {'실패율':>7} {'시간초과':>6} {'5xx':>5}")
for r in rates:
    m = json.load(open(f"{out}/k6-{r}.json"))["metrics"]
    g = lambda k, f="count": m.get(k, {}).get(f, 0)
    total = g("http_reqs")
    rd = m.get("http_req_duration{kind:read}", {}).get("p(95)", 0)
    wr = m.get("http_req_duration{kind:write}", {}).get("p(95)", 0)
    rst, tmo, e5, eo = g("err_rst"), g("err_timeout"), g("err_5xx"), g("err_other")
    fail = (tmo + e5 + eo) / max(total - rst, 1) * 100
    print(f"{r:>8} {total / 60:>8.0f} {rd:>8.0f}ms {wr:>8.0f}ms {fail:>8.2f}% {tmo:>8} {e5:>5}")
