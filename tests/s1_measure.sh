#!/usr/bin/env bash
# S1 측정: 부하를 보내는 중 주 DB를 강제 종료하고, 대응(MODE)에 따라 복구될 때까지의 타임라인을 남긴다.
# 사용: tests/s1_measure.sh <RUN 이름> <manual|auto> [부하 시간, 기본 6m]
set -uo pipefail
RUN=$1; MODE=$2; DUR=${3:-6m}
cd "$(dirname "$0")/../config/ansible"
OUT=../../scenarios/s1/$RUN; mkdir -p "$OUT"
A=../../.venv/bin/ansible; AP=../../.venv/bin/ansible-playbook
ts() { date +%s.%N | cut -c1-14; }
log() { echo "$(date +%T) $*" | tee -a "$OUT/timeline.txt"; }
: > "$OUT/timeline.txt"

# 같은 출발점: 데모 데이터 초기화, 최신 시나리오 복사
$AP reset.yml > "$OUT/reset.log" 2>&1 || { echo "초기화 실패"; exit 1; }
$A moim-loadgen -m copy -a "src=../../tests/load/s1.js dest=/opt/loadtest/s1.js" >/dev/null

# 장애 주입은 db1 안에서 예약한다. 이 컴퓨터와 클라우드 사이 경로가 흔들려도 정확히 60초 뒤에 일어난다
# manual: PostgreSQL 인스턴스만 죽임(저절로 안 살아남). auto: Patroni까지 함께 죽이고 이번 부팅 동안 다시 못 뜨게 묶음(같은 조건)
# partition: db1을 끄지 않고 db2·mon(etcd)과의 통신만 끊는다. 앱·배스천 → db1은 그대로(예전 주 서버에 앱이 계속 붙을 수 있는 최악의 경우)
# 180초 뒤 풀기 직전에 db1에만 있는 내용을 떠 둔다(풀리면 Patroni가 db1을 지우고 새로 복사하므로)
DB2=$(awk -F'ansible_host=' '/^moim-db2/{split($2,a," ");print a[1]}' inventory.ini); MON=$(awk -F'ansible_host=' '/^moim-mon/{split($2,a," ");print a[1]}' inventory.ini)
if [ "$MODE" = manual ]; then KILL='systemctl kill -s KILL postgresql@16-main'
elif [ "$MODE" = partition ]; then KILL="for ip in $DB2 $MON; do iptables -I INPUT -s \$ip -j DROP; iptables -I OUTPUT -d \$ip -j DROP; done"
else KILL='systemctl mask --runtime patroni; systemctl kill -s KILL patroni'; fi
$A moim-db1 -b -m shell -a "rm -f /run/s1_t0 /run/s1_db1_titles.txt; systemd-run --unit=s1-kill-$RUN --on-active=60 sh -c 'date +%s.%N > /run/s1_t0; $KILL'" >/dev/null
if [ "$MODE" = partition ]; then
  cat > "$OUT/heal.sh" <<HEAL
#!/bin/sh
# 분리를 풀기 직전, db1에만 있는 내용과 읽기전용 여부를 떠 둔다
sudo -u postgres psql -d moim -tAc "select title from expenses where title like '$RUN-%'" > /run/s1_db1_titles.txt 2>&1
sudo -u postgres psql -tAc "select pg_is_in_recovery()" >> /run/s1_db1_titles.txt 2>&1
date +%s > /run/s1_heal
for ip in $DB2 $MON; do iptables -D INPUT -s \$ip -j DROP; iptables -D OUTPUT -d \$ip -j DROP; done
HEAL
  $A moim-db1 -b -m copy -a "src=$OUT/heal.sh dest=/usr/local/sbin/s1-heal.sh mode=0700" >/dev/null
  $A moim-db1 -b -m shell -a "systemd-run --unit=s1-heal-$RUN --on-active=240 /usr/local/sbin/s1-heal.sh" >/dev/null
fi
$A moim-loadgen -m shell -a "cd /opt/loadtest && nohup k6 run -q -e RUN=$RUN -e DURATION=$DUR s1.js > $RUN.out 2> $RUN.log &" >/dev/null
log "부하 시작 ($DUR, 읽기 10/s, 쓰기 2/s). 60초 뒤 db1 강제 종료 예약"
until T0=$($A moim-db1 -b -m shell -a 'cat /run/s1_t0' 2>/dev/null | sed -n 2p | cut -c1-14) && [ -n "$T0" ]; do sleep 5; done
echo "$T0" > "$OUT/t_fail"
log "db1 강제 종료 확인 ($MODE, db1 시각 $(date -r ${T0%.*} +%T))"

