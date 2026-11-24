"""보고서 흐름도(구성도, 요청 흐름, 배포 흐름, 시나리오 대응 흐름)를 SVG로 그린다.
사용: python3 docs/report/make_diagrams.py  →  docs/report/img/d*.svg"""
import pathlib

OUT = pathlib.Path(__file__).resolve().parent / "img"
FONT = "font-family='Apple SD Gothic Neo, Malgun Gothic, sans-serif'"
INK, SUB, RED, BLUE = "#222", "#666", "#c9302c", "#2b5797"
TIER = {  # 채우기, 테두리, 글자
    "pub": ("#e6f3ee", "#2f7d62", "#1d4f3e"),
    "app": ("#eeedfb", "#5b52b5", "#3a3480"),
    "data": ("#fbeee8", "#a5492a", "#6e2f1a"),
    "ext": ("#f2f2f2", "#888888", "#333333"),
    "box": ("#ffffff", "#9a9a9a", "#222222"),
    "hot": ("#fdecea", "#c9302c", "#8a1f1c"),
    "ok": ("#e8f1fb", "#2b5797", "#1b3a66"),
}
# 구성도 외의 흐름도는 손으로 그린 것처럼 단순하게: 각진 상자, 검은 얇은 테두리, 흰 바탕, 강조만 옅은 파랑
PLAIN = False
PLAIN_PAL = {"ok": ("#dbe5f1", "#222222", "#111111"), "hot": ("#eeeeee", "#222222", "#111111")}


def pal(kind):
    if PLAIN:
        return PLAIN_PAL.get(kind, ("#ffffff", "#222222", "#111111"))
    return TIER[kind]


DEFS = ("<defs><marker id='a' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7' markerHeight='7' orient='auto-start-reverse'>"
        "<path d='M1 1L9 5L1 9z' fill='context-stroke'/></marker></defs>")


def svg(w, h, body):
    font = "font-family='Arial, Apple SD Gothic Neo, Malgun Gothic, sans-serif'" if PLAIN else FONT
    return (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}' width='{w}' height='{h}' {font}>"
            f"{DEFS}<rect width='{w}' height='{h}' fill='white'/>{''.join(body)}</svg>")


def t(x, y, s, size=13, anchor="middle", color=INK, weight=400):
    if PLAIN and color not in (INK, SUB, "white"):
        color = INK
    return f"<text x='{x}' y='{y}' font-size='{size}' text-anchor='{anchor}' fill='{color}' font-weight='{weight}'>{s}</text>"


