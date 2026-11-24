# 사용한 오픈소스

버전은 마지막 재생성(final5, 11/24) 서버에 실제로 설치된 것을 확인한 값과 `requirements.txt` 기준. 모두 수정하지 않고 그대로 쓴다. 이 저장소에 다른 프로젝트의 소스 코드를 복사해 넣지 않았다.

## 서버에 설치되는 것 (Ubuntu 24.04 패키지, 그 외는 따로 표시)

| 이름 | 버전 | 라이선스 | 어디에 |
|---|---|---|---|
| PostgreSQL | 16.15 | PostgreSQL License | db1, db2 |
| Patroni | 3.2.2 | MIT | db1, db2 |
| etcd | 3.4.30 | Apache-2.0 | db1, db2, mon |
| Redis | 7.0.15 | BSD-3-Clause | redis1, redis2 |
| Nginx | 1.24.0 | BSD-2-Clause | nginx1, nginx2 |
| Prometheus | 2.45.3 | Apache-2.0 | mon |
| Alertmanager | 0.26.0 | Apache-2.0 | mon |
| Grafana | 13.3.1 (Grafana 저장소) | AGPL-3.0 | mon |
| node_exporter | 1.7.0 | Apache-2.0 | 전체 |
| postgres_exporter | 0.15.0 | Apache-2.0 | db1, db2 |
| redis_exporter | 1.54.0 | MIT | redis1, redis2 |
| k6 | 2.4.0 (Grafana k6 저장소) | AGPL-3.0 | loadgen |
| chrony | 4.5 | GPL-2.0 | 전체 |
| OpenSSL | 3.0.13 | Apache-2.0 | 전체 (백업 암호화) |

## 앱 (Python, `app/backend/requirements.txt`, `app/bank/requirements.txt`)

| 이름 | 버전 | 라이선스 |
|---|---|---|
| FastAPI | 0.115.6 | MIT |
| Uvicorn | 0.34.0 | BSD-3-Clause |
| psycopg | 3.2.13 | LGPL-3.0 |
| psycopg-pool | 3.2.6 | LGPL-3.0 |
| redis-py | 5.2.1 | MIT |
| bcrypt | 4.2.1 | Apache-2.0 |
| HTTPX | 0.28.1 | BSD-3-Clause |
| prometheus-client | 0.21.1 | Apache-2.0 |

화면(`app/frontend`)은 외부 라이브러리나 CDN 없이 직접 작성.

## 구축·점검 도구 (내 컴퓨터)

| 이름 | 버전 | 라이선스 |
|---|---|---|
| Terraform | 1.16.4 | BUSL-1.1 |
| CloudStack Terraform provider | 0.5.0 | Apache-2.0 |
| Ansible (ansible-core) | 2.18.20 | GPL-3.0 |
| TFLint | 0.66.0 | MPL-2.0 |
| Trivy | 0.76.2 | Apache-2.0 |
| Checkov | 3.4.6 | Apache-2.0 |
| Conftest | 0.71.1 | Apache-2.0 |
| Gitleaks | 8.30.1 | MIT |

## 리포트·영상 작성 도구 (내 컴퓨터, 결과물에 코드가 들어가지 않음)

| 이름 | 버전 | 라이선스 |
|---|---|---|
| Python-Markdown | 3.11.3 | BSD-3-Clause |
| docx (npm) | 9.16.0 | MIT |
| pypdf | 7.1.1 | BSD-3-Clause |
| FFmpeg | 6.0 | LGPL-2.1+ (GPL 구성 요소 포함 빌드) |
| Google Chrome (PDF·그림 변환) | | 무료 배포 소프트웨어 |

시연 영상 자막은 macOS 기본 글꼴(Apple SD Gothic Neo)로 넣었다. 글꼴 파일은 결과물에 포함하지 않는다.

리포트 표지의 단국대학교 로고(`docs/report/img/dku_logo.png`)는 학교 레포트 양식(A양식) 파일에 들어 있는 것을 그대로 썼다.

## 라이선스 메모

- AGPL-3.0(Grafana, k6): 수정해서 남에게 서비스로 제공하면 수정한 소스를 공개해야 한다. 여기서는 수정 없이 내부 관측·시험에만 쓴다.
- LGPL-3.0(psycopg): 라이브러리를 수정하지 않고 가져다 쓰기만 하므로 앱 코드 공개 의무는 없다.
- BUSL-1.1(Terraform): 쓰는 것은 자유. Terraform과 경쟁하는 상용 제품을 만드는 것만 제한된다. 상용화 때 OpenTofu(MPL-2.0)로 바꿀 수 있다.
- GPL(Ansible, chrony): 실행만 하고 배포하지 않는다.

라이선스는 각 프로젝트 저장소의 LICENSE 기준으로 적었다.
