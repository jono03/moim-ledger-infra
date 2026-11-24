"""근거 캡처를 실제 macOS 터미널에서 찍는다.
터미널 창을 열어 명령을 한 줄씩 넣고, 끝날 때까지 기다린 뒤 창 높이를 출력에 맞추고, 창 안쪽 사각형 영역을 screencapture로 찍는다.
IP가 나오는 명령은 뒤에 tests/mask_ip.sh를 붙여 화면에 나오기 전에 가린다(명령줄에 그대로 보인다).
사용: python3 docs/report/term_capture.py [번호...]   →  evidence/captures/Cnn_*.png
필요: macOS 터미널, 화면 기록 권한, VPN(실시간 항목)"""
import pathlib, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "evidence/captures"
M = " | tests/mask_ip.sh"
LB = "LB=$(cd terraform/infra && terraform output -json public_ips | python3 -c 'import sys,json; print(json.load(sys.stdin)[\"service_lb\"])')"

# 번호: (파일 이름, 설명, 시작 폴더, [명령], 칸 수, 글자 크기)
SPECS = {
    1: ("C01_terraform_fmt_validate.png", "terraform fmt -check, validate (실행)", "terraform/infra",
        ["terraform fmt -check -recursive && echo 'fmt: 고칠 것 없음'", "terraform validate"], 100, 12),
    2: ("C02_terraform_plan_nochange.png", "terraform plan: 코드와 실제 인프라가 같음 (실행)", "terraform/infra",
        ["terraform plan -no-color | tail -3"], 100, 12),
    3: ("C03_rebuild_final2.png", "전체 재생성 final2 타임라인 (11/22 기록 파일)", ".",
        ["cat evidence/rebuild/final2/timeline.txt" + M], 150, 11),
    4: ("C04_rebuild_terraform_result.png", "재생성 final2의 Terraform 결과 (11/22 로그 파일)", ".",
        ["cd evidence/rebuild/final2", "grep -E '^Plan:' destroy-plan.txt apply-plan.txt egress-plan.txt",
         "grep -c 'cloudstack_instance.this: Creation complete' apply.log",
         "grep -h 'Apply complete' destroy.log apply.log egress.log"], 110, 12),
    5: ("C05_rebuild_final4_sentinel.png", "Sentinel 추가 뒤 처음부터 재생성 final4 → final4-keep (11/23 기록 파일)", ".",
        ["cat evidence/rebuild/final4/timeline.txt evidence/rebuild/final4-keep/timeline.txt | grep -v 'Warning: Perm'" + M], 175, 10),
    6: ("C06_infra_check.png", "만들어진 인프라 점검 (실행)", ".", ["bash tests/infra_check.sh" + M], 100, 12),
    7: ("C07_iac_checks.png", "코드 점검: fmt, validate, tflint, trivy, checkov, 정책, gitleaks (실행)", ".",
        ["bash tests/check-iac.sh 2>&1 | grep -v '^$'" + M], 110, 10),
    8: ("C08_policy_unit_tests.png", "직접 쓴 정책(OPA) 단위 시험: 일부러 어긴 입력을 걸러냄 (실행)", "terraform/infra",
        ["conftest verify -p ../policy --report full"], 100, 12),
    9: ("C09_api_check.png", "LB를 거친 API 점검 36개 (실행)", ".", ["bash tests/api_check_lb.sh" + M], 125, 10),
    10: ("C10_network_paths.png", "접근 경로 시험 (실행)", ".", ["bash tests/net_check.sh" + M], 100, 12),
    11: ("C11_tls_headers.png", "LB 443: 응답 헤더와 TLS 버전 (실행)", ".",
         [LB, "curl -skI https://$LB/login.html | grep -iE '^(HTTP|server|strict|x-)'",
          "for v in tls1_1 tls1_2 tls1_3; do echo \"-- $v\"; echo | openssl s_client -connect $LB:443 -$v 2>&1 | grep -E 'Protocol  *:|Cipher is|no protocols' | head -2; done" + M], 125, 11),
    12: ("C12_backup_vault_permissions.png", "보관 VPC: 백업 계정은 새 파일 쓰기만 (실행)", ".", ["bash tests/vault_check.sh" + M], 120, 11),
    13: ("C13_ha_status.png", "Patroni, Sentinel 상태 (실행)", ".", ["bash tests/ha_status.sh" + M], 105, 12),
    14: ("C14_prometheus_targets_rules.png", "Prometheus 수집 대상과 알림 규칙 (실행)", ".", ["bash tests/monitor_check.sh" + M], 100, 11),
    15: ("C15_load_steps.png", "부하 단계 시험 final-cap (11/22 결과 파일)", ".", ["python3 tests/load_table.py evidence/load/final-cap"], 90, 12),
    16: ("C16_load_scale.png", "확장 시험: 앱 2대 / 3대 / 2대 × 작업자 2 (11/22 결과 파일)", ".",
         ["for r in scale-app2 scale-app3 scale-app2-w2; do echo \"[$r]\"; python3 tests/load_table.py evidence/load/$r; done"], 90, 12),
    17: ("C17_s1_before.png", "S1 개선 전: 수동 승격 final-before1 (11/22 기록 파일)", ".",
         ["grep -v -E 'uvicorn|systemd|moim-app' scenarios/s1/final-before1/timeline.txt" + M, "cat scenarios/s1/final-before1/report.txt"], 120, 10),
    18: ("C18_s1_after.png", "S1 개선 후: Patroni 자동 승격 final-after, final-s1cap (기록 파일)", ".",
         ["cd scenarios/s1", "grep -E 'promoted|알림|강제 종료' final-after/timeline.txt final-s1cap/timeline.txt | ../../tests/mask_ip.sh",
          "grep -E '공백|쓰기 응답|유실' final-after/report.txt final-s1cap/report.txt"], 150, 10),
    19: ("C19_s1_partition.png", "S1 네트워크 분리 final-part (11/22 기록 파일)", ".",
         ["cd scenarios/s1/final-part", "grep -E 'demoting|promoted|분리|강제|db1에만' timeline.txt | ../../../tests/mask_ip.sh", "grep -E '공백|쓰기 응답|유실|커밋' report.txt"], 160, 10),
    20: ("C20_redis_failover.png", "Redis 주 서버 장애: Sentinel 전환 redis-after (11/22 기록 파일)", ".",
         ["cd evidence/redis/redis-after", "cat timeline.txt | ../../../tests/mask_ip.sh", "grep -E '공백|쓰기 응답|유실|실패' report.txt"], 110, 11),
    21: ("C21_app_failover.png", "앱 서버 1대 장애 app-down (11/23 기록 파일)", ".",
         ["cd evidence/app/app-down", "cat timeline.txt | ../../../tests/mask_ip.sh", "grep -E '요청|실패|공백|쓰기 응답' report.txt"], 110, 11),
    22: ("C22_bank_outage.png", "은행 느림·중단 final-bank (11/22 결과 파일)", ".", ["cat evidence/bank/final-bank/report.txt"], 140, 10),
    23: ("C23_backup_restore.png", "백업 복구 final-backup (11/22 기록 파일)", ".", ["cat evidence/backup/final-backup/timeline.txt"], 100, 12),
    24: ("C24_s4_try1_open.png", "S4 첫 시도 final-s4-try1: 키 교체 401 실패, 차단 plan 중단 (11/22 기록 파일)", ".",
         ["cat scenarios/s4/final-s4-try1/timeline.txt" + M], 120, 11),
    25: ("C25_s4_final.png", "S4 개선 후 final-s4, final-s4cap (기록 파일)", ".",
         ["cd scenarios/s4", "grep -v Modifications final-s4/timeline.txt | ../../tests/mask_ip.sh", "grep -v Modifications final-s4cap/timeline.txt | ../../tests/mask_ip.sh"], 125, 10),
}

