# -*- coding: utf-8 -*-
"""
按《模拟电子技术实验报告》学校模板生成 Word 报告。

用法:
    python build_report.py spec.json [--out 输出路径.docx]

spec.json 结构见 references/spec-format.md；示例见 assets/example-spec.json。

依赖: python-docx (pip install python-docx)
"""
import argparse
import json
import os
import re
import shutil
import sys

import docx
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# 模板中五个栏目对应的行号
SECTION_ROWS = {"aim": 0, "equipment": 1, "principle": 2, "data": 3, "summary": 4}


# ---------------------------------------------------------------- 基础工具
def set_run(r, size=12, bold=False, font="宋体"):
    r.font.size = Pt(size)
    r.bold = bold
    r.font.name = font
    rPr = r._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), font)
    rFonts.set(qn("w:ascii"), "Times New Roman")
    rFonts.set(qn("w:hAnsi"), "Times New Roman")
    return r


def add_rich(p, text, size=12, bold=False, font="宋体"):
    """写入文本，支持 _{下标} 与 ^{上标}，例如 A_{V} = U_{o}/U_{i}"""
    buf, i = "", 0
    while i < len(text):
        if text[i] in "_^" and i + 1 < len(text) and text[i + 1] == "{":
            j = text.index("}", i)
            if buf:
                set_run(p.add_run(buf), size, bold, font)
                buf = ""
            r = p.add_run(text[i + 2:j])
            set_run(r, size, bold, font)
            if text[i] == "_":
                r.font.subscript = True
            else:
                r.font.superscript = True
            i = j + 1
        else:
            buf += text[i]
            i += 1
    if buf:
        set_run(p.add_run(buf), size, bold, font)


def fmt(p, align=None, indent_chars=0, before=0, after=0, ls=1.5, size=12):
    pf = p.paragraph_format
    if align is not None:
        p.alignment = align
    pf.first_line_indent = Pt(size * indent_chars) if indent_chars else Pt(0)
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = ls
    return p


def clear_cell(cell):
    for p in list(cell.paragraphs)[1:]:
        p._element.getparent().remove(p._element)
    p0 = cell.paragraphs[0]
    for r in list(p0.runs):
        r._element.getparent().remove(r._element)
    return p0


def no_borders(tbl):
    tblPr = tbl._tbl.tblPr
    bd = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement("w:" + edge)
        e.set(qn("w:val"), "nil")
        bd.append(e)
    tblPr.append(bd)


def no_cell_margin(tbl):
    tblPr = tbl._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for edge in ("left", "right"):
        e = OxmlElement("w:" + edge)
        e.set(qn("w:w"), "0")
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    tblPr.append(mar)


def cant_split(tbl):
    for row in tbl.rows:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))


# ---------------------------------------------------------------- 块渲染
class Renderer:
    def __init__(self, base_dir):
        self.base_dir = base_dir

    def img_path(self, src):
        if os.path.isabs(src):
            return src
        return os.path.join(self.base_dir, src)

    def render(self, cell, blocks, default_size=12):
        for b in blocks or []:
            getattr(self, "_" + b["t"], self._p)(cell, b, default_size)

    # --- 基本块 ---
    def _p(self, cell, b, ds):
        size = b.get("size", ds)
        p = cell.add_paragraph()
        fmt(p, {"l": WD_ALIGN_PARAGRAPH.LEFT, "c": WD_ALIGN_PARAGRAPH.CENTER,
                "j": WD_ALIGN_PARAGRAPH.JUSTIFY}.get(b.get("align", "j")),
            b.get("indent", 2), b.get("before", 0), b.get("after", 0),
            b.get("ls", 1.5), size)
        add_rich(p, b["v"], size, b.get("bold", False), b.get("font", "宋体"))

    def _h(self, cell, b, ds):
        """小节标题：黑体加粗，无缩进"""
        p = cell.add_paragraph()
        fmt(p, WD_ALIGN_PARAGRAPH.LEFT, 0, b.get("before", 8), b.get("after", 4), 1.5, ds)
        add_rich(p, b["v"], b.get("size", ds), True, "黑体")

    def _f(self, cell, b, ds):
        """公式：居中、无缩进"""
        p = cell.add_paragraph()
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, 0, 2, 2, 1.5, ds)
        add_rich(p, b["v"], b.get("size", ds))

    def _cap(self, cell, b, ds):
        """图/表题注：居中 10.5pt 加粗"""
        p = cell.add_paragraph()
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, 0, b.get("before", 3), b.get("after", 6), 1.0, 10.5)
        add_rich(p, b["v"], 10.5, True)

    def _img(self, cell, b, ds):
        p = cell.add_paragraph()
        fmt(p, WD_ALIGN_PARAGRAPH.CENTER, 0, b.get("before", 4), b.get("after", 2), 1.0)
        p.add_run().add_picture(self.img_path(b["src"]), width=Cm(b.get("w", 10.6)))

    def _tbl(self, cell, b, ds):
        self.make_table(cell, b.get("title"), b["rows"], b.get("w"),
                        b.get("font", 10.5), b.get("header_rows", 1))

    def _group(self, cell, b, ds):
        """无边框、行不跨页的容器：用于'标题+图+图注'整体不被分页切开"""
        bt = cell.add_table(rows=1, cols=1)
        bt.alignment = WD_TABLE_ALIGNMENT.CENTER
        no_borders(bt)
        no_cell_margin(bt)
        cant_split(bt)
        inner = bt.cell(0, 0)
        inner.width = Cm(b.get("w", 13.2))
        p0 = inner.paragraphs[0]
        for r in list(p0.runs):
            r._element.getparent().remove(r._element)
        first = True
        for item in b["items"]:
            if first and item["t"] in ("h", "p"):
                # 复用首个空段落，避免容器顶部多一个空行
                fmt(p0, WD_ALIGN_PARAGRAPH.LEFT, 0, item.get("before", 4), 4, 1.5, ds)
                add_rich(p0, item["v"], ds, item["t"] == "h", "黑体" if item["t"] == "h" else "宋体")
                first = False
            else:
                self.render(inner, [item], ds)

    def make_table(self, cell, title, rows, widths, font=10.5, header_rows=1):
        nrow, ncol = len(rows), len(rows[0])
        if widths is None:
            widths = [13.4 / ncol] * ncol
        t = cell.add_table(rows=nrow + (1 if title else 0), cols=ncol)
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        off = 0
        if title:
            off = 1
            mc = t.cell(0, 0).merge(t.cell(0, ncol - 1))
            p = mc.paragraphs[0]
            fmt(p, WD_ALIGN_PARAGRAPH.CENTER, 0, 4, 2, 1.0, 10.5)
            add_rich(p, title, 10.5, True)
            tcPr = mc._tc.get_or_add_tcPr()
            bd = OxmlElement("w:tcBorders")
            for edge in ("top", "left", "bottom", "right"):
                e = OxmlElement("w:" + edge)
                e.set(qn("w:val"), "nil")
                bd.append(e)
            tcPr.append(bd)
        # 表头跨页重复
        t.rows[off]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                c = t.cell(i + off, j)
                c.width = Cm(widths[j])
                c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                p = c.paragraphs[0]
                for r in list(p.runs):
                    r._element.getparent().remove(r._element)
                fmt(p, WD_ALIGN_PARAGRAPH.CENTER, 0, 1, 1, 1.0, font)
                add_rich(p, str(val), font, i < header_rows)
        for j, w in enumerate(widths):
            t.columns[j].width = Cm(w)
        return t


