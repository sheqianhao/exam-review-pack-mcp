# -*- coding: utf-8 -*-
"""exam-review-pack · 整理包生成器

用法：
    python build_pack.py --pack <整理包目录>            # 生成索引 + 注入 TOC + 质量门
    python build_pack.py --pack <dir> --check-only       # 只跑质量门，不写任何文件
    python build_pack.py --pack <dir> --time 6           # 覆盖小时数后重算
    python build_pack.py --pack <dir> --exam-date 2026-12-20

输入：<整理包目录>/pack.json + 5 个 md
输出：00_总索引.pdf（默认 --render pdf；HTML 只是中间产物，转完即删）、00_索引.md、_QA报告.md；md 内注入 TOC
退出码：0 = 全部通过；1 = 有失败项
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

CJK = re.compile(r"[\u4e00-\u9fff]")
ID_RE = re.compile(r"^[A-Za-z]{1,3}\d{1,3}$")
Q_RE = re.compile(r"\*\*Q(\d+)\s*\[([ABC])\]\s*\[([^\]]*)\]")
Q_SRC_RE = re.compile(r"（源：([^）]*)）")
TOC_OPEN, TOC_CLOSE = "<!-- TOC -->", "<!-- /TOC -->"


# ---------------------------------------------------------------- 基础工具
def log(msg: str = "") -> None:
    print(msg)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig") if path.exists() else ""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def strip_toc(text: str) -> str:
    """目录是脚本生成的，不该算进正文预算。"""
    return re.sub(re.escape(TOC_OPEN) + r".*?" + re.escape(TOC_CLOSE), "", text, flags=re.S)


def cjk_len(text: str) -> int:
    return len(CJK.findall(strip_toc(text)))


def slug(text: str) -> str:
    t = text.strip().lower().replace("`", "")
    t = re.sub(r"[^\w\u4e00-\u9fff\- ]", "", t)
    return t.replace(" ", "-")


def find_root(start: Path, sources: list[dict] | None = None) -> Path:
    """找 sources[].path 的相对基准：先看 .git / 00_工作流，再看"所有源文件都在这一层"。"""
    sources = [s for s in (sources or []) if s.get("path")]
    cur = start.resolve()
    for _ in range(10):
        if (cur / ".git").is_dir() or (cur / "00_工作流").is_dir():
            return cur
        if sources and all((cur / s["path"]).exists() for s in sources):
            return cur
        if cur.parent == cur:
            break
        cur = cur.parent
    return start.resolve()


# ---------------------------------------------------------------- Markdown → HTML
def inline(text: str) -> str:
    s = html.escape(text, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    return s


def split_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def is_sep(cells: list[str]) -> bool:
    return bool(cells) and all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells if c)


def md_to_html(md: str, used: set[str] | None = None, point_ids: set[str] | None = None) -> str:
    used = used if used is not None else set()
    point_ids = point_ids if point_ids is not None else set()
    # 连续多道题挤在相邻行时，先断开，保证每题都有自己的锚点
    raw = md.replace("\r", "").split("\n")
    lines: list[str] = []
    for ln in raw:
        if lines and re.match(r"^\*\*Q\d+\b", ln.strip()) and lines[-1].strip():
            lines.append("")
        lines.append(ln)
    out: list[str] = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i].rstrip()
        s = line.strip()
        if not s or s.startswith("<!--"):
            i += 1
            continue
        if s.startswith("```"):
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(buf)) + "</code></pre>")
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            lv, text = len(m.group(1)), m.group(2).strip()
            hid = slug(text)
            if hid in used:
                hid = f"{hid}-{len(used)}"
            used.add(hid)
            # 额外锚点：A 卡用 #a-k07，计算题型用 #calc-t1（TOC 仍用 slug，两边都能跳）
            extra = ""
            am = re.match(r"^A\d+\s*[·・]\s*([A-Za-z]{1,3}\d{1,3})", text)
            km = re.match(r"^([A-Za-z]{1,3}\d{1,3})\b", text) if lv >= 3 else None
            if lv == 2 and am:
                aid = "a-" + am.group(1).lower()
                if aid not in used:
                    used.add(aid)
                    extra = f'<a id="{aid}"></a>'
            elif km:
                cid = "calc-" + km.group(1).lower()
                if cid not in used:
                    used.add(cid)
                    extra = f'<a id="{cid}"></a>'
            out.append(f'<h{lv} id="{hid}">{extra}{inline(text)}</h{lv}>')
            i += 1
            continue
        if s.startswith("|"):
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i].strip()))
                i += 1
            rows = [r for r in rows if not is_sep(r)]
            if rows:
                ncol = max(len(r) for r in rows)
                out.append("<table>")
                for ri, r in enumerate(rows):
                    r = r + [""] * (ncol - len(r))
                    tag = "th" if ri == 0 else "td"
                    rid = ""
                    pid_m = re.match(r"^\**([A-Za-z]{1,3}\d{1,3})\b", r[0])
                    if ri > 0 and pid_m and pid_m.group(1) in point_ids:
                        cand = "bc-" + pid_m.group(1).lower()
                        if cand not in used:
                            used.add(cand)
                            rid = f' id="{cand}"'
                    out.append(f"<tr{rid}>" + "".join(f"<{tag}>{inline(c)}</{tag}>" for c in r) + "</tr>")
                out.append("</table>")
            continue
        if re.fullmatch(r"-{3,}|\*{3,}", s):
            out.append("<hr>")
            i += 1
            continue
        if s.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip())
                i += 1
            out.append("<blockquote>" + "<br>".join(inline(x) for x in buf) + "</blockquote>")
            continue
        m = re.match(r"^([-*+])\s+(.*)$", s)
        if m:
            items = []
            while i < n:
                mm = re.match(r"^([-*+])\s+(.*)$", lines[i].strip())
                if not mm:
                    break
                items.append(mm.group(2))
                i += 1
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            continue
        m = re.match(r"^(\d+)\.\s+(.*)$", s)
        if m:
            items = []
            while i < n:
                mm = re.match(r"^(\d+)\.\s+(.*)$", lines[i].strip())
                if not mm:
                    break
                items.append(mm.group(2))
                i += 1
            out.append("<ol>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ol>")
            continue
        buf = [s]
        i += 1
        while i < n and lines[i].strip() and not re.match(
            r"^(#{1,4}\s|\||>|[-*+]\s|\d+\.\s|-{3,}$|```|<!--)", lines[i].strip()
        ):
            buf.append(lines[i].strip())
            i += 1
        qm = re.match(r"^\*\*Q(\d+)\b", buf[0])
        pid = ""
        if qm:
            cand = f"q-{qm.group(1)}"
            if cand not in used:
                used.add(cand)
                pid = f' id="{cand}"'
        out.append(f"<p{pid}>" + "<br>".join(inline(x) for x in buf) + "</p>")
    return "\n".join(out)


def headings(md: str) -> list[tuple[int, str, str]]:
    res = []
    for line in md.replace("\r", "").split("\n"):
        m = re.match(r"^(#{2,3})\s+(.*)$", line.strip())
        if m:
            text = m.group(2).strip()
            res.append((len(m.group(1)), text, slug(text)))
    return res


def inject_toc(md: str) -> str:
    hs = headings(md)
    if not hs:
        return md
    body = []
    for lv, text, sl in hs:
        indent = "" if lv == 2 else "  "
        body.append(f"{indent}- [{text}](#{sl})")
    block = TOC_OPEN + "\n" + "\n".join(body) + "\n" + TOC_CLOSE
    if TOC_OPEN in md and TOC_CLOSE in md:
        pre = md.split(TOC_OPEN)[0]
        post = md.split(TOC_CLOSE, 1)[1]
        return pre + block + post
    idx = md.find("\n## ")
    if idx < 0:
        return md + "\n\n" + block + "\n"
    return md[:idx] + "\n" + block + "\n" + md[idx:]


# ---------------------------------------------------------------- 预算
def compute_budget(meta: dict) -> dict:
    t = float(meta.get("time_hours") or 0) or 1.0
    r = int(round(1700 * t))
    m = int(round(60 * t))
    return {"T": t, "R": r, "M": m, "nA_max_by_budget": max(1, int(0.6 * r / 350))}


def schedule_minutes(sched: list[dict], M: int) -> list[dict]:
    """pct 优先；否则用 min；取整到 5 分钟并把差值补到最大段。"""
    raw = []
    for s in sched:
        if s.get("pct") is not None:
            raw.append(float(s["pct"]) / 100.0 * M)
        else:
            raw.append(float(s.get("min") or 0))
    mins = [max(5, int(round(v / 5.0)) * 5) for v in raw]
    if not mins:
        return []
    diff = M - sum(mins)
    if diff:
        k = max(range(len(mins)), key=lambda i: mins[i])
        mins[k] += diff
        if mins[k] < 5:
            mins[k] = 5
    res = []
    for s, mm in zip(sched, mins):
        res.append({**s, "min": mm})
    return res


# ---------------------------------------------------------------- 链接

def _run_quiet(cmd: list[str], timeout: int = 900) -> bool:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
        return p.returncode == 0
    except Exception:
        return False


def convert_pptx(src: Path, out: Path) -> bool:
    """PPTX → PDF（1 张 = 1 页）：优先 PowerPoint COM（Windows），退化到 LibreOffice。"""
    out.parent.mkdir(parents=True, exist_ok=True)
    ps1 = Path(__file__).with_name("pptx2pdf.ps1")
    if os.name == "nt" and ps1.exists():
        if _run_quiet(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                       "-File", str(ps1), "-In", str(src), "-Out", str(out)]) and out.exists():
            return True
    for exe in ("soffice", "libreoffice"):
        if shutil.which(exe):
            if _run_quiet([exe, "--headless", "--convert-to", "pdf",
                           "--outdir", str(out.parent), str(src)]):
                cand = out.parent / (src.stem + ".pdf")
                if cand.exists():
                    if cand != out:
                        try:
                            cand.replace(out)
                        except OSError:
                            pass
                    return out.exists()
    return False


def ensure_pdf(pack_dir: Path, src: Path, cache: dict) -> Path | None:
    """非 PDF 源转成可跳页的 PDF，缓存在 <整理包>/_课件/。"""
    key = str(src)
    if key in cache:
        return cache[key]
    res = None
    if src.exists():
        if src.suffix.lower() == ".pdf":
            res = src
        elif src.suffix.lower() in (".pptx", ".ppt"):
            cached = pack_dir / "_课件" / (src.stem + ".pdf")
            if cached.exists() and cached.stat().st_mtime >= src.stat().st_mtime:
                res = cached
            elif convert_pptx(src, cached):
                res = cached
    cache[key] = res
    return res


def href_for(target: Path, base: Path) -> str:
    """相对路径优先；跨盘符时退回 file:// 绝对 URI（Windows 多盘场景必需）。"""
    try:
        return quote(os.path.relpath(target, base).replace("\\", "/"))
    except ValueError:
        return target.as_uri()


