#!/usr/bin/env python3
"""3D、AI 与座舱设计早报 —— 静态站点生成脚本（仅使用 Python 标准库）。

用法：
    python3 build.py

读取 briefs/YYYY-MM-DD.md，生成：
    index.html                 最新一期
    archive/YYYY-MM-DD.html    每一天的归档页
    archive/index.html         往期列表

Markdown 格式（严格，详见 README.md）：
    第 1 个非空行      # 3D、AI 与座舱设计早报
    第 2 个非空行      日期：YYYY-MM-DD   （必须与文件名一致）
    ## 栏目名          必须依次是 SECTIONS 中的三个栏目，一字不差
    ### 标题           每个栏目 3–4 条
    普通文字行         正文；连续多行合并为一段，空行分段
    - https://...      来源链接，至少 1 个，放在正文之后

任何格式错误都会列出“文件:行号”并以非 0 退出，不会写出任何 HTML。
"""

from __future__ import annotations

import datetime as dt
import html
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
BRIEFS_DIR = ROOT / "briefs"
ARCHIVE_DIR = ROOT / "archive"

SITE_TITLE = "3D、AI 与座舱设计早报"
SITE_TAGLINE = "Morning Brief · 3D / AI / Cockpit"
FOOTER_NOTE = "本页为基于公开信息源整理的公开简报，内容以原文为准。"

# (栏目标题, 锚点 id)，顺序即页面顺序
SECTIONS = [
    ("3D、引擎与图形学", "graphics"),
    ("AI：热门推特与 GitHub", "ai"),
    ("3D 座舱、软硬协同与多感官体验", "cockpit"),
]
MIN_ITEMS, MAX_ITEMS = 3, 4

WEEKDAYS = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]

FILE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.md$")
DATE_LINE_RE = re.compile(r"^日期[：:]\s*(\d{4}-\d{2}-\d{2})\s*$")
URL_RE = re.compile(r"^https?://[^\s<>\"']+$")
CJK_RE = re.compile(r"[　-〿㐀-鿿＀-￯]")

FAVICON = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
    "%3Crect width='32' height='32' rx='6' fill='%231f1d1a'/%3E"
    "%3Ccircle cx='16' cy='17' r='6' fill='%23c4573a'/%3E"
    "%3Crect x='6' y='22' width='20' height='2' fill='%23f7f4ee'/%3E"
    "%3C/svg%3E"
)


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------


@dataclass
class Item:
    title: str
    paragraphs: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)


@dataclass
class Section:
    title: str
    anchor: str
    items: list[Item] = field(default_factory=list)


@dataclass
class Brief:
    date: dt.date
    sections: list[Section]

    @property
    def iso(self) -> str:
        return self.date.isoformat()

    @property
    def item_count(self) -> int:
        return sum(len(s.items) for s in self.sections)


class BriefError(Exception):
    pass


# ---------------------------------------------------------------------------
# 解析
# ---------------------------------------------------------------------------


def join_lines(lines: list[str]) -> str:
    """合并同一段落的多行：中文之间直接相连，西文之间补一个空格。"""
    out = ""
    for line in lines:
        if not out:
            out = line
        elif CJK_RE.match(out[-1]) or CJK_RE.match(line[0]):
            out += line
        else:
            out += " " + line
    return out


