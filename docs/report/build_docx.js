// docs/REPORT.md → docs/REPORT.docx
// 필요: node, npm 패키지 docx(9.x), Google Chrome(SVG 그림을 PNG로 바꿀 때)
// 사용: NODE_PATH=<docx 설치 폴더>/node_modules node docs/report/build_docx.js
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, ImageRun, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, PageBreak, LevelFormat, Footer, PageNumber,
  PageBorderDisplay, PageBorderOffsetFrom, PageBorderZOrder,
} = require("docx");

const DOCS = path.resolve(__dirname, "..");
const PNG = path.join(__dirname, "png");
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FONT = "Malgun Gothic";
const NAVY = "1F3A68", BLUE = "2B5797";
const CONTENT_W = 9026; // A4 폭 11906 - 여백 1440*2 (DXA)

function pngFor(rel) {
  const src = path.join(DOCS, rel);
  if (!src.endsWith(".svg")) return src;
  fs.mkdirSync(PNG, { recursive: true });
  const out = path.join(PNG, path.basename(src, ".svg") + ".png");
  const svg = fs.readFileSync(src, "utf8");
  const [, w, h] = svg.match(/width='(\d+)' height='(\d+)'/);
  execFileSync(CHROME, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
    `--window-size=${w},${h}`, `--screenshot=${out}`, "file://" + src], { stdio: "ignore" });
  return out;
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return [b.readUInt32BE(16), b.readUInt32BE(20)];
}

// **굵게**, `코드`를 TextRun으로
function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const s = m[0];
    if (s.startsWith("**")) out.push(new TextRun({ text: s.slice(2, -2), bold: true, color: BLUE, ...base }));
    else out.push(new TextRun({ text: s.slice(1, -1), font: "Consolas", size: 19, shading: { type: ShadingType.CLEAR, fill: "F2F4F7" }, ...base }));
    last = m.index + s.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

function table(rows) {
  const n = rows[0].length;
  const widths = Array(n).fill(Math.floor(CONTENT_W / n));
  widths[n - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: "D6D6D6" };
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA },
    columnWidths: widths,
    rows: rows.map((r, i) => new TableRow({
      tableHeader: i === 0,
      cantSplit: true,
      children: r.map((c, j) => new TableCell({
        width: { size: widths[j], type: WidthType.DXA },
        shading: i === 0 ? { type: ShadingType.CLEAR, fill: NAVY } : undefined,
        borders: { top: border, bottom: border, left: border, right: border },
        margins: { top: 60, bottom: 60, left: 90, right: 90 },
        children: [new Paragraph({ spacing: { after: 0, line: 276 },
          children: runs(c, i === 0 ? { bold: true, color: "FFFFFF", size: 18 } : { size: 18 }) })],
      })),
    })),
  });
}

// 표지: 학교 레포트 양식(로고, 제목, 과목 정보, 목차, 파란 테두리)
const SCHOOL_BLUE = "00529C";
function coverParas(lines) {
  const ls = lines.map(l => l.trim()).filter(Boolean);
  const title = ls[0].replace(/^#\s*/, "");
  const tocAt = ls.indexOf("## 목차");
  const toc = ls.slice(tocAt + 1).filter(l => /^\d+\./.test(l));
  const rule = { bottom: { style: BorderStyle.SINGLE, size: 12, color: SCHOOL_BLUE, space: 8 } };
  const logo = path.join(__dirname, "img", "dku_logo.png");
  const [lw, lh] = pngSize(logo);
  const out = [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 },
      children: [new ImageRun({ type: "png", data: fs.readFileSync(logo), transformation: { width: 420, height: Math.round(lh * 420 / lw) } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 0, line: 312 }, children: [new TextRun({ text: "인프라 설계 및 구축 기말 과제", bold: true, size: 29 })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240, line: 312 }, border: rule, children: [new TextRun({ text: title, bold: true, size: 29 })] }),
  ];
  ls.slice(1, tocAt).forEach(l => out.push(new Paragraph({ spacing: { before: 120, after: 180 }, children: [new TextRun({ text: l, size: 26 })] })));
  out.push(new Paragraph({ border: rule, spacing: { after: 240 }, children: [] }));
  out.push(new Paragraph({ spacing: { after: 120 }, children: [new TextRun({ text: "목차", size: 40 })] }));
  toc.forEach(l => out.push(new Paragraph({ spacing: { after: 40 }, children: [new TextRun({ text: l, size: 19 })] })));
  return out;
}