def resolve_path(root: Path, pack_dir: Path, p: str) -> Path:
    """源文件定位：绝对路径优先；否则依次在 工作区根 / 整理包 / _资料 / _课件 找；
    再找不到就按文件名在整理包内递归找一次。用于"没有工作区、只有零散文件"的场景。"""
    raw = str(p or "").strip()
    if not raw:
        return pack_dir
    cand = Path(raw).expanduser()
    if cand.is_absolute():
        return cand
    for base in (root, pack_dir, pack_dir / "_资料", pack_dir / "_课件"):
        q = base / raw
        if q.exists():
            return q
    name = cand.name
    if name:
        for q in pack_dir.rglob(name):
            return q
    return root / raw


def build_links(root: Path, pack_dir: Path, meta: dict):
    srcs = {s.get("label", ""): s for s in meta.get("sources", [])}
    default = meta.get("sources", [{}])[0] if meta.get("sources") else {}
    cache: dict = {}

    def page_links(p: dict) -> list[tuple[str, str]]:
        """返回 [(页码文字, href)]。PPTX 会先转 PDF，再给 #page=N。"""
        src_label = p.get("source")
        src = srcs.get(src_label) or default
        path = src.get("path")
        pages = p.get("pages") or []
        if not path:
            return []
        target = resolve_path(root, pack_dir, path)
        if not target.exists():
            return [(f"缺文件：{path}", "#")]
        pdf = ensure_pdf(pack_dir, target, cache)
        use = pdf if (pages and pdf) else target
        href = href_for(use, pack_dir.resolve())
        if not pages or pdf is None:
            return [(f"📄 {p.get('page') or '文件'}", href)]
        per = int(src.get("slides_per_page") or 1)
        res = []
        for pg in pages[:2]:
            real = math.ceil(int(pg) / per) if per > 1 else int(pg)
            txt = f"p{pg}" + (f"（第{real}页）" if per > 1 else "")
            res.append((f"📄 {txt}", f"{href}#page={real}"))
        return res

    return page_links


