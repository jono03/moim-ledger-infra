#!/usr/bin/env bash
# 백업 → 복구 실측. 주 서버에서 백업을 뜨고, 그 뒤에 쓰기를 더 한 다음,
# 보관 VPC의 최신 백업을 가져와 별도 DB(moim_restore)로 복원해 건수를 비교한다.
# 사용: tests/backup_restore.sh <RUN 이름>
set -uo pipefail
RUN=${1:-restore}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/config/ansible"
OUT="$ROOT/evidence/backup/$RUN"; mkdir -p "$OUT"
A=../../.venv/bin/ansible
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
log() { echo "$(date +%T) $*" | tee -a "$OUT/timeline.txt"; }
: > "$OUT/timeline.txt"
sql() { $A "$1" -b -m shell -a "sudo -u postgres psql -d ${3:-moim} -tAc \"$2\"" 2>/dev/null | sed 1d; }

for h in moim-db1 moim-db2; do
  [ "$($A $h -m shell -a 'curl -s -o /dev/null -w %{http_code} http://127.0.0.1:8008/primary' 2>/dev/null | tail -1)" = 200 ] && P=$h
done
log "주 서버: $P"
COUNT="select (select count(*) from expenses)||' '||(select count(*) from deposits)||' '||(select count(*) from users)"

# 1. 백업
$A "$P" -b -m shell -a "systemctl start moim-backup" >/dev/null 2>&1
read -r E0 D0 U0 <<<"$(sql "$P" "$COUNT")"
log "1. 백업 완료. 그 시점 지출 $E0, 입금 $D0, 사용자 $U0"

# 2. 백업 뒤 쓰기 (다음 백업 전에 장애가 나면 잃는 부분 = RPO)
sql "$P" "insert into expenses (date, title, category, amount, memo, created_by) select current_date, 'rpo-$RUN-'||g, '기타', 1, '', '시험' from generate_series(1,5) g" >/dev/null
read -r E1 D1 U1 <<<"$(sql "$P" "$COUNT")"
log "2. 백업 뒤 지출 5건 추가 → 지출 $E1"

# 3. 복구: 보관 서버에서 최신 백업을 가져와 별도 DB로 복원
T0=$(date +%s)
LATEST=$($A moim-backup -b -m shell -a "ls -1t /srv/backup/incoming/*.dump.enc | head -1" 2>/dev/null | tail -1)
log "3. 복구 시작: $(basename "$LATEST")"
$A moim-backup -b -m fetch -a "src=$LATEST dest=$TMP/latest.enc flat=yes" >/dev/null
$A "$P" -b -m copy -a "src=$TMP/latest.enc dest=/tmp/latest.enc owner=postgres mode=0600" >/dev/null
$A "$P" -b -m shell -a "sudo -u postgres dropdb --if-exists moim_restore && sudo -u postgres createdb moim_restore && \
  openssl enc -d -aes-256-cbc -pbkdf2 -pass file:/etc/moim-backup.pass -in /tmp/latest.enc | sudo -u postgres pg_restore -d moim_restore --no-owner; rm -f /tmp/latest.enc" >/dev/null 2>&1
T1=$(date +%s)
read -r ER DR UR <<<"$(sql "$P" "$COUNT" moim_restore)"
log "   복구 끝: $((T1 - T0))초. 복원본 지출 $ER, 입금 $DR, 사용자 $UR"

# 4. 비교
[ "$ER $DR $UR" = "$E0 $D0 $U0" ] && log "4. 복원본 = 백업 시점 원본 (일치)" || log "4. 불일치: 원본 $E0 $D0 $U0 / 복원 $ER $DR $UR"
log "   백업 뒤에 쓴 지출 $((E1 - E0))건은 복원본에 없음 → RPO는 백업 주기(15분)"
sql "$P" "select pg_size_pretty(pg_database_size('moim'))" | sed 's/^/   DB 크기 /' | tee -a "$OUT/timeline.txt"
$A "$P" -b -m shell -a "sudo -u postgres dropdb moim_restore" >/dev/null 2>&1
log "   시험용 DB 삭제"
