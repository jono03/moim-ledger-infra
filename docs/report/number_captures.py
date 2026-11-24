"""캡처를 보고서 흐름 순서대로 001부터 번호를 붙여 evidence/captures/에 모으고 목록(README.md)을 만든다.
보고서 본문은 이미지 대신 "캡처 NNN"으로 근거를 건다.
사용: python3 docs/report/number_captures.py"""
import pathlib, shutil

ROOT = pathlib.Path(__file__).resolve().parents[2]
CAP = ROOT / "evidence/captures"
IMG = ROOT / "docs/report/img"

# (번호, 원본, 새 이름, 설명, 종류) 종류: 실행 = 11/23 터미널에서 실행, 기록 = 측정 기록 파일을 터미널에 띄움, 화면 = 브라우저 화면
ITEMS = [
    ("001", IMG / "s1_dashboard.png", "service_dashboard", "총무 현황: 납부 8/12명, 미납 4명", "화면(시연 영상)"),
    ("002", IMG / "s0_bank.png", "service_bank_deposit", "가짜 은행 입금 화면", "화면(시연 영상)"),
    ("003", IMG / "s2_reconcile.png", "service_reconcile", "입금 대조: 자동 1, 확인 필요 2", "화면(시연 영상)"),
    ("004", IMG / "s3_bank_down.png", "service_bank_down", "은행 중단 중 입금 조회: 마지막 내역 표시", "화면(시연 영상)"),
    ("005", IMG / "s4_member_ledger.png", "service_member_ledger", "회원이 보는 장부와 변경 기록", "화면(시연 영상)"),
    ("006", CAP / "C09_api_check.png", "api_check_36", "LB를 거친 API 점검 36개", "실행"),
    ("007", CAP / "C01_terraform_fmt_validate.png", "terraform_fmt_validate", "terraform fmt -check, validate", "실행"),
    ("008", CAP / "C02_terraform_plan_nochange.png", "terraform_plan_nochange", "terraform plan: 코드와 실제 인프라가 같음", "실행"),
    ("009", CAP / "C03_rebuild_final2.png", "rebuild_final2", "전체 재생성 final2 타임라인(11/22)", "기록"),
    ("010", CAP / "C04_rebuild_terraform_result.png", "rebuild_terraform_result", "재생성 final2의 Terraform destroy·apply 결과", "기록"),
    ("011", CAP / "C05_rebuild_final4_sentinel.png", "rebuild_final4", "Sentinel 추가 뒤 재생성 final4 → final4-keep(11/23)", "기록"),
    ("012", CAP / "C06_infra_check.png", "infra_check", "만들어진 인프라 점검", "실행"),
    ("013", CAP / "C07_iac_checks.png", "iac_checks", "코드 점검: fmt, validate, tflint, trivy, checkov, 정책, gitleaks", "실행"),
    ("014", CAP / "C08_policy_unit_tests.png", "policy_unit_tests", "직접 쓴 정책(OPA) 단위 시험 5/5", "실행"),
    ("015", CAP / "C10_network_paths.png", "network_paths", "접근 경로 시험: 열린 길과 막힌 길", "실행"),
    ("016", CAP / "C11_tls_headers.png", "tls_headers", "LB 443 응답 헤더와 TLS 버전", "실행"),
    ("017", CAP / "C12_backup_vault_permissions.png", "backup_vault_permissions", "보관 VPC: 백업 계정은 새 파일 쓰기만", "실행"),
    ("018", CAP / "C13_ha_status.png", "ha_status", "Patroni, Sentinel 상태", "실행"),
    ("019", CAP / "C14_prometheus_targets_rules.png", "monitor_targets_rules", "Prometheus 수집 대상 21개와 알림 규칙 16개", "실행"),
    ("020", CAP / "C26_grafana_dashboard.png", "grafana_dashboard", "Grafana 대시보드 최근 3시간(범례 IP는 서버 이름으로 바꿈)", "화면"),
    ("021", CAP / "E01_load_steps_run.png", "load_steps_run_1123", "부하 단계 시험 실행 cap-1123(11/23)", "실행"),
    ("022", CAP / "C15_load_steps.png", "load_steps_1122", "부하 단계 시험 final-cap(11/22)", "기록"),
    ("023", CAP / "C16_load_scale.png", "load_scale", "확장 시험: 앱 2대 / 3대 / 2대 × 작업자 2(11/22)", "기록"),
    ("024", CAP / "C17_s1_before.png", "s1_before", "S1 개선 전: 수동 승격 final-before1(11/22)", "기록"),
    ("025", CAP / "C18_s1_after.png", "s1_after_records", "S1 개선 후: final-after(11/22), final-s1cap(11/23)", "기록"),
    ("026", CAP / "E02_s1_auto_run.png", "s1_after_run_1123", "S1 개선 후 실행 s1-1123(11/23)", "실행"),
    ("027", IMG / "c1_s1_alerts.png", "s1_grafana_alerts", "S1 장애 1분 뒤 Grafana 알림 목록(final-s1cap)", "화면"),
    ("028", IMG / "c2_s1_patroni.png", "s1_patroni_before_after", "S1 장애 전후 patronictl(final-s1cap)", "기록"),
    ("029", IMG / "c3_s1_grafana.png", "s1_grafana_graphs", "S1 Grafana 요청 수와 감시 대상 상태(final-s1cap)", "화면"),
    ("030", CAP / "C19_s1_partition.png", "s1_partition_1122", "S1 네트워크 분리 final-part(11/22)", "기록"),
    ("031", CAP / "E03_s1_partition_run.png", "s1_partition_run_1123", "S1 네트워크 분리 실행 part-1123(11/23)", "실행"),
    ("032", CAP / "C20_redis_failover.png", "redis_1122", "Redis 장애: Sentinel 전환 redis-after(11/22)", "기록"),
    ("033", CAP / "E04_redis_run_nofailover.png", "redis_run_nofailover_1123", "Redis 장애 실행 redis-1123: 전환 안 됨(버그 발견, 11/23)", "실행"),
    ("034", CAP / "E04_redis_run.png", "redis_run_fixed_1123", "Redis 장애 실행 redis-1123b: 고친 뒤(11/23)", "실행"),
    ("035", CAP / "C21_app_failover.png", "app_down_1123a", "앱 서버 1대 장애 app-down(11/23 새벽)", "기록"),
    ("036", CAP / "E05_app_run.png", "app_down_run_1123", "앱 서버 1대 장애 실행 app-1123(11/23)", "실행"),
    ("037", CAP / "C22_bank_outage.png", "bank_1122", "은행 느림·중단 final-bank(11/22)", "기록"),
    ("038", CAP / "E06_bank_run.png", "bank_run_1123", "은행 느림·중단 실행 bank-1123(11/23)", "실행"),
    ("039", CAP / "C23_backup_restore.png", "backup_1122", "백업 복구 final-backup(11/22)", "기록"),
    ("040", CAP / "E07_backup_run.png", "backup_run_1123", "백업 복구 실행 backup-1123(11/23)", "실행"),
    ("041", CAP / "C24_s4_try1_open.png", "s4_try1", "S4 첫 시도 final-s4-try1: 키 교체 실패, 차단 plan 중단(11/22)", "기록"),
    ("042", CAP / "C25_s4_final.png", "s4_records", "S4 개선 후 final-s4(11/22), final-s4cap(11/23)", "기록"),
    ("043", CAP / "E08_s4_run.png", "s4_run_1123", "S4 실행 s4-1123(11/23)", "실행"),
    ("044", IMG / "c4_s4_gitleaks.png", "s4_gitleaks", "gitleaks가 은행 키 형식을 잡음(시연용 임의 키)", "실행"),
    ("045", IMG / "c5_s4_alerts.png", "s4_grafana_alerts", "S4 Grafana 알림 목록: 은행키외부사용(final-s4cap)", "화면"),
    ("046", CAP / "E09_rebuild_final5_check.png", "rebuild_final5_check", "고친 Redis 역할로 재생성 final5: 점검 결과, Sentinel이 redis2를 대기 서버로 봄, 두 Redis 모두 NOAUTH(mon은 IP를 바꿔 final5-keep8에서 생성, 11/24)", "기록"),
    ("047", CAP / "E10_redis_run_final5.png", "redis_run_final5", "재생성 final5 구성에서 Redis 장애 실행 redis-final5: 손으로 고친 것 없이 전환(11/24)", "실행"),
    ("048", CAP / "048_github_actions.png", "github_actions", "GitHub Actions 점검 통과: fmt, validate, tflint, trivy, 정책 단위 시험, gitleaks(11/24)", "화면"),
    ("049", CAP / "E11_nginx_run.png", "nginx_run_1124", "Nginx 1대 장애 실행 nginx-1124: 실패 7/3,601, 쓰기 유실 0, 알림 없음(11/24)", "실행"),
    ("050", CAP / "E12_nginx_alert_gap.png", "nginx_alert_gap", "Nginx 장애 중 Prometheus 값: 수집기 up=1, nginx_up=0, Nginx 알림 규칙 없음(11/24)", "실행"),
    ("051", CAP / "E13_nginx_run_after.png", "nginx_run_after_rule", "Nginx중단 알림 규칙 추가 뒤 재시험 nginx-1124b: 알림 +90초(11/24)", "실행"),
    ("052", CAP / "C27_vpc_redundant.png", "vpc_redundant", "Solid Cloud 콘솔의 서비스 VPC: Redundant VPC offering, Redundant VPC true(11/24, 콘솔 주소는 잘라 냄)", "화면"),
]


