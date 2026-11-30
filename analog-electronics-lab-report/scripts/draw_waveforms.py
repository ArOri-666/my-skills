# -*- coding: utf-8 -*-
"""
绘制放大器输出波形示意图（正常放大 / 饱和失真 / 截止失真），插入报告"波形整理"一节。

用法:
    python draw_waveforms.py [输出路径.png]

输出 1400x1000 三栏图，正文以 12.6cm 宽插入时文字仍清晰。
依赖: pillow (pip install pillow)；字体用系统 msyh.ttc（缺失时自动回退）
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont


def get_font(size):
    for cand in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf",
                 "/System/Library/Fonts/PingFang.ttc"):
        if os.path.exists(cand):
            try:
                return ImageFont.truetype(cand, size)
            except Exception:
                pass
    return ImageFont.load_default()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "wave.png"
    W, H = 1400, 1000
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    f, f2 = get_font(36), get_font(28)
    X0, WID, HH = 110, 1180, 230

    def axes(y0, title):
        d.rectangle([X0, y0, X0 + WID, y0 + HH], outline="black", width=3)
        tw = d.textlength(title, font=f)
        d.text((X0 + (WID - tw) / 2, y0 - 48), title, font=f, fill="black")
        d.line([X0, y0 + HH / 2, X0 + WID, y0 + HH / 2], fill=(185, 185, 185), width=1)
        d.text((X0 + 8, y0 + 2), "u", font=f2, fill="black")
        d.text((X0 + WID - 30, y0 + HH / 2 + 8), "t", font=f2, fill="black")

    def wave(y0, fn, color=(20, 90, 200), dash=False, width=5):
        pts = [(X0 + i, y0 + HH / 2 - fn(i / WID) * (HH * 0.40)) for i in range(WID)]
        if dash:
            for i in range(0, len(pts) - 1, 2):
                if i % 16 < 8:
                    d.line([pts[i], pts[i + 1]], fill=color, width=3)
        else:
            d.line(pts, fill=color, width=width, joint="curve")

    y = 70
    axes(y, "（a）工作点合适：uo 与 ui 相位相反，波形不失真")
    wave(y, lambda x: 0.16 * math.sin(2 * math.pi * x), color=(120, 120, 120), dash=True)
    wave(y, lambda x: -0.85 * math.sin(2 * math.pi * x))
    d.text((X0 + 12, y + 26), "uo", font=f2, fill=(20, 90, 200))
    d.text((X0 + 20, y + HH - 42), "ui", font=f2, fill=(115, 115, 115))

    y = 390
    axes(y, "（b）工作点偏高：uo 负半周被削底，产生饱和失真")
    wave(y, lambda x: max(-1.32 * math.sin(2 * math.pi * x), -0.78), color=(200, 60, 60))

    y = 710
    axes(y, "（c）工作点偏低：uo 正半周被缩顶，产生截止失真")
    wave(y, lambda x: min(-1.32 * math.sin(2 * math.pi * x), 0.78), color=(30, 140, 80))

    img.save(out)
    print("OK", out, os.path.getsize(out))


if __name__ == "__main__":
    main()