# ---------------------------------------------------------------- 渲染
CSS = """
:root{--ink:#0f2544;--muted:#64748b;--line:#e2e8f0;--acc:#1d4ed8;--warn:#b91c1c;--warnbg:#fef2f2}
*{box-sizing:border-box}
body{margin:0;background:#f6f8fb;color:#1f2937;line-height:1.62;
 font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",sans-serif}
.wrap{max-width:1080px;margin:0 auto;padding:22px 20px 70px}
header{background:linear-gradient(135deg,#0f2544,#1d4ed8);color:#fff;border-radius:16px;padding:22px 26px}
header h1{margin:0 0 6px;font-size:26px}
header .sub{color:#dbeafe;font-size:14px;margin:2px 0}
.kpi{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.chip{background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.32);
 border-radius:999px;padding:4px 12px;font-size:13px}
nav{position:sticky;top:0;z-index:9;background:rgba(255,255,255,.97);border-bottom:1px solid var(--line);
 padding:8px 0;margin:10px 0 6px;display:flex;flex-wrap:wrap;gap:4px}
nav a{text-decoration:none;font-size:14px;color:#12335c;padding:6px 10px;border-radius:8px}
nav a:hover{background:#eef2ff;color:var(--acc)}
section{background:#fff;border-radius:14px;padding:6px 22px 20px;margin:16px 0;
 box-shadow:0 2px 10px rgba(15,37,68,.05)}
h2{font-size:20px;margin:24px 0 10px;padding-left:10px;border-left:6px solid var(--acc);color:var(--ink)}
h3{font-size:17px;margin:20px 0 8px;color:#12335c;scroll-margin-top:56px}
h4{font-size:15px;margin:14px 0 6px;color:#12335c}
h2,h3{scroll-margin-top:56px}
table{border-collapse:collapse;width:100%;margin:10px 0 16px;font-size:14px}
th,td{border:1px solid #cbd5e1;padding:6px 8px;vertical-align:top;text-align:left}
th{background:#eef2f7;font-weight:600}
tr:nth-child(even) td{background:#fafafa}
code{background:#f1f5f9;padding:1px 4px;border-radius:3px;font-size:.92em}
pre{background:#f8fafc;border:1px solid var(--line);border-radius:8px;padding:10px 12px;overflow:auto}
pre code{background:none;padding:0}
blockquote{margin:10px 0;padding:8px 12px;border-left:4px solid #93c5fd;background:#f8fafc;color:#475569}
hr{border:0;border-top:1px solid var(--line);margin:20px 0}
ul,ol{margin:8px 0 10px;padding-left:24px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:10px;margin:12px 0 6px}
.card{border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:#fcfdff}
.card .id{font-size:12px;color:var(--acc);font-weight:700;letter-spacing:.4px}
.card .tt{font-weight:600;font-size:15px;color:var(--ink);margin:2px 0 6px}
.card .meta{font-size:12.5px;color:var(--muted)}
.card a{text-decoration:none}
.links a{display:inline-block;font-size:12.5px;margin-right:8px;color:var(--acc)}
.danger{background:var(--warnbg);border:1px solid #fecaca;border-radius:12px;padding:4px 14px;margin:12px 0}
.danger h3{color:var(--warn)}
.ok{color:#15803d;font-weight:700}
.bad{color:var(--warn);font-weight:700}
.note{color:var(--muted);font-size:13px}
footer{color:var(--muted);font-size:12.5px;margin-top:26px;text-align:center}
.back{font-size:12px;color:var(--muted);text-decoration:none;margin-left:8px}
.slide{margin:14px 0 22px;scroll-margin-top:56px}
.slide-h{font-size:13px;color:var(--muted);margin-bottom:6px}
.slide img{max-width:100%;border:1px solid var(--line);border-radius:8px;background:#fff}
@media print{body{background:#fff}nav{position:static}section{box-shadow:none;break-inside:avoid}
 .slide{break-inside:avoid}
 header{background:#0f2544}.card,.danger{break-inside:avoid}}
"""