def parse_brief(path: Path) -> Brief:
    m = FILE_RE.match(path.name)
    assert m
    file_iso = m.group(1)
    try:
        file_date = dt.date.fromisoformat(file_iso)
    except ValueError:
        raise BriefError(f"{path.name}: 文件名中的日期无效")

    errors: list[str] = []

    def err(lineno: int, msg: str) -> None:
        errors.append(f"{path.name}:{lineno}: {msg}")

    text = path.read_text(encoding="utf-8-sig")
    lines = [ln.rstrip() for ln in text.splitlines()]

    stage = "title"  # title -> date -> body
    sections: list[Section] = []
    section: Section | None = None
    item: Item | None = None
    para: list[str] = []

    def flush_para() -> None:
        if item is not None and para:
            item.paragraphs.append(join_lines(para))
        para.clear()

    for lineno, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line:
            flush_para()
            continue

        if stage == "title":
            if line != f"# {SITE_TITLE}":
                err(lineno, f"第一行必须是「# {SITE_TITLE}」")
            stage = "date"
            continue

        if stage == "date":
            dm = DATE_LINE_RE.match(line)
            if not dm:
                err(lineno, "标题后必须是「日期：YYYY-MM-DD」")
            elif dm.group(1) != file_iso:
                err(lineno, f"日期 {dm.group(1)} 与文件名 {file_iso} 不一致")
            stage = "body"
            continue

        if line.startswith("## "):
            flush_para()
            item = None
            name = line[3:].strip()
            idx = len(sections)
            if idx >= len(SECTIONS):
                err(lineno, f"栏目过多：「{name}」")
                section = None
                continue
            expected, anchor = SECTIONS[idx]
            if name != expected:
                err(lineno, f"第 {idx + 1} 个栏目应为「{expected}」，实际为「{name}」")
            section = Section(expected, anchor)
            sections.append(section)
            continue

        if line.startswith("### "):
            flush_para()
            if section is None:
                err(lineno, "条目标题（###）必须位于某个栏目（##）之下")
                item = None
                continue
            title = line[4:].strip()
            if not title:
                err(lineno, "条目标题为空")
            item = Item(title)
            section.items.append(item)
            continue

        if line.startswith("#"):
            err(lineno, "只支持 #、##、### 三级标题，且 # 后需有空格")
            continue

        if line.startswith("- ") or line.startswith("* "):
            flush_para()
            if item is None:
                err(lineno, "链接必须属于某个条目（位于 ### 之后）")
                continue
            url = line[2:].strip()
            if not URL_RE.match(url):
                err(lineno, f"链接格式不对，应为「- https://...」：{url}")
                continue
            item.links.append(url)
            continue

        # 普通正文行
        if item is None:
            err(lineno, "正文必须属于某个条目（位于 ### 之后）")
            continue
        if item.links:
            err(lineno, "正文必须写在该条目的链接之前")
            continue
        para.append(line)

    flush_para()

    if stage != "body":
        err(len(lines) or 1, "文件不完整：缺少标题或日期行")
    if len(sections) != len(SECTIONS):
        missing = [t for t, _ in SECTIONS[len(sections):]]
        err(len(lines) or 1, f"缺少栏目：{'、'.join(missing)}")
    for sec in sections:
        n = len(sec.items)
        if not (MIN_ITEMS <= n <= MAX_ITEMS):
            errors.append(
                f"{path.name}: 栏目「{sec.title}」有 {n} 条，应为 {MIN_ITEMS}–{MAX_ITEMS} 条"
            )
        for it in sec.items:
            if not it.paragraphs:
                errors.append(f"{path.name}: 条目「{it.title}」缺少正文")
            if not it.links:
                errors.append(f"{path.name}: 条目「{it.title}」缺少来源链接")

    if errors:
        raise BriefError("\n".join(errors))
    return Brief(file_date, sections)


def load_briefs() -> list[Brief]:
    if not BRIEFS_DIR.is_dir():
        raise BriefError("找不到 briefs/ 目录")
    briefs: list[Brief] = []
    problems: list[str] = []
    for path in sorted(BRIEFS_DIR.glob("*.md")):
        if path.name.startswith(("_", ".")):
            continue
        if not FILE_RE.match(path.name):
            print(f"跳过：briefs/{path.name}（文件名需为 YYYY-MM-DD.md）", file=sys.stderr)
            continue
        try:
            briefs.append(parse_brief(path))
        except BriefError as e:
            problems.append(str(e))
    if problems:
        raise BriefError("\n".join(problems))
    if not briefs:
        raise BriefError("briefs/ 中没有任何 YYYY-MM-DD.md 文件")
    briefs.sort(key=lambda b: b.date, reverse=True)  # 最新在前
    return briefs


# ---------------------------------------------------------------------------
# 渲染
# ---------------------------------------------------------------------------


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def cn_date(d: dt.date) -> str:
    return f"{d.year}年{d.month}月{d.day}日"


def cn_short(d: dt.date) -> str:
    return f"{d.month}月{d.day}日"


def weekday(d: dt.date) -> str:
    return WEEKDAYS[d.weekday()]


def link_label(url: str) -> str:
    """来源显示文字：域名；GitHub / X 额外带上账号或仓库，便于辨认。"""
    parts = urlsplit(url)
    host = (parts.hostname or url).lower()
    if host.startswith("www."):
        host = host[4:]
    segs = [s for s in parts.path.split("/") if s]
    if host == "github.com" and segs:
        return host + "/" + "/".join(segs[:2])
    if host in ("x.com", "twitter.com") and segs:
        return f"{host}/{segs[0]}"
    return host


