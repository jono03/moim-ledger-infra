#!/usr/bin/env bash
# 보관 VPC 권한 시험: DB 서버의 백업 계정으로 목록·삭제·셸·덮어쓰기를 시도하면 거부되는지 본다.
# 사용: bash tests/vault_check.sh | tests/mask_ip.sh
cd "$(dirname "$0")/../config/ansible"
A=../../.venv/bin/ansible
latest=$($A moim-backup -b -m shell -a 'ls -t /srv/backup/incoming | head -1' 2>/dev/null | tail -1)
for c in "ls /srv/backup/incoming" "rm -f /srv/backup/incoming/x" "bash" "$latest"; do
  echo "- 시도: $c"
  $A moim-db1 -b -m shell -a "sudo -u postgres ssh -i /var/lib/postgresql/.ssh/backup_ed25519 -o BatchMode=yes -o IdentitiesOnly=yes -o UserKnownHostsFile=/var/lib/postgresql/.ssh/known_hosts_backup backup-in@{{ vault_public_ip }} '$c' </dev/null >/tmp/v 2>&1; rc=\$?; grep -v Pseudo /tmp/v; rm -f /tmp/v; echo \"  종료 코드 \$rc\"" 2>/dev/null | grep -v '| CHANGED' | sed 's/^/  /'
done
echo "- 보관 VPC에 쌓인 백업(최근 3개)"
$A moim-backup -b -m shell -a 'ls -l /srv/backup/incoming | tail -3' 2>/dev/null | grep -v '| CHANGED' | sed 's/^/  /'
