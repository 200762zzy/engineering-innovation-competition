#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""赛事消息周报抓取器（仅标准库，无需 pip）。

作用：
  1. 依次抓取 tools/news_sources.json 里的页面；
  2. 从 HTML 里抽出标题含关键词、或链接含关键词的条目；
  3. 与 state/news_state.json 里已记录的 URL 比对，只保留**新条目**；
  4. 有新条目时写 news/YYYY-MM-DD.md，并更新索引与状态文件；
  5. 退出码：有新增 = 10，无新增 = 0，全站失败 = 1。

用法：
  python tools/news_watch.py            # 抓取并归档
  python tools/news_watch.py --dry-run  # 只看会抓到什么，不写文件
"""

import html as html_mod
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = os.path.join(ROOT, "tools", "news_sources.json")
STATE = os.path.join(ROOT, "state", "news_state.json")
NEWS_DIR = os.path.join(ROOT, "news")
INDEX = os.path.join(NEWS_DIR, "index.md")

KEYWORDS = ["工程实践与创新", "工创赛", "工创", "工训", "智能搬运", "省赛", "选拔赛"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"

A_RE = re.compile(r'<a\b[^>]*href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.I | re.S)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        charset = r.headers.get_content_charset()
    for enc in (charset, "utf-8", "gb18030"):
        if not enc:
            continue
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "ignore")


def clean(s):
    s = html_mod.unescape(s or "")
    s = TAG_RE.sub("", s).replace("\xa0", " ")
    s = re.sub(r"\(点击[:：].*?\)", "", s)
    return WS_RE.sub(" ", s).strip()


NAV_WORDS = ("更多", "首页", "上一页", "下一页", "返回", "登录")


def extract(html, base):
    items = []
    for href, inner in A_RE.findall(html):
        title = clean(inner)
        if len(title) < 6 or len(title) > 120:
            continue
        if title.startswith(NAV_WORDS) or title in ("更多",):
            continue
        absu = urllib.parse.urljoin(base, href)
        if not absu.startswith("http"):
            continue
        hit = any(k in title for k in KEYWORDS) or any(k in absu for k in KEYWORDS)
        if not hit:
            continue
        items.append({"title": title, "url": absu})
    return items


def load_state():
    if os.path.exists(STATE):
        with open(STATE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"seen": [], "last_run": None}


def save_state(state):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def main():
    dry = "--dry-run" in sys.argv
    today = datetime.now().strftime("%Y-%m-%d")

    with open(SOURCES, "r", encoding="utf-8") as f:
        sources = json.load(f)

    state = load_state()
    baseline = not state.get("last_run")
    seen = set(state.get("seen", []))
    found, failed = [], []

    for src in sources:
        try:
            html = fetch(src["url"])
            items = extract(html, src["url"])
            new = [i for i in items if i["url"] not in seen]
            print("[ok]   %-28s 抓取 %2d 条，其中新 %2d 条" % (src["name"], len(items), len(new)))
            for i in new:
                i["source"] = src["name"]
                found.append(i)
                seen.add(i["url"])
        except Exception as e:
            failed.append(src["name"])
            print("[fail] %-28s %s" % (src["name"], e))

    # 去重（不同源可能指向同一 URL）
    uniq, seen2 = [], set()
    for i in found:
        if i["url"] in seen2:
            continue
        seen2.add(i["url"])
        uniq.append(i)

    print("\n新增条目：%d" % len(uniq))
    for i in uniq[:20]:
        print("  - [%s] %s" % (i["source"], i["title"][:60]))

    if dry:
        print("\n(--dry-run，未写入文件)")
        return 0

    state["last_run"] = datetime.now().isoformat(timespec="seconds")
    state["seen"] = sorted(seen)[-3000:]
    save_state(state)

    if baseline:
        print("\n首次运行：已建立基线（%d 条），本次不归档。下周起只记录新增。" % len(state["seen"]))
        return 0

    if not uniq:
        return 0

    os.makedirs(NEWS_DIR, exist_ok=True)
    day_file = os.path.join(NEWS_DIR, "%s.md" % today)
    mode = "a" if os.path.exists(day_file) else "w"
    with open(day_file, mode, encoding="utf-8") as f:
        if mode == "w":
            f.write("# %s 赛事消息归档\n\n" % today)
            f.write("> 由 `tools/news_watch.py` 自动抓取，仅记录**新出现**的条目。\n\n")
        f.write("## 抓取时间 %s\n\n" % datetime.now().strftime("%H:%M"))
        f.write("| 来源 | 标题 | 链接 |\n| --- | --- | --- |\n")
        for i in uniq:
            t = i["title"].replace("|", "｜")
            f.write("| %s | %s | [打开](%s) |\n" % (i["source"], t, i["url"]))
        f.write("\n")

    # 更新索引
    lines = ["# 赛事消息归档索引\n", "| 日期 | 新增条数 | 文件 |\n| --- | --- | --- |\n"]
    for fn in sorted(os.listdir(NEWS_DIR), reverse=True):
        if not fn.endswith(".md") or fn == "index.md":
            continue
        p = os.path.join(NEWS_DIR, fn)
        with open(p, "r", encoding="utf-8") as f:
            n = sum(1 for line in f if line.startswith("| ") and "[打开]" in line)
        lines.append("| %s | %d | [%s](%s) |\n" % (fn[:-3], n, fn, fn))
    with open(INDEX, "w", encoding="utf-8") as f:
        f.writelines(lines)

    print("\n已写入 %s" % day_file)
    if failed:
        print("失败源：%s" % ", ".join(failed))
    return 10


if __name__ == "__main__":
    sys.exit(main())