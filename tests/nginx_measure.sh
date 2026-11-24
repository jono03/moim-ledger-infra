#!/usr/bin/env bash
# Nginx 1대 장애: 부하 중 nginx1의 Nginx를 강제 종료하고 80·443으로 들어오는 통신을 버린다(서버가 통째로 응답 없는 경우).
# 보는 것: LB(가상 라우터)가 남은 nginx2로 넘기는 동안 실패한 요청, 응답받은 쓰기가 DB에 다 있는지, 알림. 끝나면 nginx1을 다시 켠다.
# 사용: tests/nginx_measure.sh <RUN 이름> [부하 시간, 기본 5m]
set -uo pipefail
RUN=${1:?RUN 이름}; DUR=${2:-5m}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/config/ansible"
OUT="$ROOT/evidence/nginx/$RUN"; mkdir -p "$OUT"
A="$ROOT/.venv/bin/ansible"; AP="$ROOT/.venv/bin/ansible-playbook"
log() { echo "$(date +%T) $*" | tee -a "$OUT/timeline.txt"; }
: > "$OUT/timeline.txt"

"$AP" reset.yml > "$OUT/reset.log" 2>&1 || { echo "초기화 실패"; exit 1; }
"$A" moim-loadgen -m copy -a "src='$ROOT/tests/load/s1.js' dest=/opt/loadtest/s1.js" >/dev/null
"$A" moim-nginx1 -b -m shell -a "rm -f /run/ngx_t0; systemd-run --unit=ngx-kill-$RUN --on-active=60 sh -c 'date +%s.%N > /run/ngx_t0; systemctl kill -s KILL nginx; iptables -I INPUT -p tcp -m multiport --dports 80,443 -j DROP'" >/dev/null
"$A" moim-loadgen -m shell -a "cd /opt/loadtest && nohup k6 run -q -e RUN=$RUN -e DURATION=$DUR s1.js > $RUN.out 2> $RUN.log &" >/dev/null
log "부하 시작 ($DUR, 읽기 10/s, 쓰기 2/s). 60초 뒤 nginx1 Nginx 강제 종료 + 80·443 차단 예약"
until T0=$("$A" moim-nginx1 -b -m shell -a 'cat /run/ngx_t0' 2>/dev/null | sed -n 2p | cut -c1-14) && [ -n "$T0" ]; do sleep 5; done
echo "$T0" > "$OUT/t_fail"
log "nginx1 Nginx 강제 종료·포트 차단 확인 (nginx1 시각 $(date -r ${T0%.*} +%T))"

until "$A" moim-loadgen -m shell -a 'pgrep -x k6 >/dev/null && echo running || echo finished' 2>/dev/null | grep -q '^finished'; do sleep 10; done
log "부하 끝"
"$A" moim-loadgen -m fetch -a "src=/opt/loadtest/$RUN.log dest='$OUT/k6.log' flat=yes" >/dev/null
for h in moim-db1 moim-db2; do
  "$A" $h -b -m shell -a "sudo -u postgres psql -d moim -tAc \"select title from expenses where title like '$RUN-%'\"" 2>/dev/null | grep "^$RUN-" | sort -u > "$OUT/db-titles-${h#moim-}.txt"
done
sort -u "$OUT"/db-titles-db*.txt > "$OUT/db-titles.txt"
{
  echo "-- nginx2가 받은 요청 수(장애 전 1분, 장애 뒤 1분, 감시 수집 제외)"
  "$A" moim-nginx2 -b -m shell -a "python3 - <<'PY'
import re,datetime
t0=${T0%.*}
pre=post=0
for l in open('/var/log/nginx/access.log', errors='ignore'):
    m=re.search(r'\[(\d+/\w+/\d+:\d+:\d+:\d+ [+-]\d+)\]', l)
    if not m or 'nginx_status' in l: continue
    t=datetime.datetime.strptime(m.group(1), '%d/%b/%Y:%H:%M:%S %z').timestamp()
    if t0-60 <= t < t0: pre+=1
    elif t0 <= t < t0+60: post+=1
print(f'장애 전 1분 {pre}건, 장애 뒤 1분 {post}건')
PY" 2>/dev/null | sed 1d
  echo "-- 알림"
  ssh -F ssh.cfg -o BatchMode=yes moim-bastion "curl -s 'http://10.10.1.21:9090/api/v1/query_range?query=ALERTS%7Balertstate%3D%22firing%22%7D&start=${T0%.*}&end=$(( ${T0%.*} + 600 ))&step=15'" \
    | python3 -c "import sys,json,time
for r in json.load(sys.stdin)['data']['result']:
  m=r['metric']; t=float(r['values'][0][0]); print(m['alertname'], m.get('job',''), m.get('instance','').replace('10.10.1.11','nginx1'), time.strftime('%H:%M:%S',time.localtime(t)), '+%ds'%(t-${T0%.*}))"
} | tee -a "$OUT/timeline.txt"
python3 "$ROOT/tests/s1_report.py" "$OUT/k6.log" "$OUT/db-titles.txt" "$T0" | tee "$OUT/report.txt"

log "되돌리기: nginx1 다시 켜기"
"$A" moim-nginx1 -b -m shell -a "iptables -D INPUT -p tcp -m multiport --dports 80,443 -j DROP; systemctl start nginx; systemctl is-active nginx" 2>/dev/null | sed 1d | tee -a "$OUT/timeline.txt"
