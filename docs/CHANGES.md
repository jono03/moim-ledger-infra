# 설계 변경 기록

서비스 구성(무엇이 어떻게 동작하는가)을 바꾼 것만 적는다. 구축 중 버그 수정은 `evidence/infra-findings.md`, 측정 도구는 `tests/`에 있다.

| 날짜 | 무엇을 | 왜 | 근거 | 되돌리는 법 |
|---|---|---|---|---|
| 11/21 | DB 자동 전환: Patroni 3.2 + etcd 3대(db1, db2, mon) | S1. 수동 승격은 알림 80초대 + 런북, 쓰기 공백 약 100초, 새벽이면 사람이 일어나는 시간이 더해짐. 수업 3주차 Keepalived(VRRP+VIP)도 검토했으나 두 대가 서로만 보고 판단해 신호가 끊기면 둘 다 주 서버가 될 수 있음(split-brain). 장부가 갈라지는 것이 가장 큰 위험이라 과반 투표가 있는 방식을 고름 | `scenarios/s1/summary.md` (쓰기 공백: 개선 전 99.0초·101.5초 → Patroni 28.9초) | `group_vars/all/main.yml`의 `patroni_enabled: false` 후 db·app 역할 재적용 |
| 11/21 | 동기 복제를 Patroni `synchronous_mode: true`, `strict: false`로 관리 | 장애 시 동기 대기 서버만 승격 후보라 확정된 쓰기를 잃지 않음. 대기 서버가 죽었을 때는 주 서버 혼자 쓰기를 받음(관측 시험 2에서 본 "대기 DB가 죽으면 쓰기도 멈춤"을 풂). 그동안은 유실 위험이 있어 `DB동기대기없음` 알림으로 알림 | `evidence/observability-check.md` 시험 2 | `strict: true`로 바꾸면 이전처럼 쓰기를 멈추고 유실 위험을 없앰 |
| 11/21 | 앱 DB 접속 주소에 db1, db2를 모두 적고 `target_session_attrs=read-write` | 주 서버가 바뀌어도 앱 설정·재시작이 필요 없음 | | `patroni_enabled: false` |
| 11/21 | ACL: mon → 데이터 구역 2379, 2380(etcd) 허용 | etcd 3번째 구성원이 mon(공개 구역)에 있음 | `terraform/infra/acl.tf` | 규칙 삭제 후 apply |
| 11/21 | 알림 추가: `DB자동전환발생`, `DB동기대기없음` | 자동 전환은 사람 없이 끝나지만 원인 확인과 예전 주 서버 점검은 사람이 해야 함 | `roles/monitoring/templates/rules.yml.j2` | |
| 11/21 | 앱 구역 외부 통신 기본 차단 (`app_egress_open` 기본값 false, 은행 주소만 허용) | S4. 침해된 앱 서버가 인터넷으로 데이터를 내보낼 경로를 없앰 | `scenarios/s4/summary.md` (example.com 200 → 000, 은행 호출 200 유지) | `-var app_egress_open=true` apply. 새로 구축할 때는 패키지 설치 동안만 연다 |
| 11/21 | 가짜 은행에 등록 호출 주소와 지표, 알림 `은행키외부사용`·`은행키대입시도` | S4 탐지. 유출된 키가 서비스 VPC 밖에서 쓰이면 19초에 알림 | `scenarios/s4/summary.md` | |
| 11/21 | `.gitleaks.toml`에 은행 키 형식 규칙 | 기본 규칙은 변수 이름에 key가 없으면 놓침 | `scenarios/s4/summary.md` | |
| 11/21 | DB 백업: 15분마다 주 서버에서만 암호화해 보관 VPC로 밀어 넣기. 보관 쪽은 새 파일 쓰기만 | S3 요건(백업 복구 실측), 잘못된 삭제·랜섬웨어 대비. 복제는 삭제도 같이 복제함 | `evidence/backup/summary.md` (복구 6초, 일치) | `site.yml`에서 dbbackup 플레이 제거, 타이머 중지 |
| 11/21 | Terraform 변수 `lb_protocol`(기본 tcp-proxy) | LB 방식 비교 시험용. 기본값은 그대로라 동작 변화 없음. tcp로 바꾸면 Nginx `nginx_proxy_protocol`도 false로 맞춰야 함 | `evidence/load/summary.md` | |
| 11/22 | postgres 슈퍼유저에 비밀번호, 데이터 구역(db1↔db2)에서만 비밀번호 접속 허용 | 네트워크 분리 뒤 예전 주 서버가 다시 붙으려면 새 주 서버에 슈퍼유저로 붙어 타임라인을 비교해야 함. 앱 구역·공개 구역에서는 여전히 불가 | `scenarios/s1/summary.md` 네트워크 분리 | pg_hba 줄 삭제(분리 뒤 수동 재구성 필요해짐) |
| 11/22 | 앱 구역 ACL 맨 끝에 "나가는 통신 전부 거부" 규칙(닫힌 상태에서만), 은행 허용 규칙은 은행 /32로 고정 | CloudStack 사용자 정의 ACL은 나가는 통신을 기본 허용해 허용 규칙만으로는 외부 통신이 막히지 않았음. S4 최종 측정에서 발견 | `evidence/infra-findings.md` 37, `scenarios/s4/summary.md` | 규칙 삭제 후 apply(외부 통신 다시 열림) |
| 11/22 | 모든 VM MTU 1450을 netplan으로 영구 설정 | 재부팅하면 1500으로 돌아가 구역 사이 큰 패킷이 버려짐(ICMP가 막혀 있어 경로 MTU 탐색 실패) | `evidence/infra-findings.md` 36 | `/etc/netplan/60-mtu.yaml` 삭제 |
| 11/22 | Redis 자동 전환: Sentinel 3개(redis1, redis2, mon), 앱은 Sentinel에게 주 서버를 물어 접속 | 세션·로그인 제한·은행 조회 잠금이 Redis에 있는데 자동 전환이 없어 단일 장애점이었음. DB와 같은 과반 방식 | `evidence/redis/summary.md` (전환 5.9초, 요청 공백 6초, 세션 유지) | `redis_sentinel_enabled: false` 후 redis·app 역할 재적용(redis2에 replicaof 고정) |
| 11/22 | uvicorn 작업자 수 변수 `app_workers`(기본 1) | 확장 시험에서 작업자 1개가 병목임을 확인. 2로 올리면 200건/초 p95 3.2초 → 135ms. 앱 지표가 작업자별로 따로 세져 기본은 1 | `evidence/load/summary.md` | 값만 바꿔 앱 역할 재적용 |
| 11/23 | redis 역할: 비밀번호 설정을 먼저 반영(`flush_handlers`)한 뒤 복제를 걸고, 비밀번호 없이 접속되면 구축 실패 | 처음부터 구축하면 redis2가 비밀번호 없이 열려 Sentinel이 붙지 못하고 전환이 안 됨 | `evidence/infra-findings.md` 39, `evidence/redis/redis-1123-nofailover`, `redis-1123d` | 두 작업 삭제 |
| 11/24 | mon 고정 IP 10.10.1.20 → 10.10.1.21 | 재생성(final5)에서 mon만 CloudStack 530으로 계속 생성 실패. 예전 IP가 풀리지 않은 것으로 추정 | `evidence/infra-findings.md` 40, `evidence/rebuild/summary.md` | `terraform/infra/compute.tf`에서 IP를 되돌리고 apply(측정 스크립트 주소도 같이) |
| 11/24 | 알림 규칙 `Nginx중단`(`nginx_up == 0`, 1분 지속) 추가 | Nginx 프로세스만 죽으면 수집기는 살아 있어 `서버응답없음`(`up == 0`)이 울리지 않음 | `evidence/infra-findings.md` 42, `evidence/nginx/summary.md` | `roles/monitoring/templates/rules.yml.j2`에서 규칙을 지우고 monitoring 역할 다시 적용 |

## 남은 위험

- etcd는 평문 HTTP, 인증 없음. 데이터 구역은 ACL로 mon에서만 열었지만, mon이 있는 공개 구역은 서비스 VPC 안 다른 구역에서 들어올 수 있다. 서비스 VPC 안에서 etcd를 조작하면 주 서버 결정을 흔들 수 있다. TLS와 클라이언트 인증서가 다음 단계.
- Patroni REST API(8008)는 쓰기 요청에만 비밀번호가 있고, 상태 조회와 `/metrics`는 열려 있다(ACL로 mon과 db 구역만).
- 네트워크 분리는 11/22 시험함(`scenarios/s1/summary.md`). 예전 주 서버가 12초 만에 스스로 강등, 확정된 쓰기 유실 0, 장부 갈라짐 없음, 쓰기 공백 26.5초. 분리를 풀면 예전 주 서버가 동기 대기로 저절로 다시 붙음
- 앱 구역은 나가는 통신을 은행 주소만 허용하고 나머지를 거부하므로 시간 동기화(NTP)도 막힌다. 내부 NTP 허용이 다음 단계
- Redis는 비동기 복제라 전환 직전 몇 초의 세션은 잃을 수 있다(다시 로그인). 전환 중 5~6초는 요청이 실패한다
