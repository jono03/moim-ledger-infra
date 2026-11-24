# 인프라 구축 중 발견한 문제 (11/21)

| # | 상황 | 원인 | 조치 | 결과 |
|---|---|---|---|---|
| 1 | 첫 apply 16분 32초, `moim-db2`만 실패 ("async job 대기 시간 초과") | Solid Cloud에서 생성 작업(DeployVM)이 10:27부터 끝나지 않음. VM은 계속 Starting | 사용자 쪽 중지·삭제 요청은 앞 작업 뒤에 줄만 섬. 관리자 정리 요청. 그동안 `skip_vms = ["db2"]`로 빼고 진행 | 나머지 12대 정상 |
| 2 | 나머지만 골라 만들려 해도 db2를 다시 만들려 함 | `for_each` 모듈을 Terraform이 하나로 묶어 의존성을 잡음 | `skip_vms` 변수로 구성에서 제외 | LB 규칙·포트포워딩·디스크 8개 16초에 생성 |
| 3 | 배스천에는 접속되는데 배스천을 거친 안쪽 VM 접속이 키 교환에서 멈춤 | 네트워크 실제 MTU 1450, VM은 1500. 1,450바이트 넘는 패킷이 버려짐 (같은 구역에서 1,422바이트 ping 통과, 1,432바이트 실패) | cloud-init에서 부팅마다 MTU 1450, Ansible 공통 역할에서도 확인 | MTU를 낮추자 바로 접속됨 |
| 4 | destroy 중 디스크 삭제 API가 응답 없음 | Solid Cloud API 응답 지연 | destroy 재실행 | 2번째에 진행 |
| 5 | destroy 오류 메시지에 CloudStack API 키가 평문으로 찍힘 | provider가 실패한 요청 주소를 통째로 출력 | `terraform/**/*.log` git 제외. 키 재발급 필요 | 로그는 제외됨. 재발급은 사용자가 할 일 |
| 6 | 서비스 VPC의 데이터 구역이 삭제되지 않음 | 멈춘 db2가 그 안에 남아 있음 | db2 정리 뒤 다시 destroy | 관리자가 db2 삭제 후 전체 destroy 성공(1분 40초) |
| 7 | Ansible이 db1의 "사용자와 DB 만들기"에서 16분 넘게 멈춤 | 동기 복제(`ANY 1 (*)`)를 켠 뒤라 대기 서버가 없으면 쓰기 커밋이 끝나지 않음 | 설정 명령만 `synchronous_commit=local`로 실행. 멈춘 세션 종료 | 설계상 대기 서버가 죽으면 쓰기도 멈춘다는 뜻. S1에서 Patroni로 다룰 부분 |
| 8 | Nginx 설정 검사 실패 `unknown directive "http2"` | Ubuntu 24.04 기본 Nginx 1.24는 `http2 on;`을 모름(1.25.1부터) | `listen 443 ssl http2`로 변경 | 통과 |
| 9 | Grafana 대시보드 복사 실패 | `/var/lib/grafana/dashboards` 폴더가 패키지에 없음 | 폴더 만드는 작업 추가 | 통과 |
| 10 | LB 경유 API 점검 1건 실패 (처음 조회 9건 기대, 0건) | 앱이 켜질 때 한 번 조회해 시드 입금이 이미 들어와 있음. 시험 쪽 가정 문제 | 0건이면 8/12 납부 반영을 따로 확인. 초기화용 `reset.yml` 추가 | 36개 통과 |
| 11 | Prometheus 대상 중 배스천만 down | 인벤토리의 배스천 주소가 공인 주소(접속용) | 인벤토리에 `private_ip` 추가, Prometheus는 내부 주소 사용 | 18개 전부 up |
| 12 | 응답 헤더에 Nginx 버전 노출 | 기본값 | `server_tokens off` | `server: nginx`만 나옴 |
| 13 | 전체 재생성 apply에서 `moim-redis1`이 Starting에서 멈춤 (1번과 같은 증상, 이번엔 다른 VM) | Solid Cloud 쪽 VM 시작 단계. 이벤트는 전부 INFO라 사용자 권한으로 원인 확인 불가. 두 번 다 13대 생성 요청이 25초 안에 몰렸을 때 남 | `skip_vms`로 빼고 진행. 관리자 정리 뒤 `-parallelism=3`으로 redis1만 다시 생성 | redis1 21초에 생성. 동시 생성 수와 관계 있는지는 다음 전체 재생성에서 `-parallelism=3`으로 확인 |
| 14 | 재생성 뒤 배스천 SSH가 열리지 않음 | `inventory.ini`가 11:58에 뽑은 그대로라 예전 공인 IP를 가리킴. 재생성으로 공인 IP가 새로 할당됨 | `terraform output -raw ansible_inventory`로 다시 생성 | 접속됨. apply 뒤 인벤토리 재생성을 재현 절차에 넣어야 함 |
| 15 | 인벤토리를 고쳐도 안쪽 VM이 "호스트 키가 바뀜"으로 거부 | 새 배스천이 예전과 같은 공인 IP를 받았는데 `~/.ssh/known_hosts`에 지운 VM 키가 남음 | 새 키 지문이 새 배스천 키와 같은지 확인한 뒤 프로젝트 IP만 `ssh-keygen -R` | 접속됨 |
| 16 | `moim-nginx1`만 Running이고 ping은 되는데 22번 포트가 닫힘 | VM 안을 볼 수 없어 확인 못 함. 같은 구성의 nginx2는 정상이라 부팅 중 sshd가 안 뜬 것으로 추정 | API로 재부팅 (Terraform 밖 조작) | 20초 뒤 SSH 열림 |
| 17 | Ansible 실행 중 여러 대가 한꺼번에 UNREACHABLE (1회차 3대, 2회차 8대) | 배스천 로그에 정상 종료 메시지 없이 세션이 같은 시각에 닫힘. CloudStack 이벤트·VPN 로그에는 그 시각 기록 없음. VPN에서 Solid Cloud까지 경로가 잠깐 끊긴 것으로 추정 | 연결 재사용 시간 120초 → 30분, 연결 실패 재시도 `retries = 3` | 3회차 전부 성공. 그동안 배스천 ping 314회 중 3회 손실 |
| 18 | LB 경유 API 점검 첫 실행이 4번째 요청 뒤 "응답 없이 연결 끊김" | 17과 같은 경로 끊김으로 추정 | 다시 실행 | 36개 통과 (`api-check-rebuild.txt`) |
| 19 | `terraform/infra/plan.json`에 API 키와 시크릿이 평문 | `terraform show -json` 결과에 민감 변수가 그대로 들어감 | git 제외는 되어 있음. 키 재발급(사용자). 제출 zip은 커밋된 파일로만 만듦 | 새 키로 plan "No changes" 확인 |
| 20 | LB 경유 요청의 일부가 3~4ms 만에 `connection reset by peer`. 처음엔 S1 승격 뒤에만 나는 줄 알았으나(before1, before2), 장애 없는 원래 구성에서도 시간대에 따라 0~36% | 미확정. 패킷을 잡아 보니 RST가 LB(가상 라우터) 쪽에서 Nginx로 옴. Nginx 재시작, 경로 MTU 1300, 새 연결 40개 동시는 무관. 연결 재사용(HTTP/2 keep-alive) 때 주로 남(재사용 끄면 242건 중 4건). 승격·앱 재시작과는 무관(19:31 원래 구성 32%, 앱 재시작 후 24%). LB 방식이 `tcp-proxy`(PROXY 프로토콜) | k6 결과를 LB 끊김·시간 초과·앱 오류로 나눠 집계. 장애 구간 수치만 비교에 씀 | 원인 미확정. 가상 라우터 내부는 사용자 권한으로 볼 수 없어 관리자 문의 필요. 부하 시험 단계에서 `tcp` 방식과 비교 예정 |
| 21 | Patroni 적용 뒤 앱 시드 작업 실패 | 새 DB 주소에 `&`(`...read-write&connect_timeout=3`). 셸로 env 파일을 읽으면 `&`를 백그라운드 실행으로 해석해 값이 잘림 | 값을 따옴표로 감쌈(셸과 systemd 모두 이해) | 통과 |
| 22 | 수동 승격 복구 플레이북이 DB를 안 켬 | 상위 `postgresql` 서비스만 켜고 실제 인스턴스 `postgresql@16-main`은 꺼진 채 | 인스턴스 유닛을 직접 지정 | 통과 |
| 23 | Patroni 측정 중 측정 스크립트가 부하가 끝났다고 잘못 판단 | 같은 시간에 group_vars를 고치다 YAML을 잠깐 깨뜨림 → "k6 있나" 확인이 실패 → 끝으로 착각 | "k6 없음"이 확실할 때만 끝으로 보게 고침. k6 로그는 남아 있어 다시 집계 | `scenarios/s1/summary.md` |
| 24 | 첫 switchover가 "성공"이라 했는데 안 넘어감 | 예전 주 서버가 막 대기로 붙은 직후 | 실제 바뀔 때까지 재시도·확인 | 통과 |
| 25 | S4 탐지 알림이 안 뜸 | `increase()`가 새로 생긴 시계열의 첫 값을 증가로 안 침(없음→1) | 2분 전 값(없으면 0)과 직접 비교 | 20초에 탐지 |
| 26 | gitleaks 기본 규칙이 은행 키를 놓침 | 변수 이름에 key가 없으면 기본 규칙이 안 걸림 | 은행 키 형식 규칙 추가 | 잡음 |
| 27 | 백업은 도착했는데 서비스가 실패 | 지표 파일을 `mv`로 바꿔치기하려 했으나 폴더가 root 소유 | 내용을 직접 덮어씀 | 통과 |
| 28 | 부하 결과 파일 가져오기 실패 | Ansible `fetch`의 `dest`에 공백 있는 경로 | 따옴표 | 통과 |
| 29 | LB tcp 방식 시험 때 서비스 응답 없음 | `-e nginx_proxy_protocol=false`가 문자열 "false"로 들어가 참으로 처리됨 | JSON으로 넘김(`-e '{"nginx_proxy_protocol": false}'`) | 통과 |
| 30 | LB 원복이 멈춰 약 3분 서비스 응답 없음(20:55~20:57) | plan 확인 조건이 "(6 unchanged attributes hidden)" 줄을 예상 밖 변경으로 셈. 그사이 Nginx만 원복됨 | 자원 줄(`^  # `)만 보게 고침. 재생성 스크립트도 같은 방식 | 원복 |
| 31 | 부하 시험: LB를 지나면 20건/초에서도 연결 20~40% 끊김, p95 1.6~1.8초 | LB 방식(tcp-proxy/tcp)과 무관. Nginx 직접이면 50건/초 p95 203ms, 끊김 0 | 우리 쪽에서 못 고침. 관리자 문의 필요 | `evidence/load/summary.md` |
| 32 | 새로 만든 VM 일부(오후 nginx1, 재생성 때 nginx1·redis2)가 Running·ping은 되는데 22번 닫힘 | 첫 부팅 때 cloud-init 25.1의 CloudStack 데이터 소스가 DHCP 임대에서 FQDN을 읽으려고 `dhcpcd --dumplease` 실행 → Ubuntu 24.04는 systemd-networkd가 DHCP를 맡아 "dhcpcd is not running" → init 단계 전체 실패 → SSH 서버 키가 안 만들어져 sshd가 "no hostkeys available"로 계속 종료. 일부 VM에서만 남(타이밍으로 추정) | 재부팅하면 cloud-init이 정상으로 돎. 재생성 스크립트가 3분 넘게 안 열리는 VM을 API로 한 번 재부팅(`tests/cs_reboot.py`) | 이전 부팅 저널과 `/var/log/cloud-init.log`로 확인. 이미지·cloud-init은 우리가 못 바꿈 |
| 33 | 재생성 스크립트의 SSH 대기가 run1에선 0초 만에 "13대 접속", run2에선 10분간 "0대" | ansible 경로 변수를 따옴표 없이 써서 경로의 공백("인프라 구조 및 설계")에서 명령이 쪼개져 실행조차 안 됨. 오류 출력을 버려 빈 결과를 각각 "다 됨"/"0대"로 읽음 | 변수에 따옴표, 응답 수를 셈, 확인 한 번당 2분 제한 | run2 이어서 5초에 13/13 |
| 34 | 재생성 Ansible에서 nginx1이 "cloud-init 끝날 때까지 기다림"에서 실패 | `cloud-init status`가 2(degraded done): 메타데이터 첫 요청이 실패했다가 재시도로 성공. 사용자 데이터는 다 적용됨(역할 파일, MTU 1450) | 0과 2를 성공으로 봄(1만 실패) | |
| 35 | 네트워크 분리 시험 뒤 예전 주 서버(db1)가 다시 붙지 못하고 예전 타임라인에 멈춤 | Patroni가 새 주 서버에 슈퍼유저로 붙어 타임라인을 비교해야 하는데 pg_hba에 데이터 구역 postgres 허용이 없음. kill 시험에선 이 경로를 안 타서 몰랐음 | 슈퍼유저 비밀번호 + 데이터 구역만 허용 + Patroni 설정 | 적용 직후 자동으로 붙음. `scenarios/s1/summary.md` |
| 36 | run4가 VPN 끊김으로 멈춘 뒤 이어서 하려니 배스천 너머 VM에 SSH가 키 교환 단계에서 멈춤(배스천 직접 접속은 됨) | 배스천 MTU가 1450이 아니라 1500(cloud-init 상태는 done인데 맞춰지지 않음). 구역 사이는 ICMP가 막혀 있어 큰 패킷이 소리 없이 버려짐. 처음엔 VPN 재연결로 MTU가 1280이 된 탓으로 잘못 봄 | 배스천 MTU를 손으로 1450으로 맞추고 run5에서 common 역할이 전체 확인. 이어서 common 역할에 netplan 영구 설정(`/etc/netplan/60-mtu.yaml`, cloud-init 파일과 인터페이스 이름으로 합쳐짐) 추가, 13대 적용 | nginx2 재부팅 뒤 1450 유지, nginx 정상. 기반 점검 통과, API 36/36(초기화 후). 파일 없이 재부팅하면 1500으로 돌아가는지는 직접 보지 않음 |
| 37 | 재생성 뒤 앱 구역 외부 통신을 "닫았는데"(plan 변경 없음, CloudStack 규칙 목록에도 허용 규칙만 남음) 앱 서버에서 example.com·1.1.1.1이 열려 있음. S4 첫 시도(final-s4-try1)에서 발견 | CloudStack 사용자 정의 ACL은 나가는 통신을 기본 허용하는 것으로 보임. 허용 규칙만 두면 나머지가 막히지 않음. 11/21 s4run2에서 000(막힘)이 나온 이유는 설명하지 못함 | 닫힌 상태에서만 맨 끝에 "나가는 통신 전부 거부" 규칙 추가. 처음 넣었을 때 은행 허용 규칙(열고 닫을 때 주소 범위가 바뀜)이 다시 만들어지며 번호가 거부 규칙 뒤로 밀려 은행까지 막힘(final-s4-try2의 502) → 은행 규칙을 항상 은행 /32로 고정 | 열기: 인터넷 200·은행 200, 닫기: 인터넷 000·은행 200 확인. final-s4 통과. 앱 구역 시간 동기화(chrony)도 막힘 |
| 38 | 작업자 시험 때 앱 서버에 site.yml을 다시 돌리자 common 역할 `apt update`가 5번 재시도 뒤 실패 | 37번에서 앱 구역 외부 통신을 실제로 막은 결과. 전에는 막혀 있지 않아 드러나지 않음 | 설정만 바꿀 때는 `--start-at-task`로 앱 역할부터. 패키지가 필요하면 외부 통신을 잠깐 연다 | common 역할에서 이미 설치된 경우 apt 갱신을 건너뛰게 하는 것은 하지 않음 |
| 39 | 11/23 Redis 장애 재측정(redis-1123)에서 Sentinel이 장애는 감지(+odown 3/2)했지만 매번 `-failover-abort-no-good-slave`로 전환하지 않음. redis1이 죽어 있던 5분 동안 요청 500(읽기 3,065, 쓰기 614) | 처음부터 구축할 때 redis 역할이 moim.conf(비밀번호)를 재시작 핸들러로 맨 끝에 반영하는데, 그 전에 redis2에서 REPLICAOF와 CONFIG REWRITE를 실행. 비밀번호 없는 실행 상태가 기본 설정 파일에 `user default on nopass`로 기록되어 requirepass를 덮어씀. redis2는 비밀번호 없이 열렸고, 비밀번호로 접속하는 Sentinel은 redis2에 붙지 못해 승격 후보에서 뺌. 11/22에는 이미 비밀번호가 걸린 Redis에 Sentinel을 얹어 드러나지 않음. final4 재생성 점검은 주 서버 쪽 정보(대기 1대)만 봐서 놓침 | 역할에 `flush_handlers`를 넣어 비밀번호 설정을 먼저 반영한 뒤 복제를 걸고, 비밀번호 없이 PING이 되면 실패하게 함. 운영 중인 redis2는 nopass 줄을 지우고 비밀번호를 다시 걸어 CONFIG REWRITE | Sentinel 3곳 모두 redis2를 정상 대기(flags=slave, 연결 ok)로 봄. 재측정은 아래. 11/24 destroy부터 다시 만든 final5에서 점검 단계가 flags=slave와 두 Redis NOAUTH를 확인했고, 손대지 않은 상태로 장애 시험(redis-final5)에서 6.6초 만에 전환 |
| 40 | 11/23~24 final5 재생성에서 mon만 매번 "Internal error executing command"(530)로 생성 실패. 요청 1초 만에 거절. 같은 Medium, 같은 공개 구역의 다른 VM은 정상. 다음 날 재시도, 실패해 남은 Error VM 삭제(API, 콘솔) 뒤에도 같음. 8회 실패 | 확인 못 함. 직전 destroy로 지운 예전 mon의 고정 IP 10.10.1.20이 플랫폼 안에서 풀리지 않은 것으로 추정 | mon 고정 IP만 10.10.1.21로 바꿈(앱·데이터 구역 ACL은 mon 주소를 따라 자동으로 바뀜). 측정 스크립트의 하드코딩 주소도 바꾸고 mask_ip.sh는 두 주소 모두 mon으로 가림 | 22초 만에 생성(final5-keep8). 이어서 SSH 대기에서 13대 모두 3분 안에 안 열려 한 번씩 재부팅, 그 뒤 전부 접속. 이 원인도 확인 못 함 |
| 41 | 저장소에 처음 올린 뒤 GitHub Actions가 두 번 실패. 1회차는 준비 단계에서 `aquasecurity/trivy-action@0.28.0`을 찾지 못함, 2회차는 tflint가 `~/.ssh/moim_ed25519.pub` 파일 없음으로 실패 | 1회차: trivy-action 태그 이름이 `v0.28.0`처럼 v를 붙이는 방식으로 바뀜. 2회차: 코드가 VM에 넣을 공개키를 파일에서 읽는데, 로컬에는 파일이 있어 통과했고 빈 실행 환경에는 없음 | trivy-action `v0.36.0`, setup-opa `v2.4.0`으로 버전 고정. CI에서만 버리는 임시 키를 만드는 단계 추가 | 3회차 통과, 25초(캡처 048) |
| 42 | Nginx 1대 장애 시험(nginx-1124)에서 사용자 영향은 작았지만(실패 7/3,601) 알림이 하나도 나지 않음 | 수집기(nginx-prometheus-exporter)는 살아 있어 `up`은 1, Nginx 상태 `nginx_up`만 0. 알림 규칙은 `up == 0`뿐 | `Nginx중단: nginx_up == 0`(1분 지속) 규칙 추가, mon에만 반영 | 재시험(nginx-1124b)에서 장애 90초 뒤 알림(캡처 050, 051, `evidence/nginx/summary.md`) |

