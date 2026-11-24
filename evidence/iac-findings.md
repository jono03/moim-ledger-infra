# 코드 점검 결과와 조치 (11/21)

실행: `tests/check-iac.sh` (fmt, validate, tflint, trivy, checkov, 정책 단위 시험, plan 정책 검사, gitleaks)
처음 결과는 `iac-check-before.txt`, 조치 뒤 결과는 `iac-check-final.txt`.

| # | 도구 | 발견 | 조치 | 재검사 |
|---|---|---|---|---|
| 1 | tflint | VM 모듈에 `required_version` 없음 | `modules/vm/versions.tf`에 `>= 1.0` 추가 | 통과 |
| 2 | tflint | VM 모듈의 provider 버전 고정 없음 | `~> 0.5.0`으로 고정 | 통과 |
| 3 | gitleaks | 22건. 전부 git 제외 파일(`.env.local`, `terraform.tfvars`, `secrets.yml`, `.terraform`) | 커밋될 파일만 검사하도록 범위 조정. 커밋될 파일에서는 0건 | 통과 |
| 4 | 정책(직접 작성) | SSH를 0.0.0.0/0에 연 plan을 넣었을 때 보관 VPC 규칙만 못 잡음. 관리자 대역과 아직 모르는 공인 IP를 한 목록으로 합쳐서, plan에서 목록 전체가 "모름"이 됨 | ACL 규칙을 출발지별로 나눔 (`acl.tf`) | 3곳 모두 걸러냄 |
| 5 | 직접 확인 | `terraform show -json` 결과(`plan.json`)에 API 키가 평문으로 들어감. git 제외 목록에 없었고 gitleaks 기본 규칙도 못 잡음 | `.gitignore`에 추가, gitleaks에 plan JSON 전용 규칙 추가 (`.gitleaks.toml`) | 새 규칙이 키 2개를 잡음 |

## 조치하지 않은 것

| 도구 | 결과 | 이유 |
|---|---|---|
| checkov | 검사 0건 | CloudStack provider용 내장 규칙이 없다. 같은 역할은 직접 쓴 정책(`terraform/policy`)이 한다 |
| trivy | 0건 | CloudStack 관련 내장 규칙이 1개뿐이고(VM user_data의 비밀 값), 해당 사항 없음 |

## 직접 쓴 정책 (`terraform/policy/terraform.rego`)

1. SSH(22)를 0.0.0.0/0에 열지 않는다
2. DB(5432)·Redis(6379)를 포트포워딩하지 않는다. 로드 밸런서는 80/443만
3. 모든 자원 이름은 `moim-`으로 시작한다
4. 루트 디스크 20GB, VM 15대 상한
5. VM은 `expunge = true` (지운 VM이 쿼터를 잡지 않게)

단위 시험(`terraform_test.rego`) 5개는 일부러 규칙을 어긴 입력이 걸러지는지 본다.