def render_page_images(pack_dir: Path, root: Path, meta: dict, pages: set[int],
                       dpi: int = 72, quality: int = 55) -> dict[int, str]:
    """把页面渲染成 JPEG 的 data URI，用于内嵌（不依赖本地文件能否被浏览器访问）。"""
    imgs: dict[int, str] = {}
    if not pages:
        return imgs
    srcs = [s for s in (meta.get("sources") or []) if s.get("path")]
    if not srcs:
        return imgs
    cache: dict = {}
    src = srcs[0]
    target = resolve_path(pack_dir, pack_dir, src["path"])
    pdf = ensure_pdf(pack_dir, target, cache)
    if not pdf:
        return imgs
    try:
        import base64
        import fitz  # PyMuPDF
        doc = fitz.open(str(pdf))
        per = int(src.get("slides_per_page") or 1)
        zoom = dpi / 72.0
        for pg in sorted(pages):
            real = math.ceil(int(pg) / per) if per > 1 else int(pg)
            if real < 1 or real > doc.page_count:
                continue
            pix = doc[real - 1].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            data = pix.tobytes("jpeg", jpg_quality=quality) if hasattr(pix, "tobytes") else pix.tobytes("jpg")
            imgs[pg] = "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")
    except Exception:
        return imgs
    return imgs



BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def html_to_pdf(html_file: Path, pdf_file: Path) -> bool:
    """用本机 Edge/Chrome 的无头模式把 HTML 打印成 PDF（不依赖浏览器插件）。"""
    url = html_file.resolve().as_uri()
    for exe in BROWSERS:
        if not Path(exe).exists():
            continue
        for headless in ("--headless=new", "--headless"):
            ok = _run_quiet([exe, headless, "--disable-gpu", "--no-pdf-header-footer",
                             f"--print-to-pdf={pdf_file}", url], timeout=240)
            if ok and pdf_file.exists() and pdf_file.stat().st_size > 2000:
                return True
    return False


def render(pack_dir: Path, root: Path, pack: dict, parts: dict, sched: list[dict], budget: dict, page_links, media: str = "core") -> str:
    meta = pack.get("meta", {})
    pts = pack.get("points", [])
    A = [p for p in pts if p.get("level") == "A"]
    B = [p for p in pts if p.get("level") == "B"]
    AB = [p for p in pts if p.get("level") == "AB"]
    C = [p for p in pts if p.get("level") == "C"]
    title = f"{meta.get('course_short') or meta.get('course','')} · {meta.get('chapter','')} · 整理包"
    extras = "、".join(meta.get("extras") or []) or "无"
    used: set[str] = set()

    need_pages: set[int] = set()
    if media == "embed":
        scope = pts + list(pack.get("calc") or [])
    elif media == "core":
        scope = [p for p in pts if p.get("level") == "A"] + list(pack.get("calc") or [])
    else:
        scope = []
    for p in scope:
        for pg in (p.get("pages") or [])[:2]:
            need_pages.add(int(pg))
    slide_img = render_page_images(pack_dir, root, meta, need_pages)

    def page_html(p):
        out = []
        for t, h in page_links(p):
            pg = None
            for cand in (p.get("pages") or [])[:2]:
                if f"p{cand}" in t:
                    pg = int(cand)
                    break
            if pg is not None and pg in slide_img:
                out.append(f'<a href="#slide-p{pg}">{html.escape(t)}</a>')
            elif pg is not None and media != "link":
                out.append(f'<span class="note" title="该页未内嵌，请按页码翻原课件">{html.escape(t)}</span>')
            else:
                out.append(f'<a href="{html.escape(h)}" target="_blank">{html.escape(t)}</a>')
        return " ".join(out)

    a_cards = "".join(
        f'<div class="card"><div class="id">{html.escape(p["id"])} · A{i+1}</div>'
        f'<div class="tt"><a href="#a-{p["id"].lower()}">{html.escape(p.get("title",""))}</a></div>'
        f'<div class="meta">{html.escape(p.get("page",""))} ｜ {html.escape("、".join(p.get("forms") or []))}'
        f' ｜ {html.escape(p.get("quadrant",""))}</div>'
        f'<div class="links">{page_html(p)}</div></div>'
        for i, p in enumerate(A)
    )

    def linkify(html_text, items):
        """把 md 三列表的"可点击索引"列（内容为页码）替换成真链接。"""
        for p in items:
            pid = p["id"].lower()
            links = page_html(p)
            if not links:
                continue
            m = re.search(r'<tr id="bc-' + re.escape(pid) + r'">.*?</tr>', html_text, re.S)
            if not m:
                continue
            row = m.group(0)
            pg = html.escape(str(p.get("page", "")))
            new_row = row.replace(f"<td>{pg}</td>", f"<td style='white-space:nowrap'>{links}</td>", 1)
            if new_row == row:  # 页码写法不一致时，退回"追加链接"
                new_row = row.replace("</tr>", f"<td>{links}</td></tr>", 1)
            html_text = html_text.replace(row, new_row)
        return html_text

    calc_rows = "".join(
        f'<tr><td><a href="#calc-{t["id"].lower()}">{html.escape(t["id"])}</a></td>'
        f'<td>{html.escape(t.get("name",""))}</td>'
        f'<td>{html.escape("、".join(t.get("points") or []))}</td>'
        f'<td>{html.escape(t.get("page",""))}</td>'
        f'<td>{html.escape(t.get("trap",""))}</td>'
        f'<td>{page_html(t)}</td></tr>'
        for t in pack.get("calc", [])
    )

    sched_rows = "".join(
        f'<tr><td>{html.escape(s.get("seg",""))}</td><td><b>{s["min"]}</b> min</td>'
        f'<td>{html.escape(s.get("task",""))}</td><td>{html.escape(s.get("pass",""))}</td><td>☐</td></tr>'
        for s in sched
    )
    sched_total = sum(s["min"] for s in sched)

    qs = []
    for m in Q_RE.finditer(parts.get("selftest", "")):
        qs.append({"n": int(m.group(1)), "lv": m.group(2), "kid": m.group(3).strip()})
    q_chips = "".join(
        f'<a href="#q-{q["n"]}" style="margin:2px 4px;display:inline-block;font-size:12.5px">'
        f'Q{q["n"]}<span class="note">[{q["lv"]}]</span></a>'
        for q in qs
    )

    def strip_h1(md_text: str) -> str:
        return re.sub(r"^#\s+.*?\n", "", md_text, count=1)

    pids = {p["id"] for p in pts}
    body_bc = linkify(md_to_html(strip_h1(parts.get("bc", "")), used, pids), AB + B + C)
    srcs_meta = meta.get("sources") or []
    failed = []
    for s in srcs_meta:
        if not s.get("path") or s.get("kind") == "pdf":
            continue
        cand = pack_dir / "_课件" / (Path(s["path"]).stem + ".pdf")
        if not cand.exists():
            failed.append(s.get("label", s["path"]))
    ss_note = ("" if not failed else
               "<p class=\"note\">以下源文件未能转成 PDF，页码链接只打开原文件、不能跳页："
               + "、".join(failed) +
               "。装 PowerPoint（Windows）或 LibreOffice 后重跑脚本即可自动转；也可手工导出 1 页 1 张的 PDF 放到 "
               "<code>整理包/_课件/</code> 下。</p>")
    if slide_img:
        slides_html = "".join(
        f'<div class="slide" id="slide-p{pg}"><div class="slide-h">p{pg}'
        f'<a class="back" href="#sec-a">↑ 回 A 级</a><a class="back" href="#sec-bc">↑ 回索引</a></div>'
        f'<img src="{slide_img[pg]}" alt="课件 p{pg}"></div>'
        for pg in sorted(slide_img)
        )
        slides_section = ('<section id="sec-slides"><h2>课件页（点上面的页码即跳到这里）</h2>'
                          '<p class="note">这些页已内嵌进本文件，离线也能看。</p>'
                          + slides_html + '</section>')
    else:
        slides_section = ""
    body_detail = md_to_html(strip_h1(parts.get("detail", "")), used, pids)
    body_calc = md_to_html(strip_h1(parts.get("calc", "")), used, pids)
    body_sched = md_to_html(strip_h1(parts.get("schedule", "")), used, pids)
    body_test = md_to_html(strip_h1(parts.get("selftest", "")), used, pids)

    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body><div class="wrap">
