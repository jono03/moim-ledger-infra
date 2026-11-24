# 모임장부

동아리·모임 회비 관리 서비스. 회비를 청구하고, 은행 입금 내역을 자동으로 대조하고, 지출 장부를 회원 모두에게 공개한다.
단국대 「인프라 설계 및 구축」 기말 과제로 Solid Cloud(CloudStack 4.19)에 Terraform과 Ansible로 구축했다. 데이터와 은행은 전부 가짜다.

- 리포트: `docs/REPORT.pdf` (같은 내용 `docs/REPORT.md`)
- 시연 영상: `evidence/video/demo.mp4`
- 근거 캡처: `evidence/captures/` (리포트의 "캡처 NNN"이 파일 번호)
- 시나리오 기록: `scenarios/`, AI 활용 기록: `ai-log.md`
- 저장소: https://github.com/jono03/moim-ledger-infra

## 구성

![구성도](docs/report/png/d2_architecture.png)

- VPC 3개: 서비스(공개·앱·데이터 구역), 외부 기관(가짜 은행·부하 발생기), 보관(백업)
- 공개 구역: LB → Nginx 2대(TLS), 배스천, 관측(Prometheus·Alertmanager·Grafana)
- 앱 구역: 앱 2대(FastAPI), Redis 2대(세션, 주·대기, Sentinel 3개가 자동 전환. 세 번째는 mon)
- 데이터 구역: PostgreSQL 2대, 동기 복제, Patroni + etcd 3대(db1·db2·mon)로 자동 전환
- 앱 구역은 인터넷으로 나갈 수 없다(은행 주소만 허용)
- 백업: 15분마다 주 DB에서 암호화해 보관 VPC로 밀어 넣음. 보관 쪽은 새 파일 쓰기만 가능

설계 변경과 이유는 `docs/CHANGES.md`, 구축 중 만난 문제는 `evidence/infra-findings.md`.

## 주요 수치

| 항목 | 결과 | 근거 |
|---|---|---|
| 부하 | 피크 목표 100건/초에서 p95 읽기 87ms·쓰기 89ms, 실패 0. 200건/초는 앱 작업자 2개로 p95 135ms | 리포트 7.1, `evidence/load/` |
| S1 DB 장애 | 쓰기 공백 약 100초(수동 승격) → 29~34초(Patroni 자동 전환, 3회). 응답 200 쓰기 유실 0 | 리포트 8장, `scenarios/s1/` |
| S1 네트워크 분리 | 예전 주 서버가 스스로 강등, 장부 갈라짐 없음, 유실 0 | 리포트 8.5 |
| Nginx 장애 | 1대를 죽여도 실패 7/3,601, 쓰기 유실 0. 시험으로 알림 공백을 찾아 `Nginx중단` 규칙 추가, 재시험에서 90초 뒤 알림 | 리포트 7.2, `evidence/nginx/` |
| Redis 장애 | 5.9·6.6·6.6초 만에 전환(3회째는 처음부터 다시 만든 구성), 다시 로그인 0 | 리포트 7.2, `evidence/redis/` |
| S4 은행 키 유출 | 탐지 18~19초, 키 교체로 차단 19~24초, 앱 서버 인터넷 통신 차단 | 리포트 9장, `scenarios/s4/` |
| 백업 복구 | 복호화·복원 5~6초, 원본과 일치. RPO는 백업 주기 15분 | 리포트 7.4, `evidence/backup/` |
| 재현성 | destroy부터 다시 만들기 5회(final1~final5, 중간에 멈춘 회차는 이어서 진행). 마지막 final5 점검: API 36/36, 감시 대상 21개 up, Sentinel 대기 서버 정상 | 리포트 5.3, `evidence/rebuild/` |
| 코드 점검 | fmt, validate, tflint, trivy, checkov, 정책 단위 시험 5·plan 검사 7, gitleaks 모두 통과 | `evidence/iac-check-final2.txt` |
| 비용 | AWS 서울 환산 월 약 414달러, 회원 1인당 월 약 10원 | 리포트 10장, `docs/COST.md` |

## 처음부터 만들기

필요한 것

- 학교 VPN 연결 (VM SSH 접속)
- `terraform/infra/terraform.tfvars` (Solid Cloud API 키, 관리자 대역). 저장소에 없다
- 프로젝트 루트 `.env.local` (`MOIM_SEED_PASSWORD`, `MOIM_BANK_INITIAL_KEY`). 저장소에 없다
- `config/ansible/make-secrets.sh`를 한 번 실행해 나머지 비밀 값 생성 (`group_vars/all/secrets.yml`, git 제외)
- `~/.ssh/moim_ed25519` 키, Python 가상환경(`.venv`, ansible-core)

