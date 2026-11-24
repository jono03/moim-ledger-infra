#!/usr/bin/env bash
# 접근 경로 시험: 관리자 PC, 배스천, 앱 서버에서 열려야 할 길과 막혀야 할 길을 확인한다(읽기만 한다).
# 사용: bash tests/net_check.sh | tests/mask_ip.sh   (VPN 연결 상태)
cd "$(dirname "$0")/.."
read -r LB BANK < <(cd terraform/infra && terraform output -json public_ips | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d["service_lb"], d["external"])')
BASTION=$(grep -oE 'ubuntu@[0-9.]+' config/ansible/inventory.ini | head -1 | cut -d@ -f2)
probe() { nc -z -G 4 "$1" "$2" >/dev/null 2>&1 && echo 열림 || echo 닫힘; }
bprobe() { ssh -F config/ansible/ssh.cfg -o BatchMode=yes moim-bastion "nc -z -w 4 $1 $2 2>/dev/null && echo 열림 || echo 닫힘"; }
echo "[관리자 PC(학교 VPN) → 공인 주소]"
for p in 443 80 22 5432 6379 8000; do printf '  LB:%-5s   %s\n' "$p" "$(probe "$LB" $p)"; done
for p in 22 5432; do printf '  배스천:%-5s %s\n' "$p" "$(probe "$BASTION" $p)"; done
echo "[관리자 PC → 내부 주소 직접]"
printf '  app1:22             %s\n' "$(nc -z -G 4 10.10.2.11 22 >/dev/null 2>&1 && echo 열림 || echo '닫힘(경로 없음)')"
printf '  배스천 거쳐 app1:22  %s\n' "$(bprobe 10.10.2.11 22)"
echo "[배스천(공개 구역) → 다른 구역]"
printf '  db1:5432     %s\n' "$(bprobe 10.10.3.11 5432)"
printf '  redis1:6379  %s\n' "$(bprobe 10.10.2.21 6379)"
printf '  app1:8000    %s   (Nginx가 있는 공개 구역이라 허용)\n' "$(bprobe 10.10.2.11 8000)"
echo "[앱 서버(app1) → 밖]"
cd config/ansible && ../../.venv/bin/ansible moim-app1 -m shell -a "
  echo \"  인터넷 example.com  \$(curl -s -o /dev/null -m 5 -w '%{http_code}' https://example.com)\"
  echo \"  인터넷 1.1.1.1      \$(curl -s -o /dev/null -m 5 -w '%{http_code}' https://1.1.1.1)\"
  echo \"  가짜 은행 8090      \$(curl -s -o /dev/null -m 5 -w '%{http_code}' http://$BANK:8090/health)\"" 2>/dev/null | grep -v '| CHANGED'
echo "  (000 = 연결 안 됨)"