function build() {
  const all = fs.readFileSync(path.join(DOCS, "REPORT.md"), "utf8").split("\n");
  const firstBreak = all.findIndex(l => l.includes('class="page-break"'));
  COVER = coverParas(all.slice(0, firstBreak));
  const lines = all.slice(firstBreak + 1);
  const body = [];
  let i = 0, cover = false, breakNext = false;
  const para = (children, opts = {}) => body.push(new Paragraph({ children, spacing: { after: 120, line: 360 }, ...opts }));
  while (i < lines.length) {
    let l = lines[i];
    if (l.startsWith("<!--")) { while (!lines[i].includes("-->")) i++; i++; continue; }
    if (l.trim() === "") { i++; continue; }
    if (l.includes('class="page-break"')) { breakNext = true; i++; continue; }
    if (l.startsWith("# ")) {
      body.push(new Paragraph({ spacing: { before: 3600, after: 360 }, children: [new TextRun({ text: l.slice(2), bold: true, size: 40, color: NAVY })] }));
      i++; continue;
    }
    if (l.startsWith("## ")) {
      cover = false;
      body.push(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: breakNext, children: [new TextRun(l.slice(3))] }));
      breakNext = false;
      i++; continue;
    }
    if (l.startsWith("### ")) { body.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(l.slice(4))] })); i++; continue; }
    const img = l.match(/^!\[[^\]]*\]\(([^)]+)\)/);
    if (img) {
      const file = pngFor(img[1]);
      const [w, h] = pngSize(file);
      const shot = /\/[cs]\d/.test(img[1]);
      const maxW = shot ? 420 : 600, maxH = shot ? 520 : 760;
      let dw = maxW, dh = Math.round(h * maxW / w);
      if (dh > maxH) { dh = maxH; dw = Math.round(w * maxH / h); }
      body.push(new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 },
        children: [new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width: dw, height: dh } })] }));
      i++; continue;
    }
    if (/^(그림 \d+|표 \d+|C\d\d):/.test(l)) {
      const fig = l.startsWith("그림") || /^C\d\d:/.test(l);
      body.push(new Paragraph({ alignment: fig ? AlignmentType.CENTER : AlignmentType.LEFT, keepNext: !fig,
        spacing: { before: fig ? 0 : 160, after: fig ? 200 : 60 }, children: runs(l, { size: 18, color: "555555" }) }));
      i++; continue;
    }
    if (l.startsWith("|")) {
      const rows = [];
      while (i < lines.length && lines[i].startsWith("|")) {
        if (!/^\|[-| ]+\|$/.test(lines[i])) rows.push(lines[i].slice(1, -1).split("|").map(s => s.trim()));
        i++;
      }
      body.push(table(rows));
      body.push(new Paragraph({ spacing: { after: 80 }, children: [] }));
      continue;
    }
    if (l.startsWith("```")) {
      i++;
      while (i < lines.length && !lines[i].startsWith("```")) {
        body.push(new Paragraph({ spacing: { after: 0, line: 260 }, shading: { type: ShadingType.CLEAR, fill: "F5F6F8" }, keepNext: true,
          children: [new TextRun({ text: lines[i] || " ", font: "Consolas", size: 17 })] }));
        i++;
      }
      body.push(new Paragraph({ spacing: { after: 120 }, children: [] }));
      i++; continue;
    }
    if (l.startsWith("> ")) {
      para(runs(l.slice(2), { color: "8A1F1C", size: 19 }), { shading: { type: ShadingType.CLEAR, fill: "FDF3F2" },
        border: { left: { style: BorderStyle.SINGLE, size: 18, color: "C9302C", space: 6 } } });
      i++; continue;
    }
    if (/^- /.test(l) || /^\d+\. /.test(l)) {
      const ordered = /^\d+\. /.test(l);
      if (cover && ordered) { para(runs(l), { spacing: { after: 40 } }); i++; continue; }
      para(runs(l.replace(/^(- |\d+\. )/, "")), { numbering: { reference: ordered ? "num" : "bul", level: 0 }, spacing: { after: 60, line: 340 } });
      i++; continue;
    }
    para(runs(l), cover ? { spacing: { after: 80 } } : {});
    i++;
  }
  return body;
}

let COVER = [];
const BODY = build();
const doc = new Document({
  styles: {
    default: { document: { run: { font: { ascii: FONT, eastAsia: FONT, hAnsi: FONT }, size: 21 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: { ascii: FONT, eastAsia: FONT, hAnsi: FONT }, size: 30, bold: true, color: NAVY },
        paragraph: { spacing: { before: 360, after: 180 }, keepNext: true, outlineLevel: 0,
          border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: NAVY, space: 4 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: { ascii: FONT, eastAsia: FONT, hAnsi: FONT }, size: 24, bold: true, color: BLUE },
        paragraph: { spacing: { before: 240, after: 100 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: [
    { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 400, hanging: 260 } } } }] },
    { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 400, hanging: 300 } } } }] },
  ] },
  sections: [{
    properties: { titlePage: true, page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, bottom: 1300, left: 1440, right: 1440 },
      // 표지(첫 쪽)에만 학교 양식의 파란 테두리
      borders: { pageBorders: { display: PageBorderDisplay.FIRST_PAGE, offsetFrom: PageBorderOffsetFrom.PAGE, zOrder: PageBorderZOrder.FRONT },
        pageBorderTop: { style: BorderStyle.SINGLE, size: 36, color: SCHOOL_BLUE, space: 24 },
        pageBorderBottom: { style: BorderStyle.SINGLE, size: 36, color: SCHOOL_BLUE, space: 24 },
        pageBorderLeft: { style: BorderStyle.SINGLE, size: 36, color: SCHOOL_BLUE, space: 24 },
        pageBorderRight: { style: BorderStyle.SINGLE, size: 36, color: SCHOOL_BLUE, space: 24 } } } },
    footers: { first: new Footer({ children: [new Paragraph({ children: [] })] }),
      default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "888888" })] })] }) },
    children: [...COVER, new Paragraph({ children: [new PageBreak()] }), ...BODY],
  }],
});

Packer.toBuffer(doc).then(buf => fs.writeFileSync(path.join(DOCS, "REPORT.docx"), buf));
