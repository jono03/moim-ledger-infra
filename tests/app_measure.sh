#!/usr/bin/env bash
# 앱 서버 1대 장애: 부하 중 app1의 앱 프로세스를 강제 종료하고 8000 포트로 들어오는 통신을 버린다(서버가 통째로 응답 없는 경우).
# systemctl mask --runtime은 /etc/systemd/system에 있는 유닛에는 듣지 않아 systemd가 바로 다시 띄운다. 그래서 포트를 막는다
# 보는 것: Nginx가 남은 app2로 넘기는 동안 실패한 요청, 응답받은 쓰기가 DB에 다 있는지, 알림. 끝나면 app1을 다시 켠다.
# 사용: tests/app_measure.sh <RUN 이름> [부하 시간, 기본 5m]
set -uo pipefail
RUN=${1:?RUN 이름}; DUR=${2:-5m}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/config/ansible"
OUT="$ROOT/evidence/app/$RUN"; mkdir -p "$OUT"
A="$ROOT/.venv/bin/ansible"; AP="$ROOT/.venv/bin/ansible-playbook"
log() { echo "$(date +%T) $*" | tee -a "$OUT/timeline.txt"; }
: > "$OUT/timeline.txt"

"$AP" reset.yml > "$OUT/reset.log" 2>&1 || { echo "초기화 실패"; exit 1; }
"$A" moim-loadgen -m copy -a "src='$ROOT/tests/load/s1.js' dest=/opt/loadtest/s1.js" >/dev/null
"$A" moim-app1 -b -m shell -a "rm -f /run/app_t0; systemd-run --unit=app-kill-$RUN --on-active=60 sh -c 'date +%s.%N > /run/app_t0; systemctl kill -s KILL moim-app; iptables -I INPUT -p tcp --dport 8000 -j DROP'" >/dev/null
for n in moim-nginx1 moim-nginx2; do "$A" $n -b -m shell -a "grep -c '10.10.2.11:8000' /var/log/nginx/error.log || true" 2>/dev/null | sed 1d > "$OUT/ngx-before-$n"; done
"$A" moim-loadgen -m shell -a "cd /opt/loadtest && nohup k6 run -q -e RUN=$RUN -e DURATION=$DUR s1.js > $RUN.out 2> $RUN.log &" >/dev/null
log "부하 시작 ($DUR, 읽기 10/s, 쓰기 2/s). 60초 뒤 app1 앱 강제 종료 + 포트 차단 예약"
until T0=$("$A" moim-app1 -b -m shell -a 'cat /run/app_t0' 2>/dev/null | sed -n 2p | cut -c1-14) && [ -n "$T0" ]; do sleep 5; done
echo "$T0" > "$OUT/t_fail"
log "app1 앱 강제 종료·포트 차단 확인 (app1 시각 $(date -r ${T0%.*} +%T))"

until "$A" moim-loadgen -m shell -a 'pgrep -x k6 >/dev/null && echo running || echo finished' 2>/dev/null | grep -q '^finished'; do sleep 10; done
log "부하 끝"
"$A" moim-loadgen -m fetch -a "src=/opt/loadtest/$RUN.log dest='$OUT/k6.log' flat=yes" >/dev/null
for h in moim-db1 moim-db2; do
  "$A" $h -b -m shell -a "sudo -u postgres psql -d moim -tAc \"select title from expenses where title like '$RUN-%'\"" 2>/dev/null | grep "^$RUN-" | sort -u > "$OUT/db-titles-${h#moim-}.txt"
done
sort -u "$OUT"/db-titles-db*.txt > "$OUT/db-titles.txt"
{
  echo "-- Nginx 기록: app1(10.10.2.11:8000)로 보내다 실패해 다음 서버로 넘긴 수, 살아 있는 서버가 없다고 한 수"
  for n in moim-nginx1 moim-nginx2; do
    now=$("$A" $n -b -m shell -a "grep -c '10.10.2.11:8000' /var/log/nginx/error.log || true; grep -c 'no live upstreams' /var/log/nginx/error.log || true" 2>/dev/null | sed 1d | tr '\n' ' ')
    echo "$n app1 실패 $(( ${now%% *} - $(cat "$OUT/ngx-before-$n") ))건, 살아 있는 서버 없음(누적) $(echo $now | cut -d' ' -f2)"
  done
  echo "-- 알림"
  ssh -F ssh.cfg -o BatchMode=yes moim-bastion "curl -s 'http://10.10.1.21:9090/api/v1/query_range?query=ALERTS%7Balertstate%3D%22firing%22%7D&start=${T0%.*}&end=$(( ${T0%.*} + 600 ))&step=15'" \
    | python3 -c "import sys,json,time
for r in json.load(sys.stdin)['data']['result']:
  m=r['metric']; t=float(r['values'][0][0]); print(m['alertname'], m.get('job',''), m.get('instance','').replace('10.10.2.11','app1'), time.strftime('%H:%M:%S',time.localtime(t)), '+%ds'%(t-${T0%.*}))"
} | tee -a "$OUT/timeline.txt"
python3 "$ROOT/tests/s1_report.py" "$OUT/k6.log" "$OUT/db-titles.txt" "$T0" | tee "$OUT/report.txt"

log "되돌리기: app1 앱 다시 켜기"
"$A" moim-app1 -b -m shell -a "iptables -D INPUT -p tcp --dport 8000 -j DROP; systemctl is-active moim-app" 2>/dev/null | sed 1d | tee -a "$OUT/timeline.txt"
