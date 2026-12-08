#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生码.py：在电脑上把一份复习包生成码图（PNG），不用打开网页点按钮。

做法：用本机的 Chrome / Edge 在后台（无头模式）打开「复习包.html#make-codes」。
复习包页面自己生成码图（和网页里点「带到手机」是同一套代码），把每张码图和一份清单写进页面；
这个脚本把页面导出来，存成 PNG，打印清单。所以两边出的码图一模一样。

只用 Python 标准库（3.8 以上）。用法见同一文件夹的「生码-用法.md」。

    python3 生码.py 复习包.html
    python3 生码.py 复习包.html --out 码图 --at "2026-11-08 09:00"
"""
import argparse
import base64
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MARK = '<script type="application/json" id="ar-made">'


def find_browser(given=None):
    """找 Chromium 系的浏览器：Chrome、Edge、Chromium。macOS、Windows、Linux 的常见位置都试。"""
    if given:
        return given if Path(given).exists() or shutil.which(given) else None
    env = os.environ.get('AR_BROWSER')
    if env and (Path(env).exists() or shutil.which(env)):
        return env
    home = Path.home()
    cands = []
    if sys.platform == 'darwin':
        for base in (Path('/Applications'), home / 'Applications'):
            cands += [base / 'Google Chrome.app/Contents/MacOS/Google Chrome',
                      base / 'Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
                      base / 'Chromium.app/Contents/MacOS/Chromium',
                      base / 'Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary']
    elif os.name == 'nt':
        for var in ('PROGRAMFILES', 'PROGRAMFILES(X86)', 'LOCALAPPDATA'):
            root = os.environ.get(var)
            if root:
                cands += [Path(root) / 'Google/Chrome/Application/chrome.exe',
                          Path(root) / 'Microsoft/Edge/Application/msedge.exe',
                          Path(root) / 'Chromium/Application/chrome.exe']
    for c in cands:
        if c.exists():
            return str(c)
    for name in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge', 'msedge', 'chrome'):
        w = shutil.which(name)
        if w:
            return w
    return None


def run_page(browser, url, budget_ms, timeout_s, extra=()):
    """后台打开页面，等它生成完，把页面导出来。临时的浏览器资料目录用完就删。"""
    prof = tempfile.mkdtemp(prefix='ar-gen-')
    args = [browser, *extra,
            '--headless=new',               # 后台运行，不开窗口
            '--use-mock-keychain',          # macOS：不碰钥匙串，不会弹窗
            '--password-store=basic',       # Linux：不碰系统密码库
            '--user-data-dir=' + prof,      # 临时资料目录，不动你平时用的浏览器
            '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-sync',
            '--disable-features=PasswordManager,AutofillServerCommunication',
            '--allow-file-access-from-files',
            '--virtual-time-budget=' + str(budget_ms),
            '--dump-dom', url]
    try:
        r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout_s)
        return r.stdout.decode('utf-8', 'replace'), r.stderr.decode('utf-8', 'replace'), r.returncode
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def read_result(dom):
    i = dom.rfind(MARK)
    if i < 0:
        return None
    j = dom.find('</script>', i)
    return json.loads(dom[i + len(MARK):j])   # 导出的页面里，脚本块里的文字原样保留（页面写进去时已经把 < 写成 \u003c）


def kb(n):
    return '%d B' % n if n < 1024 else '%.0f KB' % (n / 1024)


def main():
    ap = argparse.ArgumentParser(description='把复习包生成码图（和网页里「带到手机」出的一样）')
    ap.add_argument('pack', help='复习包.html 的路径')
    ap.add_argument('--out', help='码图存到哪个文件夹（默认：复习包旁边的「<文件名>-码图」）')
    ap.add_argument('--at', help='生成时间，写在码里和码图上，比如 "2026-11-08 09:00"（默认：现在）。同一时间生成的码图装的内容一样')
    ap.add_argument('--browser', help='浏览器程序的路径（默认自己找 Chrome / Edge）')
    ap.add_argument('--timeout', type=int, default=180, help='最多等几秒（默认 180）')
    ap.add_argument('--json', action='store_true', help='最后多打印一行机器读的清单（JSON）')
    a = ap.parse_args()

    pack = Path(a.pack).expanduser().resolve()
    if not pack.exists():
        print('找不到文件：' + str(pack))
        return 2
    browser = find_browser(a.browser)
    if not browser:
        print('需要 Chrome 或 Edge：这台电脑上没找到。装一个（或者用 --browser 指明路径）再跑。')
        return 3
    url = pack.as_uri() + '#make-codes' + (':at=' + a.at.replace(' ', '%20') if a.at else '')
    t0 = time.time()
    try:
        dom, err, code = run_page(browser, url, 120000, a.timeout)
    except subprocess.TimeoutExpired:
        print('等了 %d 秒还没生成完。复习包很大时用 --timeout 加长；还不行，在浏览器里打开复习包 →「带到手机」看卡在哪一步。' % a.timeout)
        return 4
    res = read_result(dom)
    retried = False
    if res is None:
        # 运行环境本身套了沙箱时（比如 Agent 的沙箱），浏览器自带的沙箱和显卡进程起不来，页面一片空。
        # 换成不开浏览器沙箱、不用显卡再试一次：只打开这份本地文件，钥匙串那几条参数照旧带着。
        try:
            dom2, err2, code2 = run_page(browser, url, 120000, a.timeout, extra=('--no-sandbox', '--disable-gpu'))
        except subprocess.TimeoutExpired:
            dom2, err2 = '', ''
        res = read_result(dom2)
        if res is None:
            err = err2 or err
        else:
            retried = True
    if res is None:
        print('浏览器打开了复习包，但没拿到结果（已经换成 --no-sandbox --disable-gpu 重试过一次）。可能这份复习包是旧模板（没有 #make-codes 入口），或者浏览器太旧。')
        print('浏览器：' + browser)
        tail = '\n'.join(l for l in err.splitlines()[-5:] if l.strip())
        if tail:
            print('浏览器输出的最后几行：\n' + tail)
        return 5
    if not res.get('ok'):
        print('码图没生成出来：' + str(res.get('error') or res.get('check') or '原因不明'))
        return 6

    if retried:
        print('（第一次浏览器没起来，多半是运行环境套了沙箱；换成 --no-sandbox --disable-gpu 又试了一次，成功。只打开了这份本地复习包，钥匙串参数照旧带着。）')
    out = Path(a.out).expanduser().resolve() if a.out else pack.parent / (pack.stem + '-码图')
    out.mkdir(parents=True, exist_ok=True)
    files = []
    for s in res['sheets']:
        f = out / s['name']
        f.write_bytes(base64.b64decode(s['png']))
        files.append(f)
    print('复习包：' + (res.get('title') or pack.name))
    print('生成时间：%s · 版本 %s' % (res['at'], res['ver']))
    print('码：%d 枚，排成 %d 张码图（数据 %s，压缩后 %s）' % (res['codes'], len(files), kb(res['bytes']['json']), kb(res['bytes']['packed'])))
    if res.get('images'):
        print('图：%d 张，%s 压到 %s' % (res['images']['n'], kb(res['images']['before']), kb(res['images']['after'])))
    for s, f in zip(res['sheets'], files):
        print('  %s  %d×%d  %d 枚码  %s' % (f.name, s['w'], s['h'], s['codes'], kb(f.stat().st_size)))
    print('读回核对：' + res['check'])
    if res.get('warns'):
        print('数据提示 %d 条（码照样生成了；改好复习包后再生成一次）：' % len(res['warns']))
        for w in res['warns'][:8]:
            print('  · ' + html.unescape(w))
        if len(res['warns']) > 8:
            print('  · ……还有 %d 条，在浏览器里打开复习包，看首页最下面的「数据提示」' % (len(res['warns']) - 8))
    print('存在：' + str(out) + '（用了 %.1f 秒）' % (time.time() - t0))
    if a.json:
        info = {k: v for k, v in res.items() if k != 'sheets'}
        info['files'] = [str(f) for f in files]
        print(json.dumps(info, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
