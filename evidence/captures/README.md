# 캡처 목록

보고서 본문의 "캡처 NNN"은 이 폴더의 `NNN_*.png`를 가리킨다.
- 실행: 11/23(046 이후는 11/24)에 macOS 터미널에서 명령을 실행하고 창을 찍음 (`docs/report/term_capture.py`)
- 기록: 측정 때 남은 기록 파일을 터미널에 띄워 찍음
- 화면: 브라우저 화면(서비스는 시연 영상 `evidence/video/demo.mp4`에서 뽑음)
IP는 `tests/mask_ip.sh`로 서버 이름이나 x.x.x.x로, 은행 키는 앞부분만 남기고 가렸다.

| 번호 | 내용 | 종류 | 파일 |
|---|---|---|---|
| 001 | 총무 현황: 납부 8/12명, 미납 4명 | 화면(시연 영상) | `001_service_dashboard.png` |
| 002 | 가짜 은행 입금 화면 | 화면(시연 영상) | `002_service_bank_deposit.png` |
| 003 | 입금 대조: 자동 1, 확인 필요 2 | 화면(시연 영상) | `003_service_reconcile.png` |
| 004 | 은행 중단 중 입금 조회: 마지막 내역 표시 | 화면(시연 영상) | `004_service_bank_down.png` |
| 005 | 회원이 보는 장부와 변경 기록 | 화면(시연 영상) | `005_service_member_ledger.png` |
| 006 | LB를 거친 API 점검 36개 | 실행 | `006_api_check_36.png` |
| 007 | terraform fmt -check, validate | 실행 | `007_terraform_fmt_validate.png` |
| 008 | terraform plan: 코드와 실제 인프라가 같음 | 실행 | `008_terraform_plan_nochange.png` |
| 009 | 전체 재생성 final2 타임라인(11/22) | 기록 | `009_rebuild_final2.png` |
| 010 | 재생성 final2의 Terraform destroy·apply 결과 | 기록 | `010_rebuild_terraform_result.png` |
| 011 | Sentinel 추가 뒤 재생성 final4 → final4-keep(11/23) | 기록 | `011_rebuild_final4.png` |
| 012 | 만들어진 인프라 점검 | 실행 | `012_infra_check.png` |
| 013 | 코드 점검: fmt, validate, tflint, trivy, checkov, 정책, gitleaks | 실행 | `013_iac_checks.png` |
| 014 | 직접 쓴 정책(OPA) 단위 시험 5/5 | 실행 | `014_policy_unit_tests.png` |
| 015 | 접근 경로 시험: 열린 길과 막힌 길 | 실행 | `015_network_paths.png` |
| 016 | LB 443 응답 헤더와 TLS 버전 | 실행 | `016_tls_headers.png` |
| 017 | 보관 VPC: 백업 계정은 새 파일 쓰기만 | 실행 | `017_backup_vault_permissions.png` |
| 018 | Patroni, Sentinel 상태 | 실행 | `018_ha_status.png` |
| 019 | Prometheus 수집 대상 21개와 알림 규칙 16개 | 실행 | `019_monitor_targets_rules.png` |
| 020 | Grafana 대시보드 최근 3시간(범례 IP는 서버 이름으로 바꿈) | 화면 | `020_grafana_dashboard.png` |
| 021 | 부하 단계 시험 실행 cap-1123(11/23) | 실행 | `021_load_steps_run_1123.png` |
| 022 | 부하 단계 시험 final-cap(11/22) | 기록 | `022_load_steps_1122.png` |
| 023 | 확장 시험: 앱 2대 / 3대 / 2대 × 작업자 2(11/22) | 기록 | `023_load_scale.png` |
| 024 | S1 개선 전: 수동 승격 final-before1(11/22) | 기록 | `024_s1_before.png` |
| 025 | S1 개선 후: final-after(11/22), final-s1cap(11/23) | 기록 | `025_s1_after_records.png` |
| 026 | S1 개선 후 실행 s1-1123(11/23) | 실행 | `026_s1_after_run_1123.png` |
| 027 | S1 장애 1분 뒤 Grafana 알림 목록(final-s1cap) | 화면 | `027_s1_grafana_alerts.png` |
| 028 | S1 장애 전후 patronictl(final-s1cap) | 기록 | `028_s1_patroni_before_after.png` |
| 029 | S1 Grafana 요청 수와 감시 대상 상태(final-s1cap) | 화면 | `029_s1_grafana_graphs.png` |
| 030 | S1 네트워크 분리 final-part(11/22) | 기록 | `030_s1_partition_1122.png` |
| 031 | S1 네트워크 분리 실행 part-1123(11/23) | 실행 | `031_s1_partition_run_1123.png` |
| 032 | Redis 장애: Sentinel 전환 redis-after(11/22) | 기록 | `032_redis_1122.png` |
| 033 | Redis 장애 실행 redis-1123: 전환 안 됨(버그 발견, 11/23) | 실행 | `033_redis_run_nofailover_1123.png` |
| 034 | Redis 장애 실행 redis-1123b: 고친 뒤(11/23) | 실행 | `034_redis_run_fixed_1123.png` |
| 035 | 앱 서버 1대 장애 app-down(11/23 새벽) | 기록 | `035_app_down_1123a.png` |
| 036 | 앱 서버 1대 장애 실행 app-1123(11/23) | 실행 | `036_app_down_run_1123.png` |
| 037 | 은행 느림·중단 final-bank(11/22) | 기록 | `037_bank_1122.png` |
| 038 | 은행 느림·중단 실행 bank-1123(11/23) | 실행 | `038_bank_run_1123.png` |
| 039 | 백업 복구 final-backup(11/22) | 기록 | `039_backup_1122.png` |
| 040 | 백업 복구 실행 backup-1123(11/23) | 실행 | `040_backup_run_1123.png` |
| 041 | S4 첫 시도 final-s4-try1: 키 교체 실패, 차단 plan 중단(11/22) | 기록 | `041_s4_try1.png` |
| 042 | S4 개선 후 final-s4(11/22), final-s4cap(11/23) | 기록 | `042_s4_records.png` |
| 043 | S4 실행 s4-1123(11/23) | 실행 | `043_s4_run_1123.png` |
| 044 | gitleaks가 은행 키 형식을 잡음(시연용 임의 키) | 실행 | `044_s4_gitleaks.png` |
| 045 | S4 Grafana 알림 목록: 은행키외부사용(final-s4cap) | 화면 | `045_s4_grafana_alerts.png` |
| 046 | 고친 Redis 역할로 재생성 final5: 점검 결과, Sentinel이 redis2를 대기 서버로 봄, 두 Redis 모두 NOAUTH(mon은 IP를 바꿔 final5-keep8에서 생성, 11/24) | 기록 | `046_rebuild_final5_check.png` |
| 047 | 재생성 final5 구성에서 Redis 장애 실행 redis-final5: 손으로 고친 것 없이 전환(11/24) | 실행 | `047_redis_run_final5.png` |
| 048 | GitHub Actions 점검 통과: fmt, validate, tflint, trivy, 정책 단위 시험, gitleaks(11/24) | 화면 | `048_github_actions.png` |
| 049 | Nginx 1대 장애 실행 nginx-1124: 실패 7/3,601, 쓰기 유실 0, 알림 없음(11/24) | 실행 | `049_nginx_run_1124.png` |
| 050 | Nginx 장애 중 Prometheus 값: 수집기 up=1, nginx_up=0, Nginx 알림 규칙 없음(11/24) | 실행 | `050_nginx_alert_gap.png` |
| 051 | Nginx중단 알림 규칙 추가 뒤 재시험 nginx-1124b: 알림 +90초(11/24) | 실행 | `051_nginx_run_after_rule.png` |
| 052 | Solid Cloud 콘솔의 서비스 VPC: Redundant VPC offering, Redundant VPC true(11/24, 콘솔 주소는 잘라 냄) | 화면 | `052_vpc_redundant.png` |