# 실험을 터미널에서 다시 돌리며 찍는다(11/23). 끝난 뒤 되돌리기는 화면 밖에서 한다
SPECS.update({
    101: ("E01_load_steps_run.png", "부하 단계 시험 실행 cap-1123", ".", ['bash tests/capacity_run.sh cap-1123 "20 50 100 200"' + M], 150, 11),
    102: ("E02_s1_auto_run.png", "S1 개선 후(Patroni) 실행 s1-1123", ".", ["bash tests/s1_measure.sh s1-1123 auto 6m" + M], 150, 10),
    103: ("E03_s1_partition_run.png", "S1 네트워크 분리 실행 part-1123", ".", ["bash tests/s1_measure.sh part-1123 partition 8m" + M], 170, 9),
    104: ("E04_redis_run.png", "Redis 주 서버 장애 실행 redis-1123d (redis2 비밀번호 고친 뒤)", ".", ["bash tests/redis_measure.sh redis-1123d" + M], 150, 10),
    105: ("E05_app_run.png", "앱 서버 1대 장애 실행 app-1123", ".", ["bash tests/app_measure.sh app-1123" + M], 150, 10),
    106: ("E06_bank_run.png", "은행 느림·중단 실행 bank-1123", ".", ["bash tests/bank_measure.sh bank-1123" + M], 160, 10),
    107: ("E07_backup_run.png", "백업 복구 실행 backup-1123", ".", ["bash tests/backup_restore.sh backup-1123" + M], 130, 11),
    108: ("E08_s4_run.png", "S4 은행 키 유출 실행 s4-1123", ".", ["bash tests/s4_measure.sh s4-1123" + M], 150, 10),
    109: ("E09_rebuild_final5_check.png", "고친 Redis 역할로 재생성 final5 (mon은 IP를 바꿔 final5-keep8에서 생성): 점검 결과", ".", ["cat evidence/rebuild/final5-keep8/timeline.txt" + M], 150, 10),
    110: ("E10_redis_run_final5.png", "재생성 final5 구성에서 Redis 주 서버 장애 실행 redis-final5 (손으로 고친 것 없음)", ".", ["bash tests/redis_measure.sh redis-final5" + M], 150, 10),
    111: ("E11_nginx_run.png", "Nginx 1대 장애 실행 nginx-1124", ".", ["bash tests/nginx_measure.sh nginx-1124" + M], 150, 10),
    112: ("E12_nginx_alert_gap.png", "Nginx 장애 중 Prometheus 값: up=1, nginx_up=0, Nginx 알림 규칙 없음", ".", ["bash tests/nginx_alert_check.sh nginx-1124" + M], 120, 11),
    113: ("E13_nginx_run_after.png", "Nginx중단 알림 규칙을 넣은 뒤 Nginx 1대 장애 재시험 nginx-1124b", ".", ["bash tests/nginx_measure.sh nginx-1124b" + M], 150, 10),
})
AFTER = {102: "cd config/ansible && ../../.venv/bin/ansible-playbook s1-auto-restore.yml",
         103: "cd config/ansible && ../../.venv/bin/ansible-playbook s1-auto-restore.yml"}


