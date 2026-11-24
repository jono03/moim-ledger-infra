#!/usr/bin/env bash
# 용량 시험: 단계마다 k6를 60초 돌리고, 끝날 무렵 서버별 CPU 사용률을 Prometheus에서 읽는다.
# 사용: tests/capacity_run.sh <RUN 이름> "20 50 100 200 400"
set -uo pipefail
RUN=$1; RATES=${2:-"20 50 100 200 400"}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT/config/ansible"
OUT="$ROOT/evidence/load/$RUN"; mkdir -p "$OUT"
A=../../.venv/bin/ansible
$A-playbook reset.yml > "$OUT/reset.log" 2>&1
$A moim-loadgen -m copy -a "src=../../tests/load/capacity.js dest=/opt/loadtest/capacity.js" >/dev/null
q() { ssh -F ssh.cfg -o BatchMode=yes moim-bastion "curl -s --data-urlencode 'query=$1' http://10.10.1.21:9090/api/v1/query"; }
for R in $RATES; do
  echo "$(date +%T) $R/s 시작" | tee -a "$OUT/progress.txt"
  $A moim-loadgen -m shell -a "cd /opt/loadtest && k6 run -q -e RATE=$R -e DURATION=60s --summary-export=cap-$R.json capacity.js > cap-$R.out 2>&1" >/dev/null 2>&1
  q '100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[1m])))' > "$OUT/cpu-$R.json"
  $A moim-loadgen -m fetch -a "src=/opt/loadtest/cap-$R.json dest='$OUT/k6-$R.json' flat=yes" >/dev/null
done
python3 - "$OUT" $RATES <<'PY'
import json, sys
out, rates = sys.argv[1], sys.argv[2:]
names = {'10.10.1.11':'nginx1','10.10.1.12':'nginx2','10.10.2.11':'app1','10.10.2.12':'app2','10.10.3.11':'db1','10.10.3.12':'db2','10.10.2.21':'redis1','10.10.2.22':'redis2'}
print('| 목표 요청/초 | 실제 처리/초 | p95(ms) 읽기 | p95(ms) 쓰기 | 실패율(LB 끊김 제외) | LB 끊김 | 시간 초과 | 5xx | CPU 상위 |')
print('|---|---|---|---|---|---|---|---|---|')
for r in rates:
    m = json.load(open(f'{out}/k6-{r}.json'))['metrics']
    g = lambda k, f='count': m.get(k, {}).get(f, 0)
    total = g('http_reqs'); dur = 60
    rd = m.get('http_req_duration{kind:read}', {}).get('p(95)', float('nan'))
    wr = m.get('http_req_duration{kind:write}', {}).get('p(95)', float('nan'))
    rst, tmo, e5, eo = g('err_rst'), g('err_timeout'), g('err_5xx'), g('err_other')
    fail = (tmo + e5 + eo) / max(total - rst, 1) * 100
    cpu = json.load(open(f'{out}/cpu-{r}.json'))['data']['result']
    top = sorted(((names.get(c['metric']['instance'].split(':')[0], c['metric']['instance'].split(':')[0][-6:]), float(c['value'][1])) for c in cpu), key=lambda x: -x[1])[:3]
    print(f"| {r} | {total/dur:.0f} | {rd:.0f} | {wr:.0f} | {fail:.2f}% | {rst/max(total,1)*100:.1f}% | {tmo} | {e5} | {', '.join(f'{n} {v:.0f}%' for n, v in top)} |")
PY
