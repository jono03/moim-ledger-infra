#!/usr/bin/env bash
# Redis 주 서버 장애: 부하 중 redis1을 강제 종료하고 이번 부팅 동안 다시 못 뜨게 묶는다.
# 보는 것: 요청이 끊기는 시간, 로그인 세션이 살아남는지(401), Sentinel 판단·전환 시각, 응답받은 쓰기가 DB에 다 있는지
# 끝나면 redis1을 다시 켜고(Sentinel이 대기 서버로 붙임) 수동 전환으로 redis1을 주 서버로 되돌린다.
# 사용: tests/redis_measure.sh <RUN 이름> [부하 시간, 기본 6m]
set -uo pipefail
RUN=${1:?RUN 이름}; DUR=${2:-6m}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/config/ansible"
OUT="$ROOT/evidence/redis/$RUN"; mkdir -p "$OUT"
A="$ROOT/.venv/bin/ansible"; AP="$ROOT/.venv/bin/ansible-playbook"
log() { echo "$(date +%T) $*" | tee -a "$OUT/timeline.txt"; }
sent() { "$A" "$1" -b -m shell -a "REDISCLI_AUTH='{{ redis_password }}' redis-cli -p 26379 $2" 2>/dev/null | sed 1d | tr -d '\r'; }
: > "$OUT/timeline.txt"

"$AP" reset.yml > "$OUT/reset.log" 2>&1 || { echo "초기화 실패"; exit 1; }
"$A" moim-loadgen -m copy -a "src='$ROOT/tests/load/s1.js' dest=/opt/loadtest/s1.js" >/dev/null
log "시작 전 주 서버: $(sent moim-mon 'SENTINEL get-master-addr-by-name moim' | tr '\n' ':')"
# 주 서버가 redis1이 아니면(앞 시험의 되돌리기 직후 다시 넘어간 경우 등) 대기 서버를 죽이게 되므로 측정하지 않는다
[ "$(sent moim-mon 'SENTINEL get-master-addr-by-name moim' | head -1)" = 10.10.2.21 ] || { log "주 서버가 redis1이 아님 → 측정 안 함"; exit 1; }

"$A" moim-redis1 -b -m shell -a "rm -f /run/redis_t0; systemd-run --unit=redis-kill-$RUN --on-active=60 sh -c 'date +%s.%N > /run/redis_t0; systemctl mask --runtime redis-server; systemctl kill -s KILL redis-server'" >/dev/null
"$A" moim-loadgen -m shell -a "cd /opt/loadtest && nohup k6 run -q -e RUN=$RUN -e DURATION=$DUR s1.js > $RUN.out 2> $RUN.log &" >/dev/null
log "부하 시작 ($DUR, 읽기 10/s, 쓰기 2/s). 60초 뒤 redis1 강제 종료 예약"
until T0=$("$A" moim-redis1 -b -m shell -a 'cat /run/redis_t0' 2>/dev/null | sed -n 2p | cut -c1-14) && [ -n "$T0" ]; do sleep 5; done
echo "$T0" > "$OUT/t_fail"
log "redis1 강제 종료 확인 (redis1 시각 $(date -r ${T0%.*} +%T))"

until "$A" moim-loadgen -m shell -a 'pgrep -x k6 >/dev/null && echo running || echo finished' 2>/dev/null | grep -q '^finished'; do sleep 10; done
log "부하 끝. 지금 주 서버: $(sent moim-mon 'SENTINEL get-master-addr-by-name moim' | tr '\n' ':')"
"$A" moim-loadgen -m fetch -a "src=/opt/loadtest/$RUN.log dest='$OUT/k6.log' flat=yes" >/dev/null
for h in moim-db1 moim-db2; do
  "$A" $h -b -m shell -a "sudo -u postgres psql -d moim -tAc \"select title from expenses where title like '$RUN-%'\"" 2>/dev/null | grep "^$RUN-" | sort -u > "$OUT/db-titles-${h#moim-}.txt"
done
sort -u "$OUT"/db-titles-db*.txt > "$OUT/db-titles.txt"
{
  echo "-- Sentinel 기록 (mon)"
  "$A" moim-mon -b -m shell -a "grep -E '\\+sdown master|\\+odown|\\+try-failover|\\+elected-leader|\\+selected-slave|\\+promoted-slave|\\+switch-master|\\+failover-end' /var/log/redis/redis-sentinel.log | tail -12" 2>/dev/null | sed 1d
  echo "-- 401(세션 없음) 응답 수: $(grep -cE '^.*R [0-9]+ (read|write) 401 ' "$OUT/k6.log")"
} | sed -E 's/10\.10\.2\.21/redis1/g; s/10\.10\.2\.22/redis2/g; s/10\.10\.1\.20/mon/g' | tee -a "$OUT/timeline.txt"
python3 "$ROOT/tests/s1_report.py" "$OUT/k6.log" "$OUT/db-titles.txt" "$T0" | tee "$OUT/report.txt"

# 되돌리기: redis1을 켜면 Sentinel이 새 주 서버의 대기로 붙인다. 붙은 뒤 수동 전환으로 redis1을 주 서버로
log "되돌리기: redis1 다시 켜기"
"$A" moim-redis1 -b -m shell -a "systemctl unmask --runtime redis-server; systemctl start redis-server" >/dev/null
for i in $(seq 1 30); do
  st=$("$A" moim-redis1 -b -m shell -a "REDISCLI_AUTH='{{ redis_password }}' redis-cli INFO replication | grep -E '^(role|master_link_status)'" 2>/dev/null | sed 1d | tr -d '\r' | tr '\n' ' ')
  [[ "$st" == *"role:slave"*"master_link_status:up"* ]] && break; sleep 5
done
log "   redis1: $st"
sent moim-mon 'SENTINEL failover moim' >/dev/null
for i in $(seq 1 30); do
  m=$(sent moim-mon 'SENTINEL get-master-addr-by-name moim' | head -1)
  [ "$m" = 10.10.2.21 ] && break; sleep 3
done
log "   수동 전환 뒤 주 서버: $(echo "$m" | sed 's/10\.10\.2\.21/redis1/; s/10\.10\.2\.22/redis2/')"
