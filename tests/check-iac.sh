#!/usr/bin/env bash
# 로컬에서 코드 점검을 한 번에 돌린다. CI(.github/workflows/check.yml)와 같은 순서.
# plan 결과 정책 검사는 Solid Cloud 접속이 필요해 마지막에 따로 한다(plan.json이 있을 때만).
# plan.json은 API 키가 든 variables를 빼고 만들고, 검사가 끝나면 지운다:
#   terraform plan -out=/tmp/p.tfplan && terraform show -json /tmp/p.tfplan \
#     | python3 -c "import json,sys;d=json.load(sys.stdin);d.pop('variables',None);d.pop('configuration',None);json.dump(d,sys.stdout)" > plan.json && rm /tmp/p.tfplan
set -uo pipefail
cd "$(dirname "$0")/../terraform/infra"
fail=0
step() { echo; echo "== $1"; shift; "$@" || { echo "!! 실패: $*"; fail=1; }; }

step "fmt"       terraform fmt -check -recursive
step "validate"  terraform validate -no-color
step "tflint"    ../../.tools/tflint --recursive
step "trivy"     trivy config --quiet --exit-code 1 --severity HIGH,CRITICAL .
step "checkov"   ../../.venv/bin/python -m checkov.main -d . --quiet --compact --framework terraform
step "정책 단위 시험" conftest verify -p ../policy
if [ -f plan.json ]; then
  step "plan 정책 검사" conftest test plan.json -p ../policy
fi
# 커밋될 파일만 검사한다(.env.local, tfvars 같은 git 제외 파일은 원래 로컬에만 둔다)
scan_commitable() {
  local tmp; tmp=$(mktemp -d)
  (cd ../.. && git ls-files -co --exclude-standard -z | tar --null -T - -cf - | tar -xf - -C "$tmp")
  gitleaks dir "$tmp" --no-banner --redact --config ../../.gitleaks.toml; local rc=$?
  rm -rf "$tmp"; return $rc
}
step "gitleaks (커밋될 파일)" scan_commitable
echo
[ $fail -eq 0 ] && echo "전부 통과" || echo "실패한 단계가 있다"
exit $fail
