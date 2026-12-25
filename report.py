"""Template routing, editable Word output and optional PDF conversion."""

import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph
from runner import decode, run, transcript

FIELDS = {
    "title": "实验名称",
    "name": "姓名",
    "student_id": "学号",
    "task": "实验要求",
    "solution": "题目解答",
    "walkthrough": "样例推演",
    "flow": "程序流程",
    "code": "源代码",
    "results": "运行结果",
    "analysis": "结果分析",
    "reflection": "实验心得",
}
ALIASES = {
    "实验内容": "task",
    "题目要求": "task",
    "实验题目": "title",
    "实验原理": "solution",
    "算法设计": "solution",
    "解题思路": "solution",
    "实验代码": "code",
    "程序代码": "code",
    "实验结果": "results",
    "测试结果": "results",
    "实验结果分析": "analysis",
    "实验总结": "reflection",
    "流程图": "flow",
    "程序流程图": "flow",
}
ALIASES.update({v: k for k, v in FIELDS.items()})
MARK = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


def clean(s):
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "�", s)


def paragraphs(container):
    yield from container.paragraphs
    for table in container.tables:
        seen = set()
        for row in table.rows:
            for cell in row.cells:
                if cell._tc not in seen:
                    seen.add(cell._tc)
                    yield from paragraphs(cell)


def read_task(path):
    path = Path(path)
    if path.suffix.lower() == ".docx":
        return "\n".join(p.text for p in paragraphs(Document(path)) if p.text.strip())
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        text = "\n".join(p.extract_text() or "" for p in PdfReader(path).pages)
        if not text.strip():
            raise ValueError("未提取到文字，请先对扫描件做 OCR")
        return text
    return decode(path.read_bytes())


def route(doc):
    found = {}
    for p in paragraphs(doc):
        for key in MARK.findall(p.text):
            if key not in FIELDS:
                raise ValueError("未知占位符 " + key)
            found.setdefault(key, []).append((p, True))
    marked = set(found)
    for p in paragraphs(doc):
        label = re.sub(
            r"^\s*(?:[（(]?[一二三四五六七八九十0-9]+[）).、．]\s*)?", "", p.text
        ).strip(" ：:\t")
        key = ALIASES.get(label)
        if key and key not in marked and key not in found:
            found[key] = [(p, False)]
    return found


def inspect_template(path):
    mapped = route(Document(path))
    return (
        "已匹配  "
        + ("、".join(FIELDS[k] for k in mapped) or "无")
        + "\n追加到文末  "
        + "、".join(
            v
            for k, v in FIELDS.items()
            if k not in mapped and k not in ("name", "student_id")
        )
    )


def font(r, size=11, mono=False, bold=False, color="20364B"):
    r.font.name = "Consolas" if mono else "Calibri"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    r.font.size = Pt(size)
    r.bold = bold
    r.font.color.rgb = RGBColor.from_string(color)
    return r


def after(p):
    el = OxmlElement("w:p")
    p._p.addnext(el)
    return Paragraph(el, p._parent)


def flow(p, steps):
    for i, step in enumerate(steps):
        if i:
            p = after(p)
            font(p.add_run("↓"), 10, color="207268")
            p.alignment = 1
            p = after(p)
        p.alignment = 1
        p.paragraph_format.space_after = Pt(0)
        shade = OxmlElement("w:shd")
        shade.set(qn("w:fill"), "E4F3F0")
        p._p.get_or_add_pPr().append(shade)
        font(p.add_run(clean(step)), 10, bold=True, color="135B57")