한 번에

```bash
bash tests/rebuild.sh run1
```

destroy → apply(VM 동시 3대) → 인벤토리 생성 → SSH 대기 → Ansible → 앱 구역 외부 통신 닫기 → 점검 순서로 진행하고, 시간과 결과를 `evidence/rebuild/<이름>/`에 남긴다. 이미 만들어져 있으면 `--keep`으로 destroy를 건너뛴다. 약 20~25분. S1 개선 전 구성은 `ANSIBLE_EXTRA='{"patroni_enabled": false}'`를 붙인다.

나눠서

```bash
cd terraform/infra && terraform apply -parallelism=3 -var app_egress_open=true
terraform output -raw ansible_inventory > ../../config/ansible/inventory.ini
cd ../../config/ansible && ansible-playbook site.yml
cd ../../terraform/infra && terraform apply   # 앱 구역 외부 통신 닫기
```

## 점검

```bash
bash tests/check-iac.sh                       # fmt, validate, tflint, trivy, checkov, 정책, gitleaks
bash tests/infra_check.sh                     # 만들어진 인프라 (VM 수, 구역, MTU, 배스천 경유 접근)
cd config/ansible && ansible-playbook reset.yml   # 시연 데이터 초기화
```

## 시나리오와 측정 다시 하기

| 무엇 | 스크립트 | 결과 |
|---|---|---|
| S1 DB 주 서버 장애 | `tests/s1_measure.sh <이름> auto` (manual, partition도 있음) | `scenarios/s1/` |
| S4 은행 키 유출 | `tests/s4_measure.sh <이름>` | `scenarios/s4/` |
| 백업 복구 | `tests/backup_restore.sh <이름>` | `evidence/backup/` |
| 용량 시험 | `tests/capacity_run.sh <이름> "20 50 100"` | `evidence/load/` |
| Redis 주 서버 장애 | `tests/redis_measure.sh <이름>` | `evidence/redis/` |
| 앱 서버 1대 장애 | `tests/app_measure.sh <이름>` | `evidence/app/` |
| Nginx 1대 장애 | `tests/nginx_measure.sh <이름>` | `evidence/nginx/` |
| 은행 지연·중단 | `tests/bank_measure.sh <이름>` | `evidence/bank/` |

## 알려진 문제

- LB(가상 라우터)를 지나는 요청이 시간대에 따라 20~40% 끊긴 적이 있다(11/21 낮). 11/22 저녁 최종 측정에서는 0건. 원인은 확인하지 못했다 (`evidence/load/summary.md`)
- 새 VM 일부가 첫 부팅 때 cloud-init 실패로 sshd가 안 뜸. 재부팅하면 풀린다. 재생성 스크립트가 자동 처리 (`evidence/infra-findings.md` 32번)
- 13대를 기본값(동시 10대)으로 만들면 가끔 한 대가 Starting에서 멈춤. 동시 3대로 바꾼 뒤 117대 동안 없었음
- 앱 구역은 은행 외 외부 통신이 막혀 있어, 구축이 끝난 앱 서버에 `site.yml`을 다시 돌리면 apt 갱신에서 실패한다. 설정만 바꿀 때는 `--start-at-task 'app : 서비스 계정'`, 패키지가 필요하면 `-var app_egress_open=true`로 잠깐 연다
- 앱은 uvicorn 작업자 1개로 돈다(`app_workers`). 2로 올리면 처리량이 늘지만 앱 지표가 작업자마다 따로 세진다

## 폴더

```
app/         앱(backend), 화면(frontend), 가짜 은행(bank)
terraform/   infra(본 구성), policy(OPA 정책과 단위 시험), 00~02(초기 시험: 플랫폼 조회, VPC 구역 수 확인)
config/      ansible 역할과 플레이북
tests/       점검·측정·재생성 스크립트, load(k6)
scenarios/   S1, S4 측정 기록
evidence/    캡처, 시연 영상, 측정 결과와 기록
docs/        리포트(PDF·Markdown·Word), 계획, 변경 기록, 비용, 그림
ai-log.md    AI 활용 기록
```

사용한 오픈소스와 라이선스는 `THIRD_PARTY.md`.