def box(x, y, w, h, title, sub="", kind="box", sub2=""):
    f, s, c = pal(kind)
    out = [f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{0 if PLAIN else 6}' fill='{f}' stroke='{s}' stroke-width='{1.3 if PLAIN else 1.2}'/>"]
    lines = [l for l in (sub, sub2) if l]
    ty = y + h / 2 - (len(lines) * 8) + 5
    out.append(t(x + w / 2, ty, title, 14, color=c, weight=600))
    for i, l in enumerate(lines):
        out.append(t(x + w / 2, ty + 18 + i * 16, l, 11.5, color=c))
    return "".join(out)


def zone(x, y, w, h, label, kind, dashed=False):
    f, s, c = pal(kind)
    dash = " stroke-dasharray='6 4'" if dashed else ""
    fill = "none" if dashed or PLAIN else f
    return (f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{0 if PLAIN else 10}' fill='{fill}' stroke='{s}' stroke-width='1'{dash}/>"
            + t(x + 12, y + 18, label, 12, "start", c, 600))


def arrow(pts, color=INK, dash=False, label="", lx=None, ly=None, lanchor="middle", lcolor=None, width=1.4):
    if PLAIN:
        color = INK if color != SUB else "#555555"
    d = "M" + " L".join(f"{x} {y}" for x, y in pts)
    da = " stroke-dasharray='5 4'" if dash else ""
    out = f"<path d='{d}' fill='none' stroke='{color}' stroke-width='{width}'{da} marker-end='url(#a)'/>"
    if label:
        out += t(lx, ly, label, 11.5, lanchor, lcolor or color)
    return out


def num(x, y, n, color=BLUE):
    if PLAIN:
        return f"<circle cx='{x}' cy='{y}' r='10' fill='white' stroke='{INK}' stroke-width='1.2'/>" + t(x, y + 4, n, 11, color=INK, weight=600)
    return f"<circle cx='{x}' cy='{y}' r='10' fill='{color}'/>" + t(x, y + 4, n, 11, color="white", weight=600)


def d_problem():
    b = []
    b.append(t(20, 26, "지금: 총무가 손으로 맞춘다", 14, "start", INK, 600))
    xs = [20, 230, 440, 650]
    items = [("통장 앱", "입금 알림 확인"), ("엑셀", "이름 대조, 납부 표시"), ("단톡방", "미납자 공지, 영수증 사진"), ("다음 총무", "파일 인계, 기록 유실")]
    for i, (a, s) in enumerate(items):
        b.append(box(xs[i], 40, 180, 60, a, s, "ext"))
        if i < 3:
            b.append(arrow([(xs[i] + 180, 70), (xs[i + 1] - 4, 70)], SUB))
    b.append(t(20, 128, "입금자명이 다르면(별명, 부모님 이름) 사람이 추측한다. 지출은 총무만 알고, 장부를 고쳐도 흔적이 없다.", 12, "start", RED))
    b.append(t(20, 172, "모임장부: 은행 내역을 자동으로 가져와 맞추고, 장부는 모두에게 공개한다", 14, "start", INK, 600))
    items = [("은행 입금", "거래 번호로 이어 받기"), ("자동 대조", "이름·금액이 맞으면 납부"), ("확인 필요", "애매한 건만 총무가 확정"), ("공개 장부", "회원 전원, 변경 기록")]
    for i, (a, s) in enumerate(items):
        b.append(box(xs[i], 186, 180, 60, a, s, "ok"))
        if i < 3:
            b.append(arrow([(xs[i] + 180, 216), (xs[i + 1] - 4, 216)], BLUE))
    (OUT / "d1_problem.svg").write_text(svg(850, 262, b))


def d_arch():
    b = []
    b.append(box(140, 16, 190, 44, "사용자", "브라우저, HTTPS", "box"))
    b.append(box(370, 16, 190, 44, "관리자", "학교 VPN 대역만", "box"))
    b.append(zone(30, 84, 600, 470, "서비스 VPC  10.10.0.0/16", "box", dashed=True))
    b.append(f"<rect x='50' y='110' width='560' height='34' rx='6' fill='#f7f7f7' stroke='#9a9a9a'/>")
    b.append(t(330, 132, "가상 라우터: LB(80·443 → Nginx 2대), 포트포워딩(22 → 배스천), NAT", 12.5))
    b.append(arrow([(235, 60), (235, 108)]))
    b.append(arrow([(465, 60), (465, 108)]))
    b.append(zone(50, 156, 560, 118, "공개 구역 10.10.1.0/24", "pub"))
    for i, (n, s) in enumerate([("nginx1", "TLS, 분배"), ("nginx2", "TLS, 분배"), ("bastion", "관리 접속"), ("mon", "감시, 3번째 표")]):
        b.append(box(66 + i * 134, 190, 122, 64, n, s, "pub"))
    b.append(zone(50, 286, 560, 118, "앱 구역 10.10.2.0/24  (밖으로는 은행만 나감)", "app"))
    for i, (n, s) in enumerate([("app1", "FastAPI"), ("app2", "FastAPI"), ("redis1", "세션 주"), ("redis2", "세션 대기")]):
        b.append(box(66 + i * 134, 320, 122, 64, n, s, "app"))
    b.append(zone(50, 416, 560, 124, "데이터 구역 10.10.3.0/24", "data"))
    b.append(box(66, 450, 122, 64, "db1", "PostgreSQL 주", "data"))
    b.append(box(200, 450, 122, 64, "db2", "동기 대기", "data"))
    b.append(t(345, 470, "Patroni + etcd 3개(db1, db2, mon)", 12, "start", TIER["data"][2]))
    b.append(t(345, 488, "Sentinel 3개(redis1, redis2, mon)", 12, "start", TIER["app"][2]))
    b.append(t(345, 506, "과반(2표)을 얻은 쪽만 주 서버가 된다", 12, "start", SUB))
    b.append(zone(660, 156, 220, 248, "외부 기관 VPC 10.20.0.0/16", "ext"))
    b.append(box(680, 196, 180, 60, "bank", "가짜 은행 API 8090", "ext"))
    b.append(box(680, 300, 180, 60, "loadgen", "k6, LB로 부하", "ext"))
    b.append(zone(660, 416, 220, 124, "보관 VPC 10.30.0.0/16", "ext"))
    b.append(box(680, 456, 180, 60, "backup", "암호화 백업, 쓰기만", "ext"))
    b.append(arrow([(610, 352), (640, 352), (640, 226), (678, 226)], BLUE))
    b.append(arrow([(610, 486), (678, 486)], BLUE))
    b.append(arrow([(860, 330), (890, 330), (890, 127), (613, 127)], SUB, dash=True))
    (OUT / "d2_architecture.svg").write_text(svg(900, 570, b))


def d_request():
    b = []
    y = 120
    b.append(box(20, y, 130, 60, "브라우저", "총무 / 회원", "box"))
    b.append(box(190, y, 130, 60, "LB", "가상 라우터", "pub"))
    b.append(box(360, y, 130, 60, "Nginx 2대", "TLS 종료", "pub"))
    b.append(box(530, y, 130, 60, "앱 2대", "FastAPI", "app"))
    for x0, x1 in [(150, 190), (320, 360), (490, 530)]:
        b.append(arrow([(x0, y + 30), (x1 - 3, y + 30)]))
    b.append(box(730, 10, 150, 56, "Redis 주", "세션, 로그인 제한", "app"))
    b.append(box(730, 92, 150, 56, "DB 주", "장부, 회비, 입금", "data"))
    b.append(box(730, 174, 150, 44, "db2", "동기 대기", "data"))
    b.append(box(730, 246, 150, 56, "가짜 은행", "입금 내역 조회", "ext"))
    b.append(arrow([(660, 136), (686, 136), (686, 38), (727, 38)]))
    b.append(arrow([(660, 146), (700, 146), (700, 120), (727, 120)]))
    b.append(arrow([(660, 164), (714, 164), (714, 274), (727, 274)], BLUE))
    b.append(arrow([(805, 148), (805, 172)], SUB, dash=True))
    for x, yy, n in [(170, y - 14, "1"), (340, y - 14, "2"), (510, y - 14, "3"), (600, y - 14, "4")]:
        b.append(num(x, yy, n))
    notes = [
        (20, "1. 80·443만 열림(80은 443으로 넘김). LB가 두 Nginx로 나눔"),
        (20, "2. 화면 파일은 Nginx가 주고 /api만 앱으로. 로그인은 IP당 초당 2건"),
        (20, "   앱이 2초 안에 연결을 안 받으면 다른 앱으로 다시 보냄"),
        (20, "3. 먼저 Redis에서 세션 확인. 없으면 401"),
        (20, "4. DB는 쓰기 가능한 주 서버로만(읽기 포함). 쓰기는 db2가 받아야 커밋"),
        (20, "   은행은 입금 조회 때만. 앱 구역에서 열린 유일한 바깥 통신"),
    ]
    for i, (x, s) in enumerate(notes):
        b.append(t(x, 218 + i * 22, s, 12.5, "start", INK if not s.startswith("   ") else SUB))
    (OUT / "d3_request.svg").write_text(svg(900, 370, b))


def d_deploy():
    b = []
    steps = [("destroy", "99초", "plan 검사 후", "box"), ("apply", "193초", "VM 동시 3대", "box"), ("인벤토리", "자동 생성", "SSH 설정 포함", "box"),
             ("SSH 대기", "279초", "3분 넘으면 재부팅", "box"), ("Ansible", "741초", "실패 시 한 번 더", "box"), ("외부 통신 닫기", "11초", "앱 구역", "box"), ("점검", "API 36개", "Patroni·Sentinel", "ok")]
    xs = [20, 145, 270, 395, 520, 645, 770]
    for i, (n, s, s2, k) in enumerate(steps):
        b.append(box(xs[i], 50, 112, 78, n, s, k, s2))
        if i < len(steps) - 1:
            b.append(arrow([(xs[i] + 112, 89), (xs[i + 1] - 3, 89)]))
    b.append(t(20, 30, "tests/rebuild.sh 한 번 (final2, 합계 1,366초 ≈ 23분)", 14, "start", INK, 600))
    b.append(t(20, 158, "plan에 예상 밖 변경이 있으면 apply하지 않고 멈춘다. 앱 구역 인터넷은 구축(패키지 설치) 동안만 연다.", 12, "start", SUB))
    b.append(t(20, 182, "plan 파일(API 키 포함)은 임시 폴더에만 두고 끝나면 지운다. 로그의 키·서명·IP는 끝날 때 가린다.", 12, "start", RED))
    (OUT / "d4_deploy.svg").write_text(svg(900, 198, b))


def lane(b, y, label, steps, scale, x0, kind):
    b.append(t(20, y + 26, label, 13.5, "start", INK, 600))
    for s0, s1, name, k in steps:
        x, w = x0 + s0 * scale, max((s1 - s0) * scale, 4)
        f, st, c = pal(k)
        b.append(f"<rect x='{x}' y='{y}' width='{w}' height='40' fill='{f}' stroke='{st}'/>")
        if w > 60:
            b.append(t(x + w / 2, y + 25, name, 12, color=c))


def d_s1():
    b = []
    x0, scale = 140, 6.6
    b.append(t(20, 24, "db1(주 서버)이 0초에 멈췄을 때", 14, "start", INK, 600))
    for s in range(0, 111, 10):
        x = x0 + s * scale
        b.append(f"<line x1='{x}' y1='40' x2='{x}' y2='300' stroke='#eeeeee'/>" + t(x, 316, f"{s}초", 11, color=SUB))
    lane(b, 56, "개선 전", [(0, 82, "쓰기 실패, 사람은 아직 모름", "hot"), (82, 85, "", "box"), (85, 99, "앱 재시작", "hot")], scale, x0, "hot")
    for s, lab, row, anc in [(82, "알림 보고 런북 실행 82초", 0, "end"), (85, "db2 승격 85초", 1, "start"), (99, "쓰기 재개 99초", 0, "start")]:
        x = x0 + s * scale
        b.append(f"<line x1='{x}' y1='96' x2='{x}' y2='{108 + row * 16}' stroke='{INK}'/>" + t(x + (3 if anc == "start" else -3), 118 + row * 16, lab, 11.5, anc))
    lane(b, 176, "개선 후", [(0, 28, "etcd 주인 표시 만료 대기", "hot"), (28, 110, "db2가 주 서버로 서비스 계속", "ok")], scale, x0, "ok")
    for s, lab, row in [(28, "db2 자동 승격, 쓰기 재개 28.9초", 0), (45, "알림 45초: 사람은 원인 확인만", 1)]:
        x = x0 + s * scale
        b.append(f"<line x1='{x}' y1='216' x2='{x}' y2='{228 + row * 16}' stroke='{INK}'/>" + t(x + 3, 238 + row * 16, lab, 11.5, "start"))
    b.append(t(20, 346, "두 경우 모두 응답 200을 받은 쓰기는 DB에 전부 있다(유실 0). 동기 복제라 db2가 받아야 커밋이 끝나기 때문이다.", 12, "start", SUB))
    (OUT / "d5_s1_flow.svg").write_text(svg(900, 360, b))


def d_partition():
    b = []
    b.append(zone(20, 40, 380, 230, "분리 상태", "box", dashed=True))
    b.append(box(50, 80, 120, 56, "db1", "예전 주 서버", "hot"))
    b.append(box(250, 80, 120, 56, "db2", "동기 대기", "data"))
    b.append(box(250, 190, 120, 56, "mon", "etcd 3번째", "pub"))
    b.append(box(50, 190, 120, 56, "앱", "db1에 그대로 닿음", "app"))
    b.append(f"<line x1='210' y1='60' x2='210' y2='260' stroke='{INK if PLAIN else RED}' stroke-width='2' stroke-dasharray='8 5'/>")
    b.append(t(214, 56, "통신 끊음", 11.5, "start", RED))
    b.append(arrow([(110, 190), (110, 139)], SUB))
    b.append(f"<line x1='310' y1='136' x2='310' y2='190' stroke='{pal('data')[1]}'/>")
    b.append(t(318, 166, "2표", 12, "start", pal("data")[2], 600))
    steps = [("0초", "db1 ↔ db2·mon 통신만 끊음. 앱 → db1은 그대로"),
             ("12초", "db1: 과반에 닿지 않자 스스로 읽기 전용으로 내려감"),
             ("25초", "db2: db2와 mon 2표로 주 서버가 됨"),
             ("27초", "쓰기 재개(공백 26.5초). 응답 200 받은 쓰기 918건 모두 있음"),
             ("4분", "분리 해제. db1이 사람 손 없이 대기 서버로 다시 붙음")]
    for i, (tm, s) in enumerate(steps):
        y = 64 + i * 46
        b.append(num(440, y, str(i + 1)))
        b.append(t(460, y + 4, tm, 13, "start", BLUE, 600) + t(510, y + 4, s, 12.5, "start"))
    (OUT / "d6_partition.svg").write_text(svg(900, 290, b))


def d_s4():
    b = []
    b.append(t(20, 24, "유출된 은행 연결 키가 낯선 주소에서 쓰였을 때", 14, "start", INK, 600))
    steps = [("0초", "유출 키로 조회", "200, 거래 내역 노출", "hot"), ("19초", "탐지", "알림 '은행키외부사용'", "ok"),
             ("19초", "차단", "키 교체, 유출 키 401", "ok"), ("54초", "외부 통신 닫기", "앱 → 인터넷 000, 은행 200", "ok")]
    for i, (tm, n, s, k) in enumerate(steps):
        x = 20 + i * 220
        b.append(t(x + 95, 52, tm, 13, color=BLUE, weight=600))
        b.append(box(x, 62, 190, 62, n, s, k))
        if i < 3:
            b.append(arrow([(x + 190, 93), (x + 217, 93)]))
    b.append(t(20, 160, "재발을 막는 겹", 14, "start", INK, 600))
    layers = [("커밋 전", "gitleaks 은행 키 형식 규칙"), ("은행 쪽", "등록 주소 밖 호출을 지표로 셈"),
              ("앱 기능", "버튼 하나로 키 교체, 예전 키 즉시 무효"), ("네트워크", "앱 구역 나가는 통신은 은행만")]
    for i, (n, s) in enumerate(layers):
        x = 20 + i * 220
        b.append(box(x, 172, 190, 58, n, s, "box"))
    b.append(t(20, 256, "측정 기록에는 키의 앞부분(garam_)만 남기고 나머지는 가린다.", 12, "start", SUB))
    (OUT / "d7_s4_flow.svg").write_text(svg(900, 270, b))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    d_arch()
    PLAIN = True
    for f in (d_problem, d_request, d_deploy, d_s1, d_partition, d_s4):
        f()
