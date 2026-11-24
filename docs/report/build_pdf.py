"""docs/REPORT.md → docs/REPORT.html → docs/REPORT.pdf
필요: python-markdown(`pip install markdown`), Google Chrome
사용: python3 docs/report/build_pdf.py"""
import pathlib, re, subprocess

import markdown

DOCS = pathlib.Path(__file__).resolve().parents[1]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = """
@page { size: A4; margin: 20mm 18mm 18mm 18mm; }
body { font-family: 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif; font-size: 10.5pt; line-height: 1.75; color: #222; }
h1 { font-size: 20pt; color: #1f3a68; margin: 70mm 0 4mm; }
h1 + p, h1 + p + p, h1 + p + p + p, h1 + p + p + p + p { margin: 1mm 0; font-size: 11pt; }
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


def main():
    src = (DOCS / "REPORT.md").read_text()
    body = markdown.markdown(src, extensions=["tables", "fenced_code"])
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


if __name__ == "__main__":
    main()
