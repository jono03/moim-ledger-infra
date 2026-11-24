#!/usr/bin/env bash
# S4 보안 사고: 은행 연결 키 유출 → 낯선 주소에서 사용 + 앱 서버 외부 통신 → 탐지 → 키 교체 → 외부 통신 기본 차단.
# 데이터는 전부 가짜. 키 값은 화면·로그에 남기지 않는다(권한 600 임시 파일로만 다룸).
# 사용: tests/s4_measure.sh <RUN 이름>   (VPN 연결 상태, terraform/infra에서 apply 가능해야 함)
set -uo pipefail
RUN=${1:-s4}
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/config/ansible"
OUT="$ROOT/scenarios/s4/$RUN"; mkdir -p "$OUT"
A=../../.venv/bin/ansible
TMP=$(mktemp -d); chmod 700 "$TMP"; trap 'rm -rf "$TMP"' EXIT
log() { echo "$(date +%T) $*" | tee -a "$OUT/timeline.txt"; }
: > "$OUT/timeline.txt"
mask() { sed -E 's/[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/x.x.x.x/g'; }

read -r LB BANK < <(cd "$ROOT/terraform/infra" && terraform output -json public_ips | python3 -c 'import sys,json; d=json.load(sys.stdin); print(d["service_lb"], d["external"])')
ACC="900-12-345678"
egress() { $A moim-app1 -m shell -a "curl -s -o /dev/null -m 5 -w '%{http_code}' -I https://example.com; true" 2>/dev/null | tail -1; }
attacker() { curl -s -o /dev/null -m 10 -w '%{http_code}' -H @"$TMP/hdr" "http://$BANK:8090/v1/accounts/$ACC/transactions"; }
app_call() {  # 총무로 로그인해 앱 API 호출 (비밀번호는 .env.local에서 읽고 출력하지 않음)
  ( set -a; . "$ROOT/.env.local"; set +a
    LB="$LB" "$ROOT/.venv/bin/python" - "$@" <<'PY'
import os, sys, httpx
c = httpx.Client(base_url=f"https://{os.environ['LB']}", verify=False, timeout=15)
for _ in range(3):
    try:
        r = c.post("/api/login", json={"loginId": "chongmu", "password": os.environ["MOIM_SEED_PASSWORD"]})
        if r.status_code == 200: break
    except httpx.HTTPError: pass
else:
    print("로그인 실패", getattr(locals().get("r"), "status_code", "ERR"))
for path in sys.argv[1:]:
    for _ in range(3):  # LB 연결 끊김(infra-findings 20번)은 다시 시도
        try:
            r = c.post(path); print(path, r.status_code); break
        except httpx.HTTPError as e: err = e
    else: print(path, "ERR", type(err).__name__)
PY
  )
}

# 개선 전 상태에서 시작: 앱 구역 외부 통신이 닫혀 있으면 연다(재생성 직후는 닫혀 있음)
egress_apply() {  # $1=true|false. plan에 앱 구역 ACL 말고 다른 변경이 있으면 멈춤
  ( cd "$ROOT/terraform/infra"
    terraform plan -var app_egress_open=$1 -out="$TMP/egress.tfplan" -no-color > "$TMP/plan.txt" 2>&1
    changed=$(grep -E '^  # ' "$TMP/plan.txt" | sed -E 's/^  # //')
    if [ "$(echo "$changed" | grep -vc 'cloudstack_network_acl_rule.app will be updated in-place')" != 0 ] || [ -z "$changed" ]; then
      echo "예상과 다른 변경이 있어 apply 하지 않음: $changed"; exit 1
    fi
    terraform apply -no-color "$TMP/egress.tfplan" 2>&1 | grep -E 'Modifications complete|Error' | sed -E 's/apiKey=[^& ]*/apiKey=REDACTED/g' | mask )
}
if [ "$(egress)" = 000 ]; then
  log "준비: 앱 구역 외부 통신을 개선 전처럼 연다"
  egress_apply true | tee -a "$OUT/timeline.txt"; sleep 15
fi

log "== 사고 전 상태"
log "앱 서버 → 인터넷(example.com) 응답: $(egress)  (000이면 막힘)"

# 1. 유출: 현재 은행 키가 저장소에 올라갔다고 가정. 공격자가 그 키를 손에 넣음
$A moim-db1 -b -m shell -a "sudo -u postgres psql -d moim -tAc 'select api_key from bank_link where id = 1'" 2>/dev/null | sed -n 2p > "$TMP/key"
[ -s "$TMP/key" ] || { log "키를 읽지 못함"; exit 1; }
printf 'X-API-Key: %s\n' "$(cat "$TMP/key")" > "$TMP/hdr"
log "1. 유출 가정: 현재 은행 연결 키(garam_…) 확보"
printf 'conn = connect("http://bank:8090", "%s")\n' "$(cat "$TMP/key")" > "$TMP/client.py"
gitleaks detect --source "$TMP" --no-git --config "$ROOT/.gitleaks.toml" --no-banner --redact --report-format json --report-path "$TMP/gl.json" >/dev/null 2>&1
log "   커밋 전 검사(gitleaks)였다면: $(python3 -c "import json;print([f['RuleID'] for f in json.load(open('$TMP/gl.json'))])")"

# 2. 낯선 주소(관리자 PC, 서비스 VPC 아님)에서 키 사용
T_USE=$(date +%s)
log "2. 낯선 주소에서 키로 거래 내역 조회: $(attacker)"
log "   앱 서버에서 인터넷으로 나가는 통신: $(egress)  (유출 경로가 될 수 있음)"

# 3. 탐지
until st=$(ssh -F ssh.cfg -o BatchMode=yes moim-bastion "curl -s http://10.10.1.21:9093/api/v2/alerts" 2>/dev/null \
  | python3 -c "import sys,json;print(' '.join(sorted({a['labels']['alertname'] for a in json.load(sys.stdin) if a['status']['state']=='active'})))" 2>/dev/null) \
  && [[ "$st" == *은행키외부사용* ]]; do sleep 5; done
T_DET=$(date +%s)
log "3. 탐지: 알림 '은행키외부사용' (키 사용 후 $((T_DET - T_USE))초)"

# 4. 차단: 앱 기능으로 키 교체 → 은행이 예전 키를 바로 무효화
log "4. 키 교체: $(app_call /api/bank/rotate-key | tr '\n' ' ')"
T_ROT=$(date +%s)
after=$(attacker)
log "   유출된 키로 다시 조회: $after  (401이면 차단)"
log "   앱의 입금 조회는 새 키로 정상: $(app_call /api/deposits/sync | tr '\n' ' ')"
if [ "$after" = 401 ]; then log "   키 사용 → 차단 $((T_ROT - T_USE))초"; else log "   차단 안 됨 (유출 키 응답 $after)"; exit 1; fi

# 5. 재발 방지: 앱 구역 외부 통신 기본 차단 (은행 주소만 허용, 나머지는 명시적으로 거부)
log "5. 외부 통신 차단 apply"
egress_apply false | tee -a "$OUT/timeline.txt"; sleep 15
cd "$ROOT/config/ansible"
log "   앱 서버 → 인터넷: $(egress)  (000이면 막힘)"
log "   앱의 입금 조회(은행만 허용): $(app_call /api/deposits/sync | tr '\n' ' ')"
log "== 끝"
