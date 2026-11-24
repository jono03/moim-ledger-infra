#!/usr/bin/env bash
# LB 공인 주소로 API 점검(tests/api_check.py)을 돌린다. 시드 비밀번호는 .env.local에서 읽고 출력하지 않는다.
# 사용: bash tests/api_check_lb.sh | tests/mask_ip.sh   (끝나면 config/ansible에서 reset.yml로 데이터 초기화)
cd "$(dirname "$0")/.."
read -r LB BANK < <(cd terraform/infra && terraform output -json public_ips | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d["service_lb"], d["external"])')
set -a; . ./.env.local; set +a
MOIM_TLS_VERIFY=false .venv/bin/python tests/api_check.py "https://$LB" "http://$BANK:8090" 2>&1 | cut -c1-118