# ---------------------------------------------------------------- 封面
COVER_PATTERNS = [
    # (label 正则, 生成该行的函数)
    ("实验名称", lambda v: "实验名称：%s" % v),
    ("班", lambda v: "班    级：%s" % v),
    ("学生姓名", "NAME_ID"),
    ("实验日期", "DATE_PLACE"),
    ("指导教师", lambda v: "指导教师：%s" % v),
]


def fill_cover(doc, cover):
    if not cover:
        return
    name = cover.get("学生姓名", "")
    sid = cover.get("学号", "")
    date = cover.get("实验日期", "")
    place = cover.get("地点", "")

    for p in doc.paragraphs:
        txt = p.text.strip()
        if not txt:
            continue
        new = None
        if txt.startswith("实验名称") and cover.get("实验名称"):
            new = "实验名称：%s" % cover["实验名称"]
        elif txt.startswith("班") and "级" in txt and cover.get("班级"):
            new = "班    级：%s" % cover["班级"]
        elif txt.startswith("学生姓名"):
            if name or sid:
                new = "学生姓名：%s    学号：%s" % (name, sid)
        elif txt.startswith("实验日期"):
            if date or place:
                new = "实验日期：%s    地点：%s实验室" % (date, place)
        elif txt.startswith("指导教师") and cover.get("指导教师"):
            new = "指导教师：%s" % cover["指导教师"]
        if new:
            for r in list(p.runs)[1:]:
                r._element.getparent().remove(r._element)
            r = p.runs[0]
            r.text = new
            set_run(r, 16, False, "楷体_GB2312")


# ---------------------------------------------------------------- 主流程
def build(spec_path):
    with open(spec_path, encoding="utf-8") as f:
        spec = json.load(f)
    base = os.path.dirname(os.path.abspath(spec_path))

    def resolve(p):
        return p if os.path.isabs(p) else os.path.join(base, p)

    template = resolve(spec["template"])
    out = resolve(spec["out"])
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    shutil.copyfile(template, out)

    doc = docx.Document(out)
    fill_cover(doc, spec.get("cover"))
    # 封面信息写入后统一刷新域/页码无影响，正文从第 2 页起

    t = doc.tables[0]
    t.autofit = False
    t.columns[0].width = Cm(1.5)
    t.columns[1].width = Cm(13.4)
    for row in t.rows:
        row.cells[0].width = Cm(1.5)
        row.cells[1].width = Cm(13.4)
        row.height = Cm(0.9)

    r = Renderer(base)
    for key, idx in SECTION_ROWS.items():
        blocks = spec.get("sections", {}).get(key)
        if not blocks:
            continue
        cell = t.cell(idx, 1)
        clear_cell(cell)
        r.render(cell, blocks, spec.get("font_size", 12))

    # 表标题与表体同页：表外标题段设置 keep_with_next（表内标题已并入表格首行）
    for p in doc.paragraphs:
        if re.match(r"^[表图]\s*\d", p.text.strip()):
            p.paragraph_format.keep_with_next = True

    doc.save(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--out")
    a = ap.parse_args()
    spec = os.path.abspath(a.spec)
    if a.out:
        with open(spec, encoding="utf-8") as f:
            s = json.load(f)
        s["out"] = os.path.abspath(a.out)
        spec2 = spec + ".tmp.json"
        with open(spec2, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
        spec = spec2
    out = build(spec)
    print("OK", out, os.path.getsize(out))


if __name__ == "__main__":
    sys.exit(main())