<header>
<h1>{html.escape(title)}</h1>
<p class="sub">范围：{html.escape(meta.get("scope",""))} ｜ 附加要求：{html.escape(extras)}</p>
<p class="sub">入口 {html.escape(meta.get("entry","—"))} ｜ 生成于 {datetime.now():%Y-%m-%d %H:%M}</p>
<div class="kpi">
<span class="chip">A 级 <b>{len(A)}</b> 点</span>{f'<span class="chip">AB {len(AB)}</span>' if AB else ''}<span class="chip">B {len(B)}</span><span class="chip">C {len(C)}</span>
<span class="chip">可用 <b>{budget["M"]}</b> min（{budget["T"]} h）</span>
<span class="chip">汉字预算 <b>{budget["R"]}</b></span>
<span class="chip">时间表合计 {sched_total} min</span>
</div>
</header>
<nav><a href="#sec-a">A 级详解</a><a href="#sec-bc">B/C 索引</a><a href="#sec-calc">计算专项</a>
<a href="#sec-sched">时间表</a><a href="#sec-test">自测题</a><a href="#sec-slides">课件页</a><a href="#sec-src">原课件</a></nav>

<section id="sec-a"><h2>A 级速查（点题名进详解，点页码跳原课件）</h2>
<div class="cards">{a_cards}</div>
{ss_note}
<h2>正文：A 级详解</h2>
{body_detail}
</section>

<section id="sec-bc"><h2>AB / B / C 级可点击索引（三类分开）</h2>
<p class="note">每张表三列：知识点（含页码与考法）→ 关键点总结 → 可点击索引。A 级有详解，见上一节。</p>
{body_bc}
</section>

<section id="sec-calc"><h2>计算题型 · 公式 · 易错</h2>
<table><thead><tr><th>题型</th><th>名称</th><th>命中点</th><th>页码</th><th>最易错</th><th>跳转</th></tr></thead>
<tbody>{calc_rows}</tbody></table>
{body_calc}
</section>

<section id="sec-sched"><h2>复习时间表</h2>
<table><thead><tr><th>段</th><th>分钟</th><th>做什么</th><th>过关标准</th><th>✓</th></tr></thead>
<tbody>{sched_rows}</tbody></table>
{body_sched}
</section>

<section id="sec-test"><h2>自测题</h2>
<p class="note">先闭卷做，答案在文末。题目索引：</p>
<p>{q_chips}</p>
{body_test}
</section>

{slides_section}

<section id="sec-src"><h2>原课件</h2>
<table><thead><tr><th>标签</th><th>文件</th><th>页数</th><th>页码口径</th></tr></thead><tbody>
{"".join(f'<tr><td>{html.escape(s.get("label",""))}</td><td><a href="{html.escape(href_for(resolve_path(root, pack_dir, s["path"]), pack_dir.resolve()))}" target="_blank">{html.escape(s["path"])}</a></td><td>{s.get("pages","—")}</td><td>{html.escape(s.get("offset_note",""))}</td></tr>' for s in meta.get("sources", []) if s.get("path"))}
</tbody></table>
</section>

