"""보고서 그래프를 증거 파일에서 다시 그린다. 외부 라이브러리 없이 SVG로 쓴다.
사용: python3 docs/report/make_charts.py   →  docs/report/img/g*.svg"""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/report/img"
FONT = "font-family='Apple SD Gothic Neo, Malgun Gothic, sans-serif'"
OK, BAD, GRID, INK, SUB = "#7f9cc4", "#d9534f", "#e4e4e4", "#222", "#666"


def svg(w, h, body):
    return f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}' width='{w}' height='{h}' {FONT}><rect width='{w}' height='{h}' fill='white'/>{body}</svg>"


def text(x, y, s, size=13, anchor="start", color=INK, weight=400):
    return f"<text x='{x}' y='{y}' font-size='{size}' text-anchor='{anchor}' fill='{color}' font-weight='{weight}'>{s}</text>"


def s1_bins(run, lo=-30, hi=150, step=5):
    t0 = float((ROOT / f"scenarios/s1/{run}/t_fail").read_text())
    n = (hi - lo) // step
    bins = [[0, 0] for _ in range(n)]
    for line in (ROOT / f"scenarios/s1/{run}/k6.log").open():
        m = re.search(r'msg="R (\d+) (read|write) (\d+) ', line)
        if not m:
            continue
        t = int(m.group(1)) / 1000 - t0
        if lo <= t < hi:
            bins[int((t - lo) // step)][0 if m.group(3) == "200" else 1] += 1
    return bins


def chart_s1():
    """S1 개선 전·후 5초마다 성공·실패 요청 수. 표시선은 timeline.txt의 시각"""
    W, H, L, R = 760, 520, 60, 20
    panels = [
        ("final-before1", "개선 전: 사람이 알림을 보고 런북으로 db2 승격",
         [(0, "장애 0초", 0, "start"), (82, "알림 확인 82초", 1, "end"), (85, "승격 85초", 0, "start"), (99, "쓰기 재개 99초", 2, "start")]),
        ("final-after", "개선 후: Patroni가 db2를 스스로 승격",
         [(0, "장애 0초", 0, "start"), (28, "승격·쓰기 재개 28초", 2, "end"), (45, "알림 45초", 0, "start")]),
    ]
    body, ph, top = [], 175, 40
    xs = lambda t: L + (t + 30) / 180 * (W - L - R)
    for i, (run, title, marks) in enumerate(panels):
        y0 = top + i * (ph + 55)
        body.append(text(L, y0 - 12, title, 14, weight=600))
        bins = s1_bins(run)
        ymax = 130
        for v in (0, 50, 100):
            y = y0 + ph - v / ymax * ph
            body.append(f"<line x1='{L}' y1='{y}' x2='{W - R}' y2='{y}' stroke='{GRID}'/>")
            body.append(text(L - 8, y + 4, v, 11, "end", SUB))
        bw = (W - L - R) / len(bins)
        for k, (ok, bad) in enumerate(bins):
            x = L + k * bw + 1
            hok, hbad = ok / ymax * ph, bad / ymax * ph
            body.append(f"<rect x='{x}' y='{y0 + ph - hok}' width='{bw - 2}' height='{hok}' fill='{OK}'/>")
            body.append(f"<rect x='{x}' y='{y0 + ph - hok - hbad}' width='{bw - 2}' height='{hbad}' fill='{BAD}'/>")
        for t, label, row, anchor in marks:
            x = xs(t)
            body.append(f"<line x1='{x}' y1='{y0 - 2}' x2='{x}' y2='{y0 + ph}' stroke='{INK}' stroke-dasharray='4 3'/>")
            body.append(text(x + (4 if anchor == "start" else -4), y0 + 12 + row * 15, label, 11, anchor))
        for t in range(-30, 151, 30):
            body.append(text(xs(t), y0 + ph + 16, f"{t}", 11, "middle", SUB))
    body.append(text(L, H - 14, "가로: 장애 주입 후 경과 시간(초). 막대 하나 = 5초 동안 보낸 요청", 11, "start", SUB))
    body.append(text(16, top + ph / 2, "요청 수", 11, "middle", SUB).replace("<text", f"<text transform='rotate(-90 16 {top + ph / 2})'"))
    lx = W - 210
    body.append(f"<rect x='{lx}' y='{H - 14 - 9}' width='12' height='10' fill='{OK}'/>" + text(lx + 16, H - 14, "성공(200)", 11))
    body.append(f"<rect x='{lx + 90}' y='{H - 14 - 9}' width='12' height='10' fill='{BAD}'/>" + text(lx + 106, H - 14, "실패(시간 초과, 502)", 11))
    (OUT / "g1_s1_requests.svg").write_text(svg(W, H, "".join(body)))


def bars(name, title, groups, series, colors, ymax, ticks, unit, note=""):
    """묶음 막대. groups=[(이름, [값...])], 값이 문자열이면 막대 대신 글자"""
    W, H, L, R, T, B = 760, 330, 70, 20, 50, 70
    ph = H - T - B
    body = [text(L, 24, title, 14, weight=600)]
    for v in ticks:
        y = T + ph - v / ymax * ph
        body.append(f"<line x1='{L}' y1='{y}' x2='{W - R}' y2='{y}' stroke='{GRID}'/>")
        body.append(text(L - 8, y + 4, f"{v:,}{unit}", 11, "end", SUB))
    gw = (W - L - R) / len(groups)
    bw = min(46, (gw - 30) / len(series))
    for g, (gname, vals) in enumerate(groups):
        gx = L + g * gw + (gw - bw * len(series)) / 2
        for s, v in enumerate(vals):
            x = gx + s * bw
            if isinstance(v, str):
                body.append(text(x + bw / 2, T + ph - 6, v, 11, "middle", BAD))
                continue
            h = min(v, ymax) / ymax * ph
            body.append(f"<rect x='{x + 2}' y='{T + ph - h}' width='{bw - 4}' height='{h}' fill='{colors[s]}'/>")
            body.append(text(x + bw / 2, T + ph - h - 5, f"{v:,}", 11, "middle"))
        body.append(text(L + g * gw + gw / 2, T + ph + 18, gname, 12, "middle"))
    lx = L
    for s, sname in enumerate(series):
        body.append(f"<rect x='{lx}' y='{H - 30}' width='12' height='10' fill='{colors[s]}'/>" + text(lx + 16, H - 21, sname, 11))
        lx += 16 + len(sname) * 12 + 20
    if note:
        body.append(text(W - R, H - 21, note, 11, "end", SUB))
    (OUT / name).write_text(svg(W, H, "".join(body)))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    chart_s1()
    # evidence/load/summary.md 결과 (final-cap: 앱 2대·작업자 1)
    bars("g2_load_steps.svg", "부하 단계별 p95 응답 시간 (앱 2대, 작업자 1개)",
         [("20건/초", [67, 73]), ("50건/초", [64, 80]), ("100건/초 (피크 목표)", [87, 89]), ("200건/초", [4995, 5000])],
         ["읽기 p95", "쓰기 p95"], ["#4a6fa5", "#a9bfdc"], 5000, [0, 1000, 2000, 3000, 4000, 5000], "ms",
         "200건/초: 실패 35%, 5초 시간 초과 3,170건")
    # scale-app2 / scale-app3 / scale-app2-w2
    bars("g3_scale.svg", "200건/초에서 구성별 p95 응답 시간",
         [("앱 2대 × 작업자 1", [3234, 3864]), ("앱 3대 × 작업자 1", [248, 696]), ("앱 2대 × 작업자 2", [135, 143])],
         ["읽기 p95", "쓰기 p95"], ["#4a6fa5", "#a9bfdc"], 4000, [0, 1000, 2000, 3000, 4000], "ms",
         "300건/초 실패율: 91% / 64% / 38%")


if __name__ == "__main__":
    main()
