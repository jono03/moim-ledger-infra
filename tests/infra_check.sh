#!/usr/bin/env bash
# Terraform으로 만든 인프라가 기대대로인지 확인한다(읽기만 한다).
# 사용: tests/infra_check.sh   (terraform/infra에서 apply가 끝난 뒤, VPN 연결 상태)
set -uo pipefail
cd "$(dirname "$0")/../terraform/infra"
fail=0
ok()  { echo "PASS $*"; }
bad() { echo "FAIL $*"; fail=1; }

state=$(terraform state list)
n_vm=$(grep -c '^module.vm\[.*\].cloudstack_instance.this$' <<<"$state")
[ "$n_vm" -eq 13 ] && ok "VM ${n_vm}대" || bad "VM ${n_vm}대 (13대여야 함)"
for r in cloudstack_vpc.service cloudstack_vpc.external cloudstack_vpc.vault \
         cloudstack_network.public cloudstack_network.app cloudstack_network.data \
         cloudstack_loadbalancer_rule.https cloudstack_port_forward.bastion; do
  grep -qx "$r" <<<"$state" && ok "$r" || bad "$r 없음"
done

bastion=$(terraform output -json public_ips | python3 -c 'import sys,json; print(json.load(sys.stdin)["bastion"])')
lb=$(terraform output -json public_ips | python3 -c 'import sys,json; print(json.load(sys.stdin)["service_lb"])')
key=~/.ssh/moim_ed25519
# VM을 다시 만들면 서버 키가 바뀌므로 확인용 known_hosts는 매번 새로 쓴다
kh=$(mktemp)
ssh_opts=(-i "$key" -o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new -o "UserKnownHostsFile=$kh")

for i in $(seq 1 20); do
  ssh "${ssh_opts[@]}" "ubuntu@$bastion" true 2>/dev/null && break
  sleep 6
done
if ssh "${ssh_opts[@]}" "ubuntu@$bastion" 'cat /etc/moim-role' 2>/dev/null | grep -q bastion; then
  ok "배스천 SSH (키 로그인)"
else
  bad "배스천 SSH 안 됨"
fi

# 배스천을 거쳐 각 구역의 VM 하나씩
# MTU가 맞지 않으면 SSH 키 교환에서 멈춘다. 큰 패킷이 같은 구역 안에서 지나가는지도 본다
if ssh "${ssh_opts[@]}" "ubuntu@$bastion" 'ping -c1 -W2 -M do -s 1422 10.10.1.11 >/dev/null && ip link show | grep -q "mtu 1450"' 2>/dev/null; then
  ok "MTU 1450, 1450바이트 패킷 통과"
else
  bad "MTU가 1450이 아니거나 큰 패킷이 버려짐"
fi

for ip in 10.10.1.11 10.10.2.11 10.10.3.11; do
  role=$(ssh "${ssh_opts[@]}" -o "ProxyCommand=ssh -i $key -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=$kh -W %h:%p ubuntu@$bastion" "ubuntu@$ip" 'cat /etc/moim-role' 2>/dev/null)
  [ -n "$role" ] && ok "배스천 경유 $ip ($role)" || bad "배스천 경유 $ip 접속 안 됨"
done

# 비밀번호 로그인은 꺼져 있어야 한다 (ssh는 실패 코드를 내므로 출력만 본다)
pw_out=$(ssh -o BatchMode=yes -o PubkeyAuthentication=no -o PreferredAuthentications=password -o ConnectTimeout=8 \
  -o StrictHostKeyChecking=accept-new -o "UserKnownHostsFile=$kh" "ubuntu@$bastion" true 2>&1)
if grep -q 'Permission denied (publickey)' <<<"$pw_out"; then
  ok "비밀번호 로그인 거부"
else
  bad "비밀번호 로그인 응답이 예상과 다름"
fi

# 데이터 구역은 바깥에서 직접 닿지 않아야 한다(공인 IP 없음, 배스천 외 SSH 막힘)
if ssh "${ssh_opts[@]}" -o ConnectTimeout=5 "ubuntu@10.10.3.11" true 2>/dev/null; then
  bad "데이터 구역에 배스천 없이 닿음"
else
  ok "데이터 구역은 배스천 없이 닿지 않음"
fi

echo
echo "LB 주소: $lb  (3단계 전에는 Nginx가 없어 응답하지 않는 게 정상)"
[ $fail -eq 0 ] && echo "전부 통과" || echo "실패 있음"
exit $fail