<footer>由 <code>exam-review-pack/scripts/build_pack.py</code> 生成 ｜ 内容以同目录 md 为准 ｜ 改完 md 请重跑脚本</footer>
</div></body></html>"""


# ---------------------------------------------------------------- 质量门
def qa(pack: dict, parts: dict, sched: list[dict], budget: dict) -> list[dict]:
    meta = pack.get("meta", {})
    pts = pack.get("points", [])
    A = [p for p in pts if p.get("level") == "A"]
    B = [p for p in pts if p.get("level") == "B"]
    AB = [p for p in pts if p.get("level") == "AB"]
    C = [p for p in pts if p.get("level") == "C"]
    n = len(pts) or 1
    detail, bc, calc, schedmd, test = (parts.get(k, "") for k in ("detail", "bc", "calc", "schedule", "selftest"))
    checks: list[dict] = []

    def add(name, ok, detail_txt, fix=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail_txt, "fix": fix})

    core = len(A) + len(AB)
    ratio = core / n
    add("核心档（A+AB）占比 20%–35%", 0.20 <= ratio <= 0.35,
        f"A{len(A)}+AB{len(AB)}={core}/{n} = {ratio:.1%}",
        "把 I 最低的 A 转 AB 或 B；时间不足时禁止删知识点，只降深度")
    add("AB 点都有关键点总结", all(str(p.get("summary") or "").strip() for p in AB),
        f"AB {len(AB)} 个" if AB else "无 AB 点",
        "AB 行必须有 summary（≤60 字的关键点），否则等于没写")
    add("A 点数 ≤ 12", len(A) <= 12, f"A={len(A)}", "降到 12 以内，降级理由写进 02")

    missing = [p["id"] for p in A if not re.search(rf"^##\s+A\d+\s*[·・]\s*{re.escape(p['id'])}\b", detail, re.M)]
    add("每个 A 点有详解卡", not missing, "缺：" + "、".join(missing) if missing else f"{len(A)} 张卡齐全",
        "按 `## A<n> · Kxx 标题` 补卡")

    nopage = [p["id"] for p in A if not str(p.get("page", "")).strip()]
    add("每个 A 点有页码", not nopage, "缺：" + "、".join(nopage) if nopage else "全有",
        "回解析结果查页锚点，不许编")

    noanchor = [p["id"] for p in A if not re.search(rf"(?<![a-z-]){re.escape(p['id'].lower())}\b", detail.lower())]
    add("A 点 ID 在正文可检索", not noanchor, "缺：" + "、".join(noanchor) if noanchor else "全有",
        "卡里要写出知识点 ID，脚本靠它建锚点")

    miss_bc = [p["id"] for p in AB + B + C if p["id"] not in bc]
    add("AB/B/C 每点在 02 出现", not miss_bc,
        "缺：" + "、".join(miss_bc) if miss_bc else f"{len(AB)+len(B)+len(C)} 点齐全",
        "一行一点，漏的补进 02 表")

    noforms = [p["id"] for p in pts if not (p.get("forms") or [])]
    add("每点有考法", not noforms, "缺：" + "、".join(noforms) if noforms else "全有", "forms 不能为空")

    nc = len(pack.get("calc", []))
    need_calc = any(p.get("has_calc") for p in A)
    add("计算题型 ≥ 3", nc >= 3 or (not need_calc and nc >= 1), f"{nc} 个题型",
        "本章确有计算点就必须 ≥3 个题型（读图/反推也算）")

    total = sum(s["min"] for s in sched)
    ok_t = abs(total - budget["M"]) <= max(5, 0.05 * budget["M"])
    add("时间表合计 = T×60（±5%）", ok_t, f"{total} min vs 预算 {budget['M']} min",
        "改 pack.json 的 schedule pct，让和=100")

    zh = sum(cjk_len(x) for x in (detail, bc, calc, schedmd))
    ok_w = zh <= budget["R"] * 1.05
    add("汉字不超预算（≤R×1.05）", ok_w, f"正文 {zh} 字 vs 预算 {budget['R']} 字",
        "先砍解释长段，再合并 B 点；不砍考点")

    per = {"01": cjk_len(detail), "02": cjk_len(bc), "03": cjk_len(calc), "04": cjk_len(schedmd)}
    add("各件字数有记录", True, " / ".join(f"{k}:{v}" for k, v in per.items()), "")

    qlist = [{"n": int(m.group(1)), "lv": m.group(2), "kid": m.group(3).strip()} for m in Q_RE.finditer(test)]
    need_q = max(8, int(math.ceil(0.25 * budget["M"] / 4)))
    add("题量达标", len(qlist) >= need_q, f"{len(qlist)} 题 ≥ {need_q}",
        "A 每点 1 题、B 每 2 点 1 题；不够就补")

    covered = {q["kid"].split("、")[0].strip() for q in qlist}
    a_ids = {p["id"] for p in A}
    cov = len(a_ids & covered) / len(a_ids) if a_ids else 0
    add("A 级覆盖率 ≥ 80%", cov >= 0.8, f"{cov:.0%}",
        "缺的 A 点各补 1 题；题干标 [A][Kxx]")

    nosrc = [q["n"] for q in qlist if not Q_SRC_RE.search(test.split(f'**Q{q["n"]}', 1)[-1].split("\n")[0])
             and "[自拟]" not in test.split(f'**Q{q["n"]}', 1)[-1].split("\n")[0]]
    add("每题有来源标注", len(nosrc) == 0, ("缺来源：" + "、".join(f"Q{x}" for x in nosrc)) if nosrc else "全有",
        "标（源：作业 Qx / 课件 pN），自编标 [自拟]")

    add("有放弃清单", "放弃清单" in bc, "02 内找到" if "放弃清单" in bc else "没找到",
        "02 末节必须有放弃清单 + 为什么不看也不亏")

    add("有必看原图清单", "原图" in bc, "02 内找到" if "原图" in bc else "没找到（本章若无纯图页可写'无'）",
        "把 [Unreadable] 页列进去")

    unread = meta.get("unreadable_pages") or []
    if unread:
        lost = [p for p in map(str, unread) if f"p{p}" not in bc]
        add("纯图页已列入原图清单", not lost, "缺：" + "、".join(lost) if lost else "全列", "补进必看原图清单")
    return checks


# ---------------------------------------------------------------- 主流程
def copy_sources(pack_dir: Path, root: Path, meta: dict) -> list[str]:
    """把课件快照到 整理包/_资料/，并把 sources[].path 改成包内相对路径。
    PPTX 顺手转成 PDF（1 张 1 页），这样索引页码在包内就能跳。"""
    import shutil as _sh
    changed = []
    dest = pack_dir / "_资料"
    dest.mkdir(parents=True, exist_ok=True)
    cache: dict = {}
    for src in meta.get("sources") or []:
        raw = src.get("path")
        if not raw:
            continue
        real = resolve_path(root, pack_dir, raw)
        if not real.exists():
            continue
        pdf = ensure_pdf(pack_dir, real, cache) if real.suffix.lower() in (".pptx", ".ppt") else None
        if pdf and pdf.exists():
            # 已经落在整理包里（_课件/）就直接复用，别复制第二份
            try:
                rel = pdf.resolve().relative_to(pack_dir.resolve())
                src["path"] = str(rel).replace("\\", "/")
                src["kind"] = "pdf"
                src["base"] = "pack"
                try:
                    import fitz
                    src["pages"] = fitz.open(str(pdf)).page_count
                except Exception:
                    pass
                changed.append(src["path"])
                continue
            except ValueError:
                pass
            target = dest / (real.stem + ".pdf")
            _sh.copy2(pdf, target)
            src["path"] = f"_资料/{target.name}"
            src["kind"] = "pdf"
            try:
                import fitz
                src["pages"] = fitz.open(str(target)).page_count
            except Exception:
                pass
        else:
            target = dest / real.name
            if target.resolve() != real.resolve():
                _sh.copy2(real, target)
            src["path"] = f"_资料/{target.name}"
            if real.suffix.lower() == ".pdf":
                src["kind"] = "pdf"
        src["base"] = "pack"
        changed.append(src["path"])
    return changed


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True, help="整理包目录（含 pack.json）")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--time", type=float, default=None)
    ap.add_argument("--exam-date", default=None)
    ap.add_argument("--root", default=None, help="sources[].path 的相对基准目录（缺省自动向上找）")
    ap.add_argument("--copy-sources", action="store_true",
                    help="把课件快照进 整理包/_资料/，让整理包脱离工作区也能用")
    ap.add_argument("--media", default="core", choices=["core", "embed", "link"],
                    help="课件页处理：core=只嵌 A+计算题型（默认，体积小）；embed=所有被引用页；link=不嵌、链原文件")
    ap.add_argument("--render", default="pdf", choices=["pdf", "html", "both"],
                    help="产出形态：pdf（默认，Edge 无头打印）/ html / both")
    args = ap.parse_args()

    pack_dir = Path(args.pack).resolve()
    pj = pack_dir / "pack.json"
    if not pj.exists():
        log(f"[x] 找不到 {pj}")
        return 1
    pack = json.loads(read(pj))
    meta = pack.setdefault("meta", {})
    meta.setdefault("time_hours", 4.0)
    if args.time:
        meta["time_hours"] = args.time
        write(pj, json.dumps(pack, ensure_ascii=False, indent=2))
    if args.exam_date:
        meta["exam_date"] = args.exam_date
        write(pj, json.dumps(pack, ensure_ascii=False, indent=2))

    sources_all = meta.get("sources") or []
    root = Path(args.root).resolve() if args.root else find_root(pack_dir, sources_all)
    budget = compute_budget(meta)
    files = pack.get("files") or {}
    names = {
        "detail": files.get("detail", "01_A级详解.md"),
        "bc": files.get("bc", "02_BC级索引.md"),
        "calc": files.get("calc", "03_计算专项.md"),
        "schedule": files.get("schedule", "04_时间表.md"),
        "selftest": files.get("selftest", "05_自测题.md"),
    }
    parts = {k: read(pack_dir / v) for k, v in names.items()}
    missing_files = [f"{k}:{v}" for k, v in names.items() if not (pack_dir / v).exists()]

    if args.copy_sources and not args.check_only:
        moved = copy_sources(pack_dir, root, meta)
        if moved:
            write(pj, json.dumps(pack, ensure_ascii=False, indent=2))
            log("课件快照：" + "、".join(moved))

    sched = schedule_minutes(pack.get("schedule") or [], budget["M"])
    if sched:
        pack["schedule"] = sched

    checks = qa(pack, parts, sched, budget)
    if missing_files:
        checks.insert(0, {"name": "五件套文件齐全", "ok": False, "detail": "缺：" + "、".join(missing_files),
                          "fix": "按 output-contract.md 建文件"})
    failed = [c for c in checks if not c["ok"]]

    # TOC 注入
    if not args.check_only:
        for k, v in names.items():
            p = pack_dir / v
            if p.exists():
                old = read(p)
                new = inject_toc(old)
                if new != old:
                    write(p, new)
        parts = {k: read(pack_dir / names[k]) for k in names}

    # 索引
    if not args.check_only:
        page_links = build_links(root, pack_dir, meta)
        html_text = render(pack_dir, root, pack, parts, sched, budget, page_links, media=args.media)
        html_path = pack_dir / "00_总索引.html"
        write(html_path, html_text)
        # 00_索引.md 里要指向真正交付的那个索引：PDF 成功才是 pdf，否则退回 html
        index_main = "00_总索引.html"
        if args.render in ("pdf", "both"):
            pdf_path = pack_dir / "00_总索引.pdf"
            if html_to_pdf(html_path, pdf_path):
                index_main = "00_总索引.pdf"
                size_mb = pdf_path.stat().st_size / 1024 / 1024
                pages = ""
                try:
                    import fitz
                    pages = f"，{fitz.open(str(pdf_path)).page_count} 页"
                except Exception:
                    pass
                PDF_SUMMARY = f"产出：00_总索引.pdf（{size_mb:.1f} MB{pages}，media={args.media}）"
                log(PDF_SUMMARY)
            else:
                log("[!] PDF 生成失败：找不到可用的 Edge/Chrome，或打印进程被环境拦截。已保留 HTML。")
                log("    修法：确认 msedge.exe 存在；或手工双击 HTML → Ctrl+P → 另存为 PDF")
            if args.render == "pdf":
                try:
                    html_path.unlink()
                except OSError:
                    pass

        A = [p for p in pack["points"] if p.get("level") == "A"]
        AB = [p for p in pack["points"] if p.get("level") == "AB"]
        B = [p for p in pack["points"] if p.get("level") == "B"]
        C = [p for p in pack["points"] if p.get("level") == "C"]
        extras = "、".join(meta.get("extras") or []) or "无"
        receipt = meta.get("receipt") or ""
        a_lines = "\n".join(
            f"| A{i+1} | [{p['id']} {p.get('title','')}]({names['detail']}#{slug('A'+str(i+1)+' · '+p['id']+' '+p.get('title',''))}) | {p.get('page','')} | {p.get('quadrant','')} | {p.get('minutes','')} min |"
            for i, p in enumerate(A)
        )
        md = f"""# {meta.get('course','')} · {meta.get('chapter','')} · 整理包索引