def page(*, title: str, description: str, prefix: str, body: str) -> str:
    """prefix：从当前页面到站点根目录的相对路径（'' 或 '../'）。"""
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta property="og:type" content="article">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta name="theme-color" content="#f7f4ee" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#171614" media="(prefers-color-scheme: dark)">
<meta name="format-detection" content="telephone=no">
<link rel="icon" href="{FAVICON}">
<link rel="stylesheet" href="{prefix}assets/style.css">
</head>
<body>
<a class="skip" href="#main">跳到正文</a>
{body}
<footer class="site-footer">
  <div class="wrap">
    <p>{esc(FOOTER_NOTE)}</p>
    <p class="footer-links"><a href="{prefix}index.html">最新一期</a><span aria-hidden="true"> · </span><a href="{prefix}archive/index.html">往期列表</a></p>
  </div>
</footer>
</body>
</html>
"""


def topbar(prefix: str, current: str) -> str:
    def nav_link(key: str, href: str, label: str) -> str:
        cur = ' aria-current="page"' if key == current else ""
        return f'<a href="{href}"{cur}>{label}</a>'

    return f"""<div class="topbar">
    <a class="brand" href="{prefix}index.html">{esc(SITE_TAGLINE)}</a>
    <nav class="site-nav" aria-label="站点">
      {nav_link("home", prefix + "index.html", "最新")}
      {nav_link("archive", prefix + "archive/index.html", "往期")}
    </nav>
  </div>"""


def render_item(it: Item) -> str:
    paras = "\n".join(f"        <p>{esc(p)}</p>" for p in it.paragraphs)
    links = "\n".join(
        f'          <li><a href="{esc(u)}" target="_blank" rel="noopener noreferrer">'
        f'<span class="src-label">{esc(link_label(u))}</span>'
        f'<span class="src-arrow" aria-hidden="true">↗</span></a></li>'
        for u in it.links
    )
    return f"""      <li class="item">
        <h3>{esc(it.title)}</h3>
{paras}
        <ul class="sources" aria-label="来源">
{links}
        </ul>
      </li>"""


def render_brief_body(
    brief: Brief,
    *,
    prefix: str,
    current: str,
    is_latest: bool,
    newer: Brief | None,
    older: Brief | None,
    day_href,  # Brief -> 相对链接
) -> str:
    toc = "\n".join(
        f'      <li><a href="#{s.anchor}"><span class="toc-no">{i:02d}</span>{esc(s.title)}</a></li>'
        for i, s in enumerate(brief.sections, start=1)
    )
    sections = []
    for i, s in enumerate(brief.sections, start=1):
        items = "\n".join(render_item(it) for it in s.items)
        sections.append(f"""  <section class="section" id="{s.anchor}" aria-labelledby="{s.anchor}-title">
    <header class="section-head">
      <span class="section-no" aria-hidden="true">{i:02d}</span>
      <h2 id="{s.anchor}-title">{esc(s.title)}</h2>
    </header>
    <ol class="items">
{items}
    </ol>
  </section>""")

    status = '<span class="badge">最新</span>' if is_latest else '<span class="badge badge-quiet">归档</span>'

    pager = []
    if older:
        pager.append(
            f'<a class="pager-older" href="{day_href(older)}" rel="prev">'
            f'<span class="pager-dir">前一期</span>{cn_short(older.date)}</a>'
        )
    if newer:
        pager.append(
            f'<a class="pager-newer" href="{day_href(newer)}" rel="next">'
            f'<span class="pager-dir">后一期</span>{cn_short(newer.date)}</a>'
        )
    pager_html = (
        f'\n  <nav class="pager" aria-label="相邻日期">\n    ' + "\n    ".join(pager) + "\n  </nav>"
        if pager
        else ""
    )

    back = ""
    if current == "day":
        back = (
            f'\n    <p class="crumbs"><a href="{prefix}index.html">← 返回首页</a>'
            f'<span aria-hidden="true">/</span><a href="index.html">往期列表</a></p>'
        )

    return f"""<header class="masthead">
  <div class="wrap">
  {topbar(prefix, current)}{back}
    <h1 class="site-title">{esc(SITE_TITLE)}</h1>
    <p class="dateline">
      <time datetime="{brief.iso}">{cn_date(brief.date)}</time>
      <span class="sep" aria-hidden="true"></span><span>{weekday(brief.date)}</span>
      <span class="sep" aria-hidden="true"></span><span>{brief.item_count} 条</span>
      {status}
    </p>
    <nav class="toc" aria-label="本期栏目">
      <ol>
{toc}
      </ol>
    </nav>
  </div>
