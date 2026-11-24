"""시연 영상 편집. 주소창(위 120px)과 링크 주소 표시(아래 22px)를 잘라 IP를 없앤다.
흐름: 화면이 움직이는 구간은 자막만 띄워 재생하고, 봐야 할 순간에는 화면을 멈춘 채 빨간 테두리를 보여 준다.
입력이 길게 이어지는 구간(아이디·입금·지출 입력)은 2배속으로 재생한다.
좌표는 잘라 낸 화면(1462x832) 기준. 멈출 시각의 화면을 직접 보고 정했다.
사용: python3 annotate.py            → demo.mp4
      python3 annotate.py --stills   → 멈춤 화면만 뽑아 확인용 이미지로"""
import pathlib, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).parent
RAW = HERE / "demo-raw.mov"
FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
END = 263.3
LOGIN = (793, 223, 378, 409)
BASE = "crop=1462:832:0:120,pad=1462:952:0:0:color=0x1f1f1f"
ENC = ["-an", "-c:v", "libx264", "-crf", "22", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", "60", "-video_track_timescale", "15360"]

# 2배속 구간 (원본 시각)
FAST = [(3, 9), (31, 67.5), (131, 150.5), (153, 159), (168, 176.5), (237, 243)]

# (멈출 시각, 멈춤 길이 초, 제목, 설명, 테두리). 멈춤 길이 0이면 그 시각부터 자막만 바꾼다
STOPS = [
 (1, 3, "1. 총무 로그인", "총무 계정으로 로그인한다. 요청은 LB → Nginx → 앱 서버 순서로 들어온다", [LOGIN]),
 (16, 4.5, "2. 회비 현황", "납부 8/12명, 미납 4명(서다은·이서준·임건우·최유나), 은행 입금 대조 상태, 최근 지출",
  [(206, 190, 258, 100), (206, 430, 744, 214), (980, 330, 276, 160), (980, 524, 276, 196)]),
 (30, 4, "3. 가짜 은행에서 입금 만들기", "외부 기관 VPC의 가짜 은행(실제 돈은 움직이지 않는 시험용 서버). 입금자명과 금액을 넣는다",
  [(0, 0, 1462, 36), (222, 354, 712, 44), (980, 240, 276, 256)]),
 (69, 4, "3. 입금 3건 완료", "이서준(이름 일치), '다은'(이름 다름), 김하늘(이미 납부한 회원) 각 30,000원",
  [(202, 226, 1054, 48), (980, 300, 276, 276)]),
 (76, 2.5, "4. 모임장부로 돌아와 입금 대조 화면으로", "은행 조회는 앱 서버만 한다(앱 구역에서 열린 유일한 바깥 통신)", [(1120, 12, 76, 40)]),
 (81, 4.5, "5. 지금 다시 조회 → 새 입금 3건", "이서준은 자동 대조, '다은'과 김하늘은 확인 필요",
  [(202, 98, 1054, 46), (466, 266, 528, 88), (222, 476, 712, 354)]),
 (90, 4, "6. 확인 필요 처리 ① '다은' → 서다은", "입금자명이 회원 이름과 달라 총무가 회원을 골라 확정한다", [(222, 270, 712, 110)]),
 (98, 4, "6. 확인 필요 처리 ② 김하늘 중복 입금", "이미 납부한 회원의 입금이라 '회비 아님'으로 뺀다", [(222, 184, 712, 72)]),
 (104, 4, "6. 확인 필요 처리 ③ '유나회비' → 최유나", "이름이 비슷한 회원을 앱이 먼저 추천하고, 총무가 확정한다", [(222, 334, 712, 116)]),
 (112, 4, "7. 입금 대조 끝", "확인 필요 0건. 누가 어떻게 처리했는지(총무 확정, 회비 아님)가 결과에 남는다",
  [(466, 190, 528, 90), (636, 400, 298, 430)]),
 (116, 3.5, "8. 임건우는 현금으로 냄 → 수동 납부 처리", "은행을 거치지 않은 납부는 총무가 직접 처리한다", [(206, 190, 258, 100), (206, 420, 744, 54)]),
 (120, 3.5, "8. 12/12명 납부 완료", "임건우는 '총무가 수동 확인'으로 기록된다", [(206, 124, 258, 96), (206, 710, 744, 50)]),
 (127, 4, "9. 지출 장부", "들어온 돈, 쓴 돈, 잔액과 변경 기록. 회원 12명 모두에게 공개된다", [(980, 210, 276, 620), (1136, 40, 124, 56)]),
 (152, 3.5, "10. 지출 기록", "11월 정기 산행 식비 45,000원(운영). 기록하는 순간 회원 전체에게 공개된다", [(442, 190, 574, 570)]),
 (166, 4, "11. 장부에 바로 반영", "쓴 돈 203,500원, 변경 기록 맨 위에 '지출 기록'이 남는다",
  [(554, 180, 350, 80), (222, 394, 712, 56), (980, 400, 276, 80)]),
 (167.5, 0, "12. 일부러 잘못된 지출 기록", "12월 지출 35,000원을 잘못 기록한 상황", []),
 (181, 3.5, "13. 잘못된 지출 취소", "지우지 않고 '취소됨'으로 남긴다. 장부를 몰래 고칠 수 없다", [(530, 350, 400, 154)]),
 (187, 4, "13. 취소도 기록으로 남는다", "목록에는 취소선, 변경 기록에는 '지출 취소'", [(222, 336, 712, 60), (994, 366, 248, 54)]),
 (193, 3.5, "14. 은행 상태를 '응답 중단'으로", "은행 점검이나 장애로 응답이 없는 상황을 만든다", [(222, 700, 258, 110)]),
 (203, 4.5, "15. 은행이 응답하지 않을 때", "오류 대신 '마지막으로 가져온 내역'을 보여 주고, 은행 연결은 '응답 없음'",
  [(202, 96, 1054, 50), (994, 266, 262, 88)]),
 (206.8, 3.5, "15. 다른 화면은 정상", "회비 현황은 그대로 동작하고, 입금 대조 칸에만 '은행 응답 없음'이 뜬다", [(206, 190, 258, 100), (980, 330, 276, 160)]),
 (210.5, 3, "16. 은행을 '정상'으로 복구", "", [(210, 690, 270, 130)]),
 (218, 3.5, "16. 다시 조회 성공", "새 입금 없음, 은행 연결 '정상'", [(202, 96, 1054, 50), (994, 266, 262, 88)]),
 (221, 3.5, "17. 연결 키 정기 교체", "새 키를 받고 이전 키는 바로 못 쓰게 한다(키 유출 대응 S4와 같은 기능)", [(994, 470, 248, 140)]),
 (226, 4, "17. 키 교체 완료", "교체일이 오늘(11월 23일)로 바뀌고 새 키로 조회가 정상. 화면에 키 값은 나오지 않는다",
  [(202, 98, 1054, 46), (994, 544, 248, 36)]),
 (232, 0, "18. 로그아웃", "", []),
 (236, 2.5, "19. 회원(이서준)으로 로그인", "같은 서비스, 회원 권한", [LOGIN]),
 (247, 4, "20. 회원 화면: 내 회비", "방금 은행으로 낸 회비가 '납부'로 보이고, 회비가 어디에 쓰였는지 볼 수 있다",
  [(442, 100, 574, 140), (442, 410, 574, 190)]),
 (256, 4.5, "21. 회원도 같은 장부를 본다", "취소된 지출과 변경 기록까지 그대로 공개. 총무 메뉴(현황, 입금 대조)는 없다",
  [(222, 400, 712, 44), (980, 320, 276, 510)]),
 (257.5, 0, "끝", "", []),
]


def run(args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def caption(tmp, key, title, desc):
    (tmp / f"{key}t.txt").write_text(title)
    f = [f"drawtext=fontfile={FONT}:textfile={tmp}/{key}t.txt:fontsize=32:fontcolor=white:x=30:y=852"]
    if desc:
        (tmp / f"{key}d.txt").write_text(desc)
        f.append(f"drawtext=fontfile={FONT}:textfile={tmp}/{key}d.txt:fontsize=24:fontcolor=0xdddddd:x=30:y=900")
    return f


def boxes(bs):
    return [f"drawbox=x={x}:y={y}:w={w}:h={h}:color=red@0.9:t=5" for (x, y, w, h) in bs]


def pieces(a, b):
    """[a, b) 구간을 2배속 경계로 나눈다 → [(시작, 끝, 배속)]"""
    cuts = sorted({a, b, *[x for r in FAST for x in r if a < x < b]})
    out = []
    for s, e in zip(cuts, cuts[1:]):
        fast = any(r0 <= s and e <= r1 for r0, r1 in FAST)
        out.append((s, e, 2 if fast else 1))
    return out


def main():
    tmp = pathlib.Path(tempfile.mkdtemp())
    stills_only = "--stills" in sys.argv
    # 재생 구간에는 직전에 멈춘 단계의 자막을 이어서 띄운다(첫 멈춤 전에는 첫 단계 자막)
    parts, prev, cur = [], 0.0, (STOPS[0][2], STOPS[0][3])
    plan = []  # ('play', a, b, 제목, 설명) / ('hold', t, 길이, 제목, 설명, 테두리)
    for t, hold, title, desc, bs in STOPS:
        if t > prev:
            plan.append(("play", prev, t, *cur))
        if hold:
            plan.append(("hold", t, hold, title, desc, bs))
        prev, cur = t, (title, desc)
    plan.append(("play", prev, END, *cur))

    n = 0
    for step in plan:
        if step[0] == "hold":
            _, t, hold, title, desc, bs = step
            png = tmp / f"s{n}.png"
            run(["-ss", str(t), "-i", str(RAW), "-frames:v", "1", str(png)])
            vf = ",".join([BASE, *boxes(bs), *caption(tmp, f"h{n}", title, desc)])
            if stills_only:
                run(["-i", str(png), "-vf", vf + ",scale=731:-2", str(tmp / f"still{n:02d}.png")])
            else:
                out = tmp / f"p{n:03d}.mp4"
                run(["-loop", "1", "-framerate", "60", "-t", str(hold), "-i", str(png), "-vf", vf, *ENC, str(out)])
                parts.append(out)
            n += 1
        elif not stills_only:
            _, a, b, title, desc = step
            for s, e, sp in pieces(a, b):
                if e - s < 0.05:
                    continue
                ttl = title + ("  (2배속)" if sp == 2 else "")
                vf = ",".join([f"setpts=(PTS-STARTPTS)/{sp}", BASE, *caption(tmp, f"m{n}", ttl, desc)])
                out = tmp / f"p{n:03d}.mp4"
                run(["-ss", str(s), "-to", str(e), "-i", str(RAW), "-vf", vf, *ENC, str(out)])
                parts.append(out)
                n += 1
    if stills_only:
        run(["-pattern_type", "glob", "-i", str(tmp / "still*.png"), "-vf", "tile=3x3", str(tmp / "sheet%d.png")])
        print(tmp)
        return
    (tmp / "list.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    run(["-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), "-c", "copy", "-movflags", "+faststart", str(HERE / "demo.mp4")])


if __name__ == "__main__":
    main()