> 范围：{meta.get('scope','')} ｜ 预估复习 {budget["T"]} h ｜ 附加要求：{extras}
> 入口 {meta.get('entry','—')} ｜ 生成 {datetime.now():%Y-%m-%d %H:%M}
{f"> {receipt}" if receipt else ""}
> **先开 `{index_main}`**（可点、能跳课件页）；本文件给编辑器里用。

## 五件套

| 文件 | 作用 | 什么时候看 |
|---|---|---|
| [01_A级详解]({names['detail']}) | {len(A)} 张 A 卡：定义/理解链/公式/记忆锚/步骤/易错/自检 | 主力学习时间 |
| [02_BC级索引]({names['bc']}) | {len(AB)+len(B)+len(C)} 个 AB/B/C 点（三张表）+ 放弃清单 | 卡壳查漏、考前扫 |
| [03_计算专项]({names['calc']}) | {len(pack.get('calc', []))} 个题型 + 公式表 + 易错 | 练题前看公式表 |
| [04_时间表]({names['schedule']}) | {sum(s['min'] for s in sched)} min 时间盒 + 间隔重复 | 每次开始时 |
| [05_自测题]({names['selftest']}) | 闭卷做，答案在文末 | 学完立刻做 |

## A 级索引（{len(A)} 点，共 {sum(int(p.get('minutes') or 0) for p in A)} min）

