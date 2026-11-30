# -*- coding: utf-8 -*-
"""
从实验指导书 PDF 中提取文本与插图，供撰写报告时引用。

用法:
    python extract_guide.py <指导书.pdf> <输出目录> [--images]

输出:
    <输出目录>/guide.md           按页分隔的正文（===== PAGE n =====）
    <输出目录>/images/pageNN_xx.jpg  内嵌插图（加 --images 时）

说明:
    本机 workbuddy-pdf CLI 可能缺失（退出码 127），此时用 pypdf 直读即可。
    公式在 PDF 中多为位图，提取出的文本会用空行占位，需按电路理论补写。
依赖: pypdf (pip install pypdf)
"""
import argparse
import os
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("outdir")
    ap.add_argument("--images", action="store_true")
    a = ap.parse_args()

    try:
        from pypdf import PdfReader
    except ImportError:
        sys.exit("缺少 pypdf，请先执行: python -m pip install pypdf")

    os.makedirs(a.outdir, exist_ok=True)
    imgdir = os.path.join(a.outdir, "images")
    if a.images:
        os.makedirs(imgdir, exist_ok=True)

    r = PdfReader(a.pdf)
    chunks = []
    for i, page in enumerate(r.pages, 1):
        text = page.extract_text() or ""
        chunks.append("\n===== PAGE %d =====\n%s" % (i, text))
        if a.images:
            try:
                for im in page.images:
                    ext = os.path.splitext(im.name)[1].lower() or ".jpg"
                    if ext not in (".jpg", ".jpeg", ".png"):
                        ext = ".jpg"
                    fn = os.path.join(imgdir, "page%02d_%s%s" % (i, os.path.splitext(im.name)[0], ext))
                    with open(fn, "wb") as f:
                        f.write(im.data)
            except Exception as e:  # 图片提取失败不影响文本
                print("  [warn] page %d images: %s" % (i, e))

    md = os.path.join(a.outdir, "guide.md")
    with open(md, "w", encoding="utf-8") as f:
        f.write("".join(chunks))
    print("pages=%d" % len(r.pages))
    print("text ->", md)
    if a.images:
        print("images ->", imgdir)


if __name__ == "__main__":
    main()
