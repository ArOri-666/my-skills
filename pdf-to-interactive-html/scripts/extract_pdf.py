#!/usr/bin/env python3
"""逐页抽取 PDF 文本，保留页码边界。

用法:
    python extract_pdf.py <file.pdf>              # 输出到 stdout
    python extract_pdf.py <file.pdf> -o out.txt   # 写入文件

输出格式: 每页以 <<<PAGE n>>> 开头，便于后续按页引用原句。
无文本层的页会在 stderr 提示，需要改用页面图像读取。
"""
import sys
import argparse


def extract(path: str) -> str:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        fitz = None

    if fitz is not None:
        doc = fitz.open(path)
        chunks = []
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text").strip()
            if len(text) < 30:
                print(f"[warn] page {i} 文本层几乎为空，可能是扫描页/纯图页", file=sys.stderr)
            chunks.append(f"<<<PAGE {i}>>>\n{text}\n")
        return "".join(chunks)

    # 回退: pdfplumber
    try:
        import pdfplumber
    except ImportError:
        sys.exit("需要 PyMuPDF 或 pdfplumber: pip install pymupdf")

    with pdfplumber.open(path) as pdf:
        chunks = []
        for i, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            if len(text) < 30:
                print(f"[warn] page {i} 文本层几乎为空，可能是扫描页/纯图页", file=sys.stderr)
            chunks.append(f"<<<PAGE {i}>>>\n{text}\n")
        return "".join(chunks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("-o", "--out")
    args = ap.parse_args()

    result = extract(args.pdf)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(result)
        print(f"已写入 {args.out}（{result.count('<<<PAGE')} 页）", file=sys.stderr)
    else:
        sys.stdout.write(result)


if __name__ == "__main__":
    main()