if [ "$MODE" = manual ]; then
  while :; do
    st=$(ssh -F ssh.cfg -o BatchMode=yes moim-bastion "curl -s http://10.10.1.21:9093/api/v2/alerts" 2>/dev/null \
      | python3 -c "import sys,json;print(' '.join(sorted({a['labels']['alertname'] for a in json.load(sys.stdin) if a['status']['state']=='active'})))" 2>/dev/null)
    case "$st" in *DB접속불가*) break;; esac
    sleep 5
  done
  log "알림 수신: $st"
  log "런북 실행 시작 (s1-manual-promote.yml)"
  $AP s1-manual-promote.yml > "$OUT/promote.log" 2>&1
  log "런북 끝 (exit $?)"
fi

log "부하가 끝나기를 기다림"
# "k6가 없음"이 확실히 보일 때만 끝난 것으로 본다(접속 실패를 끝으로 착각하지 않게)
until $A moim-loadgen -m shell -a 'pgrep -x k6 >/dev/null && echo running || echo finished' 2>/dev/null | grep -q '^finished'; do sleep 10; done
log "부하 끝"
$A moim-loadgen -m fetch -a "src=/opt/loadtest/$RUN.log dest=$OUT/k6.log flat=yes" >/dev/null
# 살아 있는 DB에서 읽는다(죽은 쪽은 응답이 없을 뿐). 동기 복제라 어느 쪽이든 같은 내용
for h in moim-db1 moim-db2; do
  $A $h -b -m shell -a "sudo -u postgres psql -d moim -tAc \"select title from expenses where title like '$RUN-%'\"" 2>/dev/null | grep "^$RUN-" | sort -u > "$OUT/db-titles-${h#moim-}.txt"
done
sort -u "$OUT"/db-titles-db*.txt > "$OUT/db-titles.txt"
# 서버 쪽 기록에서 시각을 다시 읽는다(이 컴퓨터의 감시 지연과 무관)
{
  echo "-- 서버 기록"
  ssh -F ssh.cfg -o BatchMode=yes moim-bastion "curl -s 'http://10.10.1.21:9090/api/v1/query_range?query=ALERTS%7Balertstate%3D%22firing%22%7D&start=${T0%.*}&end=$(( ${T0%.*} + 900 ))&step=15'" \
    | python3 -c "import sys,json,time
for r in json.load(sys.stdin)['data']['result']:
  print('알림 firing 처음 보임', r['metric']['alertname'], r['metric'].get('instance',''), time.strftime('%H:%M:%S', time.localtime(r['values'][0][0])))"
  [ "$MODE" = manual ] && $A moim-db2 -b -m shell -a "grep -h -E 'selected new timeline|archive recovery complete|ready to accept' /var/log/postgresql/postgresql-16-main.log | tail -3" 2>/dev/null | sed 1d
  [ "$MODE" != manual ] && $A moim-db1 -b -m shell -a "journalctl -u patroni --since @${T0%.*} -o short --no-pager | grep -E 'demot|lock|primary|read-only|DCS|etcd' | head -6" 2>/dev/null | sed 1d
  [ "$MODE" != manual ] && $A moim-db2 -b -m shell -a "journalctl -u patroni --since @${T0%.*} -o short --no-pager | grep -E 'promoted|acquired session lock|cleared rewind|lock owner' | head -4" 2>/dev/null | sed 1d
  $A app -b -m shell -a "journalctl -u moim-app --since @${T0%.*} -o short | grep -E 'Started|Stopping' | tail -2" 2>/dev/null
} | sed -E 's/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/x.x.x.x/g' | tee -a "$OUT/timeline.txt"
if [ "$MODE" = partition ]; then
  $A moim-db1 -b -m shell -a "cat /run/s1_db1_titles.txt; echo heal=\$(cat /run/s1_heal)" 2>/dev/null | sed 1d > "$OUT/db1-at-heal.txt"
  only1=$(grep "^$RUN-" "$OUT/db1-at-heal.txt" | sort -u | comm -23 - "$OUT/db-titles-db2.txt" | wc -l)
  echo "분리 중 db1에만 있고 db2에는 없는 쓰기: ${only1}건 (0이면 장부 안 갈라짐). 풀기 직전 db1 읽기전용 여부: $(grep -E '^(t|f)$' "$OUT/db1-at-heal.txt" | tail -1)" | tee -a "$OUT/timeline.txt"
fi
python3 ../../tests/s1_report.py "$OUT/k6.log" "$OUT/db-titles.txt" "$T0" | tee "$OUT/report.txt"