## 시간 기록

| 작업 | 시간 | 비고 |
|---|---|---|
| 첫 apply | 16분 32초 | db2가 시간 초과로 끝날 때까지 기다린 시간 포함 |
| 나머지 8개 apply | 16초 | |
| destroy 1차 | 1분 4초 | API 시간 초과로 중단 |
| destroy 2차 | 31초 | 데이터 구역에서 중단 |


## 전체 재생성 (11/21 12:59~15:47)

| 단계 | 시각 | 걸린 시간 | 비고 |
|---|---|---|---|
| destroy | 12:59:06 | 1분 40초 | 49개 삭제, 실패 없음 |
| apply 1차 (기본 동시 10개) | 13:01 | 16분 40초 | 12대 생성 후 redis1 시간 초과로 실패 |
| (관리자 redis1 정리 대기) | | | 플랫폼 문제로 기다린 시간 |
| apply 2차 (`-parallelism=3`) | 15:13:09 | 49초 | redis1, 디스크 4개, LB·포트포워딩 5개 |
| SSH 준비 (손으로) | 15:15~15:25 | 약 10분 | 14·15·16번 |
| Ansible 1회차 | 15:25:39 | 9분 7초 | 3대 끊김, 뒤 단계 중단 |
| Ansible 2회차 | 15:38:57 | 1분 28초 | 8대 끊김 |
| Ansible 3회차 | 15:41:35 | 5분 14초 | 전부 성공 |
| 점검 | 15:47~ | | 기반 점검 전부 통과, API 36개 통과, Prometheus 대상 18개 up, 규칙 9개 |

1차 apply에서 정상 생성된 VM 12대는 11초~2분 16초 걸렸다 (loadgen 11초, backup 15초, bank 21초, nginx1 56초, db1·db2 1분 6초, nginx2 1분 18초, mon·bastion 1분 19초, app1·app2 2분 1초, redis2 2분 16초).

플랫폼이 멈추거나 경로가 끊기지 않았다면 걸렸을 시간은 아직 재지 못했다. 위 표에서 정상 부분만 더하면 destroy 1분 40초 + VM 생성 약 2분 20초 + 규칙·디스크 49초 + Ansible 한 번(빈 VM 기준, 아직 끊김 없이 끝까지 돈 적 없음)이다. 다음 재생성에서 14·17번 조치를 넣은 상태로 처음부터 다시 잰다.
