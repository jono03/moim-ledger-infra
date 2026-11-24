#!/usr/bin/env bash
# DB(Patroni)와 Redis(Sentinel)의 지금 주 서버와 대기 상태를 본다.
# 사용: bash tests/ha_status.sh | tests/mask_ip.sh
cd "$(dirname "$0")/../config/ansible"
A=../../.venv/bin/ansible
echo "[Patroni]"
$A moim-db1 -b -m shell -a 'patronictl -c /etc/patroni/config.yml list' 2>/dev/null | grep -v '| CHANGED'
echo "[Sentinel: redis1, redis2, mon에서 각각]"
$A redis:monitoring -b -m shell -a "REDISCLI_AUTH='{{ redis_password }}' redis-cli -p 26379 SENTINEL masters | paste - - | grep -E '^(name|ip|flags|num-slaves|num-other-sentinels|quorum)\s' | tr '\t' '=' | tr '\n' ' '" 2>/dev/null | grep -v '| CHANGED' | sed 's/^/  /'