def osa(script):
    return subprocess.run(["osascript", "-e", script], capture_output=True, text=True).stdout.strip()


def shoot(n):
    name, title, cwd, cmds, cols, size = SPECS[n]
    path = (ROOT / cwd).as_posix()
    wid = osa(f'''tell application "Terminal"
  activate
  set t to do script "cd '{path}'; export PS1='$ '"
  -- 앞쪽 창이 아니라 방금 만든 탭이 들어 있는 창을 고른다(다른 터미널 창을 쓰는 중이어도 섞이지 않게)
  set w to missing value
  set tt to tty of t
  repeat with x in windows
    if tty of selected tab of x is tt then set w to x
  end repeat
  if w is missing value then error "새 창을 찾지 못함"
  set font size of t to {size}
  set number of columns of t to {cols}
  set number of rows of t to 70
  delay 1
  do script "clear" in t
  return id of w
end tell''')
    time.sleep(1.5)
    for c in cmds:
        esc = c.replace("\\", "\\\\").replace('"', '\\"')
        osa(f'tell application "Terminal" to do script "{esc}" in selected tab of (first window whose id is {wid})')
        time.sleep(1)
        for _ in range(1500):
            if osa(f'tell application "Terminal" to busy of selected tab of (first window whose id is {wid})') != "true":
                break
            time.sleep(1)
        time.sleep(0.5)
    text = osa(f'tell application "Terminal" to contents of selected tab of (first window whose id is {wid})')
    lines = text.rstrip().split("\n")
    rows = min(len(lines) + 1, 70)
    # 창은 70줄 그대로 두고, 찍을 높이만 출력 줄 수에 맞춘다(창을 줄이면 터미널이 아래쪽 빈 줄을 남긴다)
    b = osa(f'''tell application "Terminal"
  set w to (first window whose id is {wid})
  set index of w to 1
  activate
  delay 1
  set b to bounds of w
  return (item 1 of b as text) & "," & (item 2 of b as text) & "," & (item 3 of b as text) & "," & (item 4 of b as text) & "," & (number of rows of selected tab of w as text)
end tell''')
    x1, y1, x2, y2, R = map(int, b.split(","))
    if len(lines) + 1 > R:
        print(name, f"경고: 출력 {len(lines)}줄이 창 {R}줄보다 길어 위가 잘림")
    rows = min(len(lines) + 1, R)
    title = 28
    lh = (y2 - y1 - title) / R
    bounds = f"{x1 + 3},{y1 + 3},{x2 - x1 - 6},{int(title - 3 + rows * lh + 6)}"
    time.sleep(0.5)
    subprocess.run(["screencapture", "-x", "-R", bounds, str(OUT / name)], check=True)
    osa(f'tell application "Terminal" to close (first window whose id is {wid}) saving no')
    if n in AFTER:
        r = subprocess.run(["bash", "-c", AFTER[n]], cwd=ROOT, capture_output=True, text=True)
        print(name, "되돌리기", "성공" if r.returncode == 0 else f"실패 {r.returncode}")
    import re
    left = [ip for ip in re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", text) if ip not in ("0.0.0.0", "1.1.1.1")]
    print(name, f"{len(lines)}줄", "화면에 남은 IP:", left or "없음")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pick = [int(x) for x in sys.argv[1:]] or sorted(n for n in SPECS if n < 100)
    for n in pick:
        shoot(n)
    # 목록(README.md)은 번호를 붙일 때 docs/report/number_captures.py가 만든다


if __name__ == "__main__":
    main()
