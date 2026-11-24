#!/usr/bin/env bash
# 배포에 쓰는 비밀 값을 만든다. 이미 있으면 그대로 둔다. 값은 화면에 출력하지 않는다.
# 시험 계정 비밀번호와 은행 초기 키는 프로젝트 루트의 .env.local 값을 쓴다.
set -euo pipefail
cd "$(dirname "$0")"
out=group_vars/all/secrets.yml
if [ -f "$out" ]; then
  # 나중에 추가된 키만 덧붙인다(기존 값은 건드리지 않음)
  gen0() { python3 -c 'import secrets; print(secrets.token_urlsafe(24))'; }
  grep -q '^patroni_rest_password:' "$out" || echo "patroni_rest_password: \"$(gen0)\"" >> "$out"
  grep -q '^backup_passphrase:' "$out" || echo "backup_passphrase: \"$(gen0)$(gen0)\"" >> "$out"
  grep -q '^db_superuser_password:' "$out" || echo "db_superuser_password: \"$(gen0)\"" >> "$out"
  echo "$out 이미 있음 (빠진 키만 추가)"; exit 0
fi
set -a; . ../../.env.local; set +a
gen() { python3 -c 'import secrets; print(secrets.token_urlsafe(24))'; }
umask 077
cat > "$out" <<EOV
seed_password: "${MOIM_SEED_PASSWORD}"
bank_initial_key: "${MOIM_BANK_INITIAL_KEY}"
db_password: "$(gen)"
db_replication_password: "$(gen)"
redis_password: "$(gen)"
grafana_admin_password: "$(gen)"
patroni_rest_password: "$(gen)"
backup_passphrase: "$(gen)$(gen)"
db_superuser_password: "$(gen)"
EOV
echo "$out 만듦"