def compose(config, record, out, pics):
    template = config.get("template")
    doc = Document(template) if template else Document()
    if not template:
        s = doc.sections[0]
        s.page_width = Cm(21)
        s.page_height = Cm(29.7)
        s.left_margin = s.right_margin = Cm(2.3)
        s.top_margin = s.bottom_margin = Cm(2)
        style = doc.styles["Title"]._element.get_or_add_pPr()
        for border in style.xpath("./w:pBdr"):
            style.remove(border)
        font(
            s.header.paragraphs[0].add_run("REPORT MASTER     /     实验记录"),
            9,
            bold=True,
            color="14766B",
        )
        foot = s.footer.paragraphs[0]
        font(
            foot.add_run(
                record["source"]
                + "     /     SHA-256  "
                + record["sha256"][:12]
                + "     ·     "
            ),
            9,
        )
        field = OxmlElement("w:fldSimple")
        field.set(qn("w:instr"), "PAGE")
        foot._p.append(field)
        font(
            doc.add_paragraph(style="Title").add_run(clean(config["title"])),
            21,
            bold=True,
            color="000000",
        )
        font(
            doc.add_paragraph().add_run("姓名  {{name}}          学号  {{student_id}}"),
            10,
        )
    mapped = route(doc)
    results = record["results"]
    passed = sum(r["status"] == "通过" for r in results)
    summary = f"共 {len(results)} 组，{passed} 组通过。" + "  ".join(
        f"#{i} {r['status']}（{r['ms']} ms）" for i, r in enumerate(results, 1)
    )
    if passed < len(results):
        summary += " 请核对未校验项或失败用例的输入、期望值与实际输出。"
    else:
        summary += " 这些用例的实际输出均与期望相符，仅覆盖本次输入。"
    values = {k: config.get(k, "") for k in FIELDS}
    values.update(
        code=record["code"],
        results=summary,
        analysis=summary + "\n" + values["analysis"],
    )
    for k in ("solution", "walkthrough", "reflection", "task"):
        if not values[k].strip():
            values[k] = "［待补充·" + FIELDS[k] + "］"
    if not values["flow"].strip():
        values["flow"] = "［待补充·程序流程］"
    for k in ("name", "student_id"):
        values[k] = values[k] or "____________"
    for key, label in FIELDS.items():
        if key not in mapped:
            if key in ("name", "student_id") or (key == "title" and not template):
                continue
            h = doc.add_paragraph(
                style="Heading 1" if "Heading 1" in doc.styles else None
            )
            h.paragraph_format.keep_with_next = True
            h.paragraph_format.space_before = Pt(7)
            h.paragraph_format.space_after = Pt(4)
            font(h.add_run(label), 14, bold=True, color="13695F")
            mapped[key] = [(doc.add_paragraph(), False)]
    processed = set()
    for key, items in mapped.items():
        for p, marked in items:
            if marked:
                if p._p in processed:
                    continue
                processed.add(p._p)
                keys = MARK.findall(p.text)
                if len(keys) > 1 and any(
                    x in ("code", "flow", "results") for x in keys
                ):
                    raise ValueError("code、flow、results 请各使用独立段落")
                text = MARK.sub(lambda m: values[m[1]], p.text)
                if key not in ("code", "flow", "results"):
                    if any(r._r.xpath(".//w:drawing") for r in p.runs):
                        raise ValueError("请把图片与占位符分段放置")
                    if p.runs:
                        p.runs[0].text = clean(text)
                        for r in p.runs[1:]:
                            r.text = ""
                    else:
                        p.add_run(clean(text))
                    continue
                if not MARK.fullmatch(p.text.strip()):
                    raise ValueError(key + " 必须独占段落")
                p.clear()
            elif p.text:
                if key in ("name", "student_id", "title"):
                    font(p.add_run("  " + clean(values[key])))
                    continue
                p = after(p)
            if key == "flow":
                flow(p, [s for s in values[key].splitlines() if s.strip()])
                continue
            if key == "results":
                for i, r in enumerate(results, 1):
                    if i > 1:
                        p = after(p)
                    if i in pics:
                        width = 13.8
                        if hasattr(p._parent, "width") and p._parent.width:
                            width = min(width, max(1, p._parent.width.cm - 0.6))
                        p.add_run().add_picture(str(pics[i]), width=Cm(width))
                    else:
                        font(p.add_run(clean(transcript(i, r)[:4000])), 9, True)
                    p.paragraph_format.space_after = Pt(6)
                continue
            mono = key == "code"
            font(p.add_run(clean(values[key].strip())), 9 if mono else 11, mono)
            p.paragraph_format.line_spacing = 1.08 if mono else 1.35
    doc.save(out / "report.docx")


def pdf_export(out):
    source = out / "report.docx"
    target = out / "report.pdf"
    office = shutil.which("soffice")
    if office:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [
                    office,
                    "-env:UserInstallation=" + Path(tmp).as_uri(),
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(out),
                    str(source),
                ],
                check=True,
                timeout=90,
                capture_output=True,
            )
    elif sys.platform == "win32":
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        try:
            word = win32com.client.DispatchEx("Word.Application")
            try:
                word.Visible = False
                word.DisplayAlerts = 0
                word.AutomationSecurity = 3
                d = word.Documents.Open(
                    str(source),
                    ReadOnly=True,
                    AddToRecentFiles=False,
                    ConfirmConversions=False,
                )
                try:
                    d.ExportAsFixedFormat(str(target), 17)
                finally:
                    d.Close(False)
            finally:
                word.Quit()
        finally:
            pythoncom.CoUninitialize()
    else:
        raise RuntimeError("请安装 LibreOffice 并将 soffice 加入 PATH")
    if not target.exists() or target.stat().st_size < 100:
        raise RuntimeError("PDF 未生成")


def generate(config, notify=print, capture=None):
    if config.get("template"):
        inspect_template(config["template"])
    record = run(config["source"], config["cases"], notify, config.get("timeout", 5))
    out = Path(config["output"]).resolve() / datetime.now().strftime(
        "Report-%Y%m%d-%H%M%S-%f"
    )
    out.mkdir(parents=True)
    notify("归档运行记录 " + str(out))
    (out / "evidence.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2), encoding="utf8"
    )
    pics = {}
    for i, r in enumerate(record["results"], 1):
        text = transcript(i, r)
        (out / f"case-{i:02}.txt").write_text(text, encoding="utf8")
        if capture:
            path = out / f"case-{i:02}.png"
            if capture(text, path):
                pics[i] = path
    notify("排版 Word 文档")
    compose(config, record, out, pics)
    if config.get("pdf"):
        notify("导出 PDF")
        try:
            pdf_export(out)
        except Exception as e:
            (out / "PDF-error.txt").write_text(str(e), encoding="utf8")
            notify("PDF 导出失败，Word 已保留。" + str(e))
    todo = [
        FIELDS[k]
        for k in ("task", "solution", "walkthrough", "flow", "reflection")
        if not config.get(k, "").strip()
    ]
    report = ["# 交付前检查", "", "源码 SHA-256  " + record["sha256"], ""]
    for i, r in enumerate(record["results"], 1):
        report.append(
            f"- [{'x' if r['status'] == '通过' else ' '}] 用例 {i} · {r['status']} · "
            + ("日志窗口截图" if i in pics else "文本记录")
        )
    report.extend("- [ ] 补充" + k for k in todo)
    report += ["- [ ] 复核题目、样例推演和代码一致性", "- [ ] 检查身份信息与分页"]
    if config.get("pdf"):
        report.append(
            "- [" + ("x" if (out / "report.pdf").exists() else " ") + "] PDF 导出"
        )
    (out / "review.md").write_text("\n".join(report), encoding="utf8")
    if todo:
        notify("待补充：" + "、".join(todo))
    return out