</header>
<main id="main" class="wrap">
{chr(10).join(sections)}{pager_html}
</main>"""


def render_day(brief: Brief, briefs: list[Brief], *, at_root: bool) -> str:
    i = briefs.index(brief)
    newer = briefs[i - 1] if i > 0 else None
    older = briefs[i + 1] if i + 1 < len(briefs) else None
    prefix = "" if at_root else "../"
    if at_root:
        day_href = lambda b: f"archive/{b.iso}.html"  # noqa: E731
    else:
        day_href = lambda b: f"{b.iso}.html"  # noqa: E731
    is_latest = i == 0
    body = render_brief_body(
        brief,
        prefix=prefix,
        current="home" if at_root else "day",
        is_latest=is_latest,
        newer=newer,
        older=older,
        day_href=day_href,
    )
    heads = "；".join(s.items[0].title for s in brief.sections)
    if at_root:
        title = f"{SITE_TITLE} · {cn_short(brief.date)}"
    else:
        title = f"{cn_date(brief.date)} · {SITE_TITLE}"
    return page(
        title=title,
        description=f"{cn_date(brief.date)}：{heads}",
        prefix=prefix,
        body=body,
    )


def render_archive_index(briefs: list[Brief]) -> str:
    groups: dict[tuple[int, int], list[Brief]] = {}
    for b in briefs:
        groups.setdefault((b.date.year, b.date.month), []).append(b)

    blocks = []
    for (y, m), items in groups.items():
        rows = []
        for b in items:
            latest = b is briefs[0]
            cls = "day is-latest" if latest else "day"
            badge = '<span class="badge">最新</span>' if latest else ""
            lead = esc(b.sections[0].items[0].title)
            rows.append(f"""      <li class="{cls}">
        <a href="{b.iso}.html">
          <span class="day-date"><time datetime="{b.iso}">{b.date.day}<small>日</small></time></span>
          <span class="day-meta"><span class="day-week">{weekday(b.date)} · {b.item_count} 条{badge}</span><span class="day-lead">{lead}</span></span>
          <span class="day-arrow" aria-hidden="true">→</span>
        </a>
      </li>""")
        blocks.append(f"""  <section class="month" aria-labelledby="m-{y}-{m:02d}">
    <h2 class="month-title" id="m-{y}-{m:02d}">{y}年{m}月</h2>
    <ol class="days">
{chr(10).join(rows)}
    </ol>
  </section>""")

    body = f"""<header class="masthead">
  <div class="wrap">
  {topbar("../", "archive")}
    <p class="crumbs"><a href="../index.html">← 返回首页</a></p>
    <h1 class="site-title">往期列表</h1>
    <p class="dateline"><span>{esc(SITE_TITLE)}</span><span class="sep" aria-hidden="true"></span><span>共 {len(briefs)} 期</span></p>
  </div>
</header>
<main id="main" class="wrap archive">
{chr(10).join(blocks)}
</main>"""
    return page(
        title=f"往期列表 · {SITE_TITLE}",
        description=f"{SITE_TITLE}往期归档，共 {len(briefs)} 期。",
        prefix="../",
        body=body,
    )


# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------


def write(path: Path, content: str) -> bool:
    """内容有变化才写入，返回是否写入。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(content.encode("utf-8"))
    tmp.replace(path)
    return True


def main() -> int:
    try:
        briefs = load_briefs()
    except BriefError as e:
        print("构建失败，请修正以下问题：", file=sys.stderr)
        print(str(e), file=sys.stderr)
        return 1

    outputs: dict[Path, str] = {ROOT / "index.html": render_day(briefs[0], briefs, at_root=True)}
    for b in briefs:
        outputs[ARCHIVE_DIR / f"{b.iso}.html"] = render_day(b, briefs, at_root=False)
    outputs[ARCHIVE_DIR / "index.html"] = render_archive_index(briefs)

    changed = [p for p, html_text in outputs.items() if write(p, html_text)]

    # 清理已删除 brief 对应的旧归档页（只处理 YYYY-MM-DD.html）
    removed = []
    if ARCHIVE_DIR.is_dir():
        for p in ARCHIVE_DIR.glob("*.html"):
            if re.match(r"^\d{4}-\d{2}-\d{2}\.html$", p.name) and p not in outputs:
                p.unlink()
                removed.append(p)

    print(f"最新一期：{cn_date(briefs[0].date)}（共 {len(briefs)} 期）")
    print(f"生成 {len(outputs)} 个页面，其中 {len(changed)} 个有更新。")
    for p in changed:
        print(f"  写入 {p.relative_to(ROOT)}")
    for p in removed:
        print(f"  删除 {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