| # | 知识点 | 页码 | 象限 | 预算 |
|---|---|---|---|---|
{a_lines}

## 预算账

- 可用 {budget["M"]} min ＝ 60 × {budget["T"]} h
- 汉字预算 R = {budget["R"]}（= 1700 × T），实际正文 {sum(cjk_len(parts[k]) for k in ('detail','bc','calc','schedule'))} 字
- 题量 {len(Q_RE.findall(parts['selftest']))} 道

## 下一步

1. 打开 `{index_main}`，先看 02 的放弃清单（别把它们读了）。
2. 按 04 的 ①→⑥ 走，每段结束在打卡框打勾。
3. 自测题错了才回 01 对应卡，不要重读全文。

---
*质量门报告见 `_QA报告.md`；改 md 后重跑 `python <skill>/scripts/build_pack.py --pack .`*
"""
        write(pack_dir / "00_索引.md", md)

    # 报告
    lines = [f"# 质量门报告 · {meta.get('course','')} {meta.get('chapter','')}", "",
             f"- 时间：{datetime.now():%Y-%m-%d %H:%M}",
             f"- 预算：T={budget['T']} h ｜ M={budget['M']} min ｜ R={budget['R']} 字",
             f"- 结论：**{'通过' if not failed else f'{len(failed)} 项未过'}**", "",
             "| 检查 | 结果 | 说明 | 修法 |", "|---|---|---|---|"]
    for c in checks:
        lines.append(f"| {c['name']} | {'✅' if c['ok'] else '❌'} | {c['detail']} | {c['fix']} |")
    write(pack_dir / "_QA报告.md", "\n".join(lines) + "\n")

    log(f"T={budget['T']} h  M={budget['M']} min  R={budget['R']} 字  A={len([p for p in pack['points'] if p.get('level')=='A'])}")
    for c in checks:
        log(("  ok   " if c["ok"] else "  FAIL ") + c["name"] + "  —  " + c["detail"] + ("" if c["ok"] else f"  ⇒ {c['fix']}"))
    log("")
    if not failed and "PDF_SUMMARY" in dir() or (not failed and "PDF_SUMMARY" in locals()):
        log(locals().get("PDF_SUMMARY", ""))
    log("通过" if not failed else f"{len(failed)} 项未过，见 _QA报告.md")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
