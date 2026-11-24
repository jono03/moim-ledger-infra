"""docs/REPORT.md → docs/REPORT.html → docs/REPORT.pdf
필요: python-markdown, pypdf(`pip install markdown pypdf`), Google Chrome
사용: python3 docs/report/build_pdf.py
표지는 학교 레포트 양식(로고, 제목, 과목 정보, 목차, 파란 테두리)을 따른다."""
import html as htmllib, pathlib, re, subprocess, tempfile

import markdown
from pypdf import PdfReader, PdfWriter

DOCS = pathlib.Path(__file__).resolve().parents[1]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = """
@page { size: A4; margin: 20mm 18mm 18mm 18mm; }
body { font-family: 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif; font-size: 10.5pt; line-height: 1.75; color: #222; }
.cover { padding: 8mm 6mm 0; }
.cover .logo { display: block; width: 110mm; margin: 0 auto 6mm; }
.cover .title { text-align: center; font-size: 14.5pt; font-weight: 700; line-height: 1.5; margin: 0 0 4mm; padding-bottom: 5mm; border-bottom: 1.5pt solid #00529C; }
.cover .info { font-size: 12pt; margin: 4mm 0; }
.cover .rule { border-bottom: 1.5pt solid #00529C; margin: 5mm 0 4mm; }
.cover .toc-title { font-size: 20pt; margin: 0 0 2mm; line-height: 1.3; }
.cover ol { list-style: none; padding: 0; margin: 0; }
.cover li { font-size: 9.5pt; margin: 0.4mm 0; line-height: 1.5; }
h2 { font-size: 15pt; color: #1f3a68; border-bottom: 1.2px solid #1f3a68; padding-bottom: 3px; margin: 9mm 0 4mm; }
h3 { font-size: 12pt; color: #2b5797; margin: 6mm 0 2mm; break-after: avoid; page-break-after: avoid; }
h2 { break-after: avoid; page-break-after: avoid; }
p { margin: 2mm 0; }
strong { color: #2b5797; }
img { display: block; max-width: 100%; margin: 4mm auto 1mm; }
img.shot { max-width: 68%; }
img.cap-img { max-width: 88%; max-height: 225mm; }
p.cap { font-size: 9pt; color: #555; margin: 0 0 4mm; text-align: center; }
p.tcap { font-size: 9pt; color: #555; margin: 4mm 0 1mm; }
table { border-collapse: collapse; width: 100%; font-size: 9pt; line-height: 1.5; margin: 1mm 0 4mm; }
tr { page-break-inside: avoid; }
thead { display: table-header-group; }
th { background: #1f3a68; color: white; font-weight: 600; text-align: left; padding: 4px 6px; }
td { border-bottom: 1px solid #d6d6d6; padding: 4px 6px; vertical-align: top; }
code { font-family: Menlo, monospace; font-size: 8.8pt; background: #f2f4f7; padding: 0 2px; }
pre { background: #f5f6f8; border: 1px solid #dde1e6; padding: 3mm; font-size: 8.5pt; line-height: 1.45; page-break-inside: avoid; }
pre code { background: none; padding: 0; }
blockquote { border-left: 3px solid #c9302c; background: #fdf3f2; margin: 3mm 0; padding: 2mm 4mm; color: #8a1f1c; font-size: 9.5pt; }
ul, ol { margin: 1mm 0 2mm; padding-left: 6mm; }
li { margin: 0.6mm 0; }
.page-break { page-break-after: always; }
img + p.cap, p.tcap + table { page-break-before: avoid; }
"""


BORDER = """<!doctype html><html><head><meta charset='utf-8'><style>
@page { size: A4; margin: 0; } html, body { margin: 0; }
div { position: absolute; top: 8.47mm; left: 8.47mm; right: 8.47mm; bottom: 8.47mm; border: 4.5pt solid #00529C; }
</style></head><body><div></div></body></html>"""


def cover_html(md):
    """REPORT.md 맨 앞(첫 쪽 나눔 전)의 제목·정보·목차를 양식 표지로 바꾼다"""
    lines = [l.strip() for l in md.splitlines() if l.strip()]
    title = lines[0].lstrip("# ").strip()
    toc_at = lines.index("## 목차")
    toc = [re.sub(r"^\d+\.\s*", "", l) for l in lines[toc_at + 1:] if re.match(r"^\d+\.", l)]
    e = htmllib.escape
    out = ["<section class='cover'>", "<img class='logo' src='report/img/dku_logo.png' alt='단국대학교'>",
           f"<p class='title'>인프라 설계 및 구축 기말 과제<br>{e(title)}</p>"]
    out += [f"<p class='info'>{e(l)}</p>" for l in lines[1:toc_at]]
    out += ["<div class='rule'></div>", "<p class='toc-title'>목차</p>", "<ol>"]
    out += [f"<li>{i}. {e(t)}</li>" for i, t in enumerate(toc, 1)]
    out += ["</ol>", "</section>"]
    return "\n".join(out)


def stamp_cover_border(pdf):
    """표지(첫 쪽)에만 양식과 같은 파란 테두리(쪽 가장자리에서 24pt, 4.5pt)를 얹는다"""
    with tempfile.TemporaryDirectory() as tmp:
        bh = pathlib.Path(tmp) / "border.html"
        bh.write_text(BORDER)
        bp = pathlib.Path(tmp) / "border.pdf"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={bp}", bh.as_uri()], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        w = PdfWriter(clone_from=PdfReader(pdf))
        w.pages[0].merge_page(PdfReader(bp).pages[0], over=True)
        for page in w.pages:
            page.compress_content_streams()
        w.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
        w.write(pdf)


def main():
    src = (DOCS / "REPORT.md").read_text()
    head, rest = src.split('<div class="page-break"></div>', 1)
    body = cover_html(head) + '<div class="page-break"></div>' + markdown.markdown(rest, extensions=["tables", "fenced_code"])
    # 그림·표 설명 줄에 모양을 준다
    body = re.sub(r"<p>(그림 \d+:.*?)</p>", r'<p class="cap">\1</p>', body)
    body = re.sub(r"<p>(표 \d+:.*?)</p>", r'<p class="tcap">\1</p>', body)
    body = re.sub(r"<p>(C\d\d:.*?)</p>", r'<p class="cap">\1</p>', body)
    body = re.sub(r'<img alt="(C\d\d)" src="', r'<img class="cap-img" alt="\1" src="', body)
    # 화면 캡처(c*, s*)는 본문 그림보다 작게
    body = re.sub(r'<img alt="([^"]*)" src="(report/img/[cs]\d[^"]*)"', r'<img class="shot" alt="\1" src="\2"', body)
    html = f"<!doctype html><html lang='ko'><head><meta charset='utf-8'><title>모임장부 최종 보고서</title><style>{CSS}</style></head><body>{body}</body></html>"
    out_html = DOCS / "REPORT.html"
    out_html.write_text(html)
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={DOCS / 'REPORT.pdf'}", out_html.as_uri()],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    stamp_cover_border(DOCS / "REPORT.pdf")


if __name__ == "__main__":
    main()