def main():
    # 이미 번호가 붙은 것은 건너뛴다(원본은 번호를 붙일 때 지움)
    missing = [str(src) for num, src, name, *_ in ITEMS if not src.exists() and not (CAP / f"{num}_{name}.png").exists()]
    if missing:
        raise SystemExit("없는 파일: " + ", ".join(missing))
    for num, src, name, desc, kind in ITEMS:
        if src.exists() and src != CAP / f"{num}_{name}.png":
            shutil.copy2(src, CAP / f"{num}_{name}.png")
    for num, src, name, *_ in ITEMS:  # 옮긴 원본 정리(번호 붙은 사본만 남김)
        if src.parent == CAP and src.exists() and src != CAP / f"{num}_{name}.png":
            src.unlink()
    for f in IMG.glob("[sc][0-9]_*.png"):
        f.unlink()
    rows = ["# 캡처 목록", "",
            "보고서 본문의 \"캡처 NNN\"은 이 폴더의 `NNN_*.png`를 가리킨다.",
            "- 실행: 11/23(046 이후는 11/24)에 macOS 터미널에서 명령을 실행하고 창을 찍음 (`docs/report/term_capture.py`)",
            "- 기록: 측정 때 남은 기록 파일을 터미널에 띄워 찍음",
            "- 화면: 브라우저 화면(서비스는 시연 영상 `evidence/video/demo.mp4`에서 뽑음)",
            "IP는 `tests/mask_ip.sh`로 서버 이름이나 x.x.x.x로, 은행 키는 앞부분만 남기고 가렸다.", "",
            "| 번호 | 내용 | 종류 | 파일 |", "|---|---|---|---|"]
    rows += [f"| {num} | {desc} | {kind} | `{num}_{name}.png` |" for num, _, name, desc, kind in ITEMS]
    (CAP / "README.md").write_text("\n".join(rows) + "\n")
    print(len(ITEMS), "개 정리")


if __name__ == "__main__":
    main()
