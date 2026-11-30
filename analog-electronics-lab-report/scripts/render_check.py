# -*- coding: utf-8 -*-
"""
把生成的 docx 转成逐页 PNG，用于人工目检排版（分页、表格是否被切断、图片大小）。

用法:
    python render_check.py <报告.docx> [--outdir outdir] [--scale 1.35]

实现:
    Windows + Word: 通过 Word COM 导出 PDF -> pypdfium2 渲染 PNG
    非 Windows:     提示先用其他方式转 PDF，再用 --pdf 指定
依赖: pypdfium2 (pip install pypdfium2)；Word 需已安装
"""
import argparse
import os
import subprocess
import sys
import tempfile

PS = r"""
$ErrorActionPreference = 'Stop'
$w = New-Object -ComObject Word.Application
$w.Visible = $false
$doc = $w.Documents.Open('%(src)s')
$doc.ExportAsFixedFormat('%(pdf)s', 17)
$pages = $doc.ComputeStatistics(2)
$doc.Close($false)
$w.Quit()
Write-Output "PAGES=$pages"
"""


def docx_to_pdf(docx_path, pdf_path):
    ps = PS % {"src": docx_path.replace("'", "''"), "pdf": pdf_path.replace("'", "''")}
    fd, script = tempfile.mkstemp(suffix=".ps1")
    with os.fdopen(fd, "w", encoding="utf-8-sig") as f:   # BOM：让 PS 5.1 正确识别中文路径
        f.write(ps)
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                              "-File", script], capture_output=True)
        stdout = out.stdout.decode("mbcs", "replace")
        stderr = out.stderr.decode("mbcs", "replace")
        if not os.path.exists(pdf_path):
            raise RuntimeError("Word 导出失败: " + (stderr or stdout))
        return stdout.strip()
    finally:
        os.remove(script)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docx")
    ap.add_argument("--outdir")
    ap.add_argument("--pdf", help="已转换好的 PDF，直接渲染")
    ap.add_argument("--scale", type=float, default=1.35)
    a = ap.parse_args()

    try:
        import pypdfium2 as pdfium
    except ImportError:
        sys.exit("缺少 pypdfium2，请先执行: python -m pip install pypdfium2")

    outdir = os.path.abspath(a.outdir or os.path.splitext(a.docx)[0] + "_pages")
    os.makedirs(outdir, exist_ok=True)
    pdf = a.pdf
    if not pdf:
        pdf = os.path.join(outdir, "preview.pdf")
        print(docx_to_pdf(os.path.abspath(a.docx), pdf))

    doc = pdfium.PdfDocument(pdf)
    for i in range(len(doc)):
        p = os.path.join(outdir, "page%02d.png" % (i + 1))
        doc[i].render(scale=a.scale).to_pil().save(p)
        print(p)
    print("PAGES=%d" % len(doc))


if __name__ == "__main__":
    main()
