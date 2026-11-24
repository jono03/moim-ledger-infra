#!/usr/bin/env bash
# 전체 재생성: destroy → apply → 인벤토리 → SSH 대기 → Ansible → 외부 통신 닫기 → 점검. 단계마다 시각을 남긴다.
# 사용: tests/rebuild.sh <RUN 이름> [--keep]   (--keep이면 destroy를 건너뛰고 apply부터)
# Ansible 추가 변수: ANSIBLE_EXTRA='{"patroni_enabled": false}' tests/rebuild.sh <RUN>  (S1 개선 전 구성)
# 필요: VPN 연결. terraform.tfvars, .env.local, group_vars/all/secrets.yml이 이미 있어야 함(값은 읽지 않음)
set -uo pipefail
RUN=${1:?RUN 이름}; KEEP=${2:-}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TF="$ROOT/terraform/infra"; AN="$ROOT/config/ansible"
OUT="$ROOT/evidence/rebuild/$RUN"; mkdir -p "$OUT"
A="$ROOT/.venv/bin/ansible"; AP="$ROOT/.venv/bin/ansible-playbook"
: > "$OUT/timeline.txt"
# plan 파일에는 API 키가 들어 있다. 증거 폴더가 아니라 임시 폴더에 두고 끝나면(실패해도) 지운다
# Terraform 오류 로그에는 API 키가 든 요청 주소가 찍힐 수 있다(infra-findings 5번). 끝날 때(실패해도) 로그의 키·서명·주소를 가린다
PD=$(mktemp -d); chmod 700 "$PD"
cleanup() { rm -rf "$PD"; for f in "$OUT"/*.log; do [ -f "$f" ] && sed -i '' -E 's/(apiKey|apikey|signature)=[^& "]*/\1=REDACTED/g; s/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/x.x.x.x/g' "$f"; done; }
trap cleanup EXIT
S0=$(date +%s)
log() { echo "$(date +%T) [+$(( $(date +%s) - S0 ))s] $*" | tee -a "$OUT/timeline.txt"; }
mask() { sed -E 's/apiKey=[^& ]*/apiKey=REDACTED/g; s/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/x.x.x.x/g'; }
step() { local t=$(date +%s); "$@"; local rc=$?; log "   ($(( $(date +%s) - t ))초, exit $rc)"; return $rc; }
# plan에 허용한 자원 외의 변경이 있으면 멈춘다. 허용 목록은 정규식(자원 주소)
plan_only() {
  local allow=$1 planf=$2; shift 2
  (cd "$TF" && terraform plan -no-color -out="$planf" "$@" > "$planf.txt" 2>&1) || { log "plan 실패"; tail -5 "$planf.txt" | mask; return 1; }
  grep -E '^  # |^Plan:' "$planf.txt" | mask > "$OUT/$(basename "$planf" .tfplan)-plan.txt"
  local bad; bad=$(grep -E '^  # ' "$planf.txt" | grep -vE "$allow")
  [ -z "$bad" ] || { log "예상 밖 변경 → 중단"; echo "$bad" | mask | tee -a "$OUT/timeline.txt"; return 1; }
  log "   $(grep -E '^Plan:|No changes' "$planf.txt" | head -1)"
}

cd "$TF"
if [ "$KEEP" != "--keep" ]; then
  log "1. destroy"
  plan_only 'will be destroyed$' "$PD/destroy.tfplan" -destroy || exit 1
  step bash -c "cd '$TF' && terraform apply -no-color '$PD/destroy.tfplan' > '$OUT/destroy.log' 2>&1" || { tail -5 "$OUT/destroy.log" | mask; exit 1; }
fi

log "2. apply (VM 동시 생성 3개, 구축 동안만 앱 구역 외부 통신 열기)"
plan_only 'will be created$|will be updated in-place$|must be replaced$' "$PD/apply.tfplan" -var app_egress_open=true || exit 1
step bash -c "cd '$TF' && terraform apply -no-color -parallelism=3 '$PD/apply.tfplan' > '$OUT/apply.log' 2>&1" || { grep -E 'Error' "$OUT/apply.log" | mask | head -5; exit 1; }
grep -E 'cloudstack_instance.this: Creation complete' "$OUT/apply.log" | sed -E 's/.*vm\["([a-z0-9]+)"\].*after ([0-9ms]+).*/\1 \2/' | tr '\n' ' ' | sed 's/^/   VM: /' | tee -a "$OUT/timeline.txt"; echo | tee -a "$OUT/timeline.txt"

log "3. 인벤토리, 예전 호스트 키·SSH 연결 정리"
terraform output -raw ansible_inventory > "$AN/inventory.ini"
# 측정 스크립트가 쓰는 배스천 SSH 설정도 새 공인 IP로 (재생성마다 IP가 바뀜)
sed "s/BASTION_IP/$(grep -oE 'ubuntu@[0-9.]+' "$AN/inventory.ini" | head -1 | cut -d@ -f2)/" "$AN/ssh.cfg.example" > "$AN/ssh.cfg"
for h in $(awk -F'ansible_host=' '/^moim-/{split($2,a," ");print a[1]}' "$AN/inventory.ini" | sort -u); do
  ssh-keygen -R "$h" -f ~/.ssh/known_hosts >/dev/null 2>&1; ssh-keygen -R "$h" -f ~/.ssh/known_hosts_moim >/dev/null 2>&1
done
pkill -f "$HOME/.ansible/cp/" 2>/dev/null; rm -f "$HOME"/.ansible/cp/* 2>/dev/null
log "   VM $(grep -c '^moim-' "$AN/inventory.ini")대"

log "4. SSH 대기 (최대 10분. 3분 넘게 안 열리는 VM은 한 번 재부팅)"
cd "$AN"
# 응답한 VM 수를 센다(오류만 나고 출력이 없을 때 "다 됨"으로 착각하지 않게)
n_all=$(grep -c '^moim-' inventory.ini); rebooted=""; W0=$(date +%s)
# 횟수가 아니라 시각으로 센다. ping이 시간 초과로 출력 없이 끝나도 "안 열린 VM" = 전체 - 응답한 VM
while [ $(( $(date +%s) - W0 )) -lt 600 ]; do
  pkill -f "$HOME/.ansible/cp/" 2>/dev/null
  timeout 90 "$A" all -m ping -o -f 13 > "$PD/ping.txt" 2>/dev/null
  ok=$(grep -c 'SUCCESS' "$PD/ping.txt"); [ "$ok" = "$n_all" ] && break
  down=$(grep -o '^moim-[a-z0-9]*' inventory.ini | sort -u | grep -vxF -f <(grep SUCCESS "$PD/ping.txt" | grep -o '^moim-[a-z0-9]*'; echo NONE) | tr '\n' ' ')
  # 첫 부팅에서 cloud-init이 실패하면 SSH 서버 키가 없어 sshd가 안 뜬다(infra-findings 32번). 재부팅하면 풀림
  if [ -z "$rebooted" ] && [ $(( $(date +%s) - W0 )) -ge 180 ] && [ -n "${down// }" ]; then
    log "   3분 넘게 안 열림: $down → 재부팅"; rebooted="$down"
    "$ROOT/.venv/bin/python" "$ROOT/tests/cs_reboot.py" $down | tee -a "$OUT/timeline.txt"
  fi
  sleep 15
done
[ "$ok" = "$n_all" ] && log "   ${ok}/${n_all}대 접속됨${rebooted:+ (재부팅: $rebooted)}" || { log "   ${ok}/${n_all}대만 접속됨"; exit 1; }

log "5. Ansible site.yml"
step bash -c "'$AP' site.yml ${ANSIBLE_EXTRA:+-e '$ANSIBLE_EXTRA'} > '$OUT/site.log' 2>&1"; rc=$?
if [ $rc != 0 ]; then
  log "   실패 대상: $(awk '/^fatal|UNREACHABLE/{print $2}' "$OUT/site.log" | sort -u | tr '\n' ' ') → 한 번 더 (멱등)"
  step bash -c "'$AP' site.yml ${ANSIBLE_EXTRA:+-e '$ANSIBLE_EXTRA'} > '$OUT/site2.log' 2>&1" || { grep -A3 '^fatal' "$OUT/site2.log" | mask | head -10; exit 1; }
fi

log "6. 앱 구역 외부 통신 닫기 (기본값)"
plan_only 'cloudstack_network_acl_rule.app will be updated in-place$' "$PD/egress.tfplan" || exit 1
step bash -c "cd '$TF' && terraform apply -no-color '$PD/egress.tfplan' > '$OUT/egress.log' 2>&1"

log "7. 점검"
bash "$ROOT/tests/infra_check.sh" 2>&1 | mask > "$OUT/infra-check.txt"; log "   기반 점검: $(tail -1 "$OUT/infra-check.txt")"
"$AP" reset.yml > "$OUT/reset.log" 2>&1
read -r LB BK < <(cd "$TF" && terraform output -json public_ips | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d["service_lb"], d["external"])')
for i in 1 2 3; do
  ( set -a; . "$ROOT/.env.local"; set +a; MOIM_TLS_VERIFY=false "$ROOT/.venv/bin/python" "$ROOT/tests/api_check.py" "https://$LB" "http://$BK:8090" ) 2>&1 | mask > "$OUT/api-check.txt"
  p=$(grep -c '^PASS' "$OUT/api-check.txt"); [ "$p" = 36 ] && break
  log "   API 점검 ${i}회차 ${p}/36 (LB 연결 끊김 가능) → 초기화 후 다시"; "$AP" reset.yml >> "$OUT/reset.log" 2>&1
done
log "   API 점검: PASS $(grep -c '^PASS' "$OUT/api-check.txt") FAIL $(grep -c '^FAIL' "$OUT/api-check.txt")"
ssh -F ssh.cfg -o BatchMode=yes moim-bastion "curl -s http://10.10.1.21:9090/api/v1/targets?state=active" | python3 -c "import sys,json,collections; t=json.load(sys.stdin)['data']['activeTargets']; print(len(t), dict(collections.Counter(x['health'] for x in t)))" | sed 's/^/   Prometheus 대상 /' | tee -a "$OUT/timeline.txt"
"$A" moim-db1 -b -m shell -a "patronictl -c /etc/patroni/config.yml list" 2>/dev/null | grep 'moim-db' | mask | sed 's/^/   /' | tee -a "$OUT/timeline.txt"
# Redis Sentinel: 세 곳이 같은 주 서버를 보고 서로를 아는지, 대기 서버가 붙었는지
"$A" redis:monitoring -b -m shell -a "REDISCLI_AUTH='{{ redis_password }}' redis-cli -p 26379 SENTINEL masters | paste - - | grep -E '^(ip|num-slaves|num-other-sentinels)\s' | tr '\t' '=' | tr '\n' ' '" 2>/dev/null | grep -E 'ip=' | sed -E 's/10\.10\.2\.21/redis1/; s/10\.10\.2\.22/redis2/; s/^/   Sentinel /' | tee -a "$OUT/timeline.txt"
# 주 서버 쪽 정보만 보면 놓친다(infra-findings 39): Sentinel이 대기 서버에 실제로 붙어 있는지(flags에 s_down·disconnected가 없어야 승격 후보)
"$A" redis:monitoring -b -m shell -a "REDISCLI_AUTH='{{ redis_password }}' redis-cli -p 26379 SENTINEL replicas moim | paste - - | grep -E '^(ip|flags)\s' | tr '\t' '=' | tr '\n' ' '" 2>/dev/null | grep -E 'flags=' | sed -E 's/10\.10\.2\.21/redis1/; s/10\.10\.2\.22/redis2/; s/^/   Sentinel 대기 서버 /' | tee -a "$OUT/timeline.txt"
# Redis 두 대 모두 비밀번호 없이는 접속되지 않아야 한다(NOAUTH)
"$A" redis -b -m shell -a "echo \"\$(hostname) 비밀번호 없이 PING: \$(redis-cli PING 2>&1 | head -1)\"" 2>/dev/null | grep 'PING' | sed 's/^/   /' | tee -a "$OUT/timeline.txt"
log "끝 (전체 $(( $(date +%s) - S0 ))초)"
