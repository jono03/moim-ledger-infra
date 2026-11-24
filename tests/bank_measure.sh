#!/usr/bin/env bash
# 외부 은행 지연·중단 시험: 평소 부하(읽기 10/s, 쓰기 2/s)를 보내는 동안 가짜 은행 상태를 바꾼다.
#   0~60초 정상 → 60~180초 느림(응답 3초) → 180~300초 중단(503) → 300초~ 정상
# 보는 것: 사용자 요청(현황·지출)이 은행 상태에 끌려가는지, 총무의 입금 조회 응답, 중단 중 들어온 입금이 복구 뒤 빠짐없이 들어오는지
# 사용: tests/bank_measure.sh <RUN 이름>
set -uo pipefail
RUN=${1:?RUN 이름}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/config/ansible"
OUT="$ROOT/evidence/bank/$RUN"; mkdir -p "$OUT"
A="$ROOT/.venv/bin/ansible"; AP="$ROOT/.venv/bin/ansible-playbook"
BK=$(cd "$ROOT/terraform/infra" && terraform output -json public_ips | python3 -c 'import sys,json; print(json.load(sys.stdin)["external"])')
BANK="http://$BK:8090"
log() { echo "$(date +%T) $(date +%s) $*" | tee -a "$OUT/timeline.txt"; }
bank_state() { curl -s -o /dev/null -w '%{http_code}' -X POST "$BANK/sim/state" -H 'Content-Type: application/json' -d "{\"state\":\"$1\"}"; }
: > "$OUT/timeline.txt"

"$AP" reset.yml > "$OUT/reset.log" 2>&1 || { echo "초기화 실패"; exit 1; }
bank_state ok >/dev/null
"$A" moim-loadgen -m copy -a "src='$ROOT/tests/load/s1.js' dest=/opt/loadtest/s1.js" >/dev/null

# 총무의 입금 조회를 5초마다 보낸다(loadgen에서). 한 줄: S <epoch ms> <상태> <응답 ms> <본문 앞부분>
cat > "$OUT/sync_loop.sh" <<'EOF'
#!/bin/sh
cd /opt/loadtest
B=$(python3 -c 'import json;print(json.load(open("target.json"))["base"])')
python3 -c 'import json;t=json.load(open("target.json"));print(json.dumps({"loginId":t["loginId"],"password":t["password"]}))' > .login.json
curl -sk -c .jar -o /dev/null -H 'Content-Type: application/json' --data @.login.json "$B/api/login"; rm -f .login.json
end=$(( $(date +%s) + $1 ))
while [ "$(date +%s)" -lt "$end" ]; do
  s=$(date +%s%3N)
  r=$(curl -sk -b .jar -m 15 -X POST -w ' %{http_code} %{time_total}' "$B/api/deposits/sync")
  code=$(echo "$r" | awk '{print $(NF-1)}'); t=$(echo "$r" | awk '{printf "%d", $NF*1000}')
  echo "S $s $code $t $(echo "$r" | sed -E 's/ [0-9]+ [0-9.]+$//' | cut -c1-80)"
  sleep 5
done
rm -f .jar
EOF
"$A" moim-loadgen -m copy -a "src='$OUT/sync_loop.sh' dest=/opt/loadtest/sync_loop.sh mode=0755" >/dev/null

"$A" moim-loadgen -m shell -a "cd /opt/loadtest && nohup k6 run -q -e RUN=$RUN -e DURATION=7m s1.js > $RUN.out 2> $RUN.log &" >/dev/null
sleep 3
"$A" moim-loadgen -m shell -a "cd /opt/loadtest && nohup ./sync_loop.sh 410 > $RUN.sync 2>&1 &" >/dev/null
log "시작: 부하 7분, 입금 조회 5초마다"
sleep 60;  log "은행 느림(3초) $(bank_state slow)"
sleep 120; log "은행 중단(503) $(bank_state down)"
sleep 20
# 중단 중에 들어온 입금(장부에 없는 이름이라 '확인 필요'로 들어가야 함)
for n in 1 2 3; do curl -s -o /dev/null -X POST "$BANK/sim/deposit" -H 'Content-Type: application/json' -d "{\"name\":\"$RUN-중단중-$n\",\"amount\":30000}"; done
log "중단 중 입금 3건 넣음"
sleep 100; log "은행 정상 $(bank_state ok)"

until ! "$A" moim-loadgen -m shell -a "pgrep -f '[k]6 run|[s]ync_loop'" >/dev/null 2>&1; do sleep 10; done
log "끝"
"$A" moim-loadgen -m fetch -a "src=/opt/loadtest/$RUN.log dest='$OUT/k6.log' flat=yes" >/dev/null
"$A" moim-loadgen -m fetch -a "src=/opt/loadtest/$RUN.sync dest='$OUT/sync.log' flat=yes" >/dev/null
# 중단 중 입금이 장부에 들어왔는지
"$A" moim-db1 -b -m shell -a "sudo -u postgres psql -d moim -tAc \"select name, status from deposits where name like '$RUN-중단중-%' order by name\"" 2>/dev/null | sed 1d > "$OUT/deposits-after.txt"
python3 "$ROOT/tests/bank_report.py" "$OUT" | tee "$OUT/report.txt"
