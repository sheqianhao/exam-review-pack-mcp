#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""exam-review-pack · MCP server（stdio 传输，零第三方依赖）

把「期末复习精编整理包」这套方法暴露成 MCP 工具 + 资源 + 提示词，任何支持 MCP 的客户端
（Claude Desktop、DSH、Cursor、Cline、Qwen Code、自建 Agent…）都能装：

    python server.py

协议：JSON-RPC 2.0，行分隔；stdout 只写协议，日志写 stderr。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

BUNDLE = Path(__file__).resolve().parent
SKILL = BUNDLE / "skills" / "exam-review-pack"
BUILD = SKILL / "scripts" / "build_pack.py"
SERVER_NAME = "exam-review-pack"
VERSION = (Path(__file__).resolve().parent / "VERSION").read_text(encoding="utf-8-sig").strip() if (Path(__file__).resolve().parent / "VERSION").exists() else "0.1.0"
PROTOCOL = "2025-06-18"

INSTRUCTIONS = """\
当用户要"整理/精编某章或某门课的复习资料"，并给出预估复习小时数时，按本服务器提供的
exam-review-pack 方法执行；先读资源 exam-review-pack://SKILL.md 获取完整规则。

必须遵守的六条：
1. 输入五项：目标（章/整课/页码区间）、资料、预估小时数 T、附加要求、考试日期。
   缺 T 只问一句"打算花几小时？"，不许默认。
2. 汉字预算 R = 1700 × T；A 级知识点 ≤ min(12, 0.6R/350)，且占比 20%–35%。
3. 每个知识点必须带页码（解析物理页序），不确定写"约 pN"，不许编。
4. 必须给放弃清单；每个 A 点必须有"记忆锚"（口诀/对比/推导/数量级/图/场景）+ 回忆路径。
5. 五件套文件：01_A级详解、02_BC级索引、03_计算专项、04_时间表、05_自测题，
   外加 pack.json；写完调用工具 build_pack 生成可点击索引并跑 17 项质量门。
6. 自测题每题标来源（作业题号/课件页/自拟）；答案键不可信，冲突按课件。
7. 索引产物是 PDF（00_总索引.pdf），不是 HTML；体积用 build_pack 的 media 参数切（core 默认）。

工具：budget（算预算）、scaffold_pack（建 pack.json 骨架）、build_pack（生成索引+质检）、
check_pack（只质检）。资源：SKILL.md、references/*、README.md。"""

# ---------------------------------------------------------------- 工具实现
def budget(time_hours: float) -> str:
    t = float(time_hours)
    r = round(1700 * t)
    m = round(60 * t)
    cap = min(12, max(1, int(0.6 * r / 350)))
    seg = {"A 详解": 0.45, "计算专项": 0.20, "自测": 0.20, "索引": 0.05, "原图": 0.05, "收口": 0.05}
    rows = "\n".join(f"| {k} | {max(5, round(v*m/5)*5)} min |" for k, v in seg.items())
    return (
        f"T = {t} h\n"
        f"- 分钟预算 M = {m} min（60 × T）\n"
        f"- 汉字预算 R = {r} 字（1700 × T）\n"
        f"- A 点数上限 = {cap}（min(12, 0.6R/350)）\n\n"
        f"| 段 | 分钟 |\n|---|---|\n{rows}\n\n"
        f"字数分配：01 详解 60%（每点 250–600 字）｜02 索引 12%｜03 计算 22%｜04 时间表 6%｜题解 5%\n"
        f"题量下限 = max(8, 0.25 × {m} / 4) = {max(8, int(0.25*m/4 + 0.999))} 道"
    )


def _run_build(pack_dir: str, root: str | None, check_only: bool, time: float | None,
               media: str | None = None, render: str | None = None) -> tuple[bool, str]:
    if not BUILD.exists():
        return False, f"找不到 build_pack.py：{BUILD}"
    cmd = [sys.executable, str(BUILD), "--pack", pack_dir]
    if root:
        cmd += ["--root", root]
    if check_only:
        cmd.append("--check-only")
    if time:
        cmd += ["--time", str(time)]
    if media:
        cmd += ["--media", media]
    if render and not check_only:
        cmd += ["--render", render]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except Exception as e:  # noqa: BLE001
        return False, f"运行失败：{e}"
    out = (p.stdout or "").strip()
    err = (p.stderr or "").strip()
    text = out + (("\n[stderr]\n" + err) if err else "")
    return p.returncode == 0, f"exit={p.returncode}\n\n{text}"


def scaffold_pack(course: str, chapter: str, scope: str, time_hours: float,
                  extras=None, pack_dir: str | None = None, force: bool = False,
                  files=None) -> str:
    target = Path(pack_dir) if pack_dir else Path.cwd() / "整理包"
    target.mkdir(parents=True, exist_ok=True)
    pj = target / "pack.json"
    if pj.exists() and not force:
        return f"{pj} 已存在；如需覆盖请传 force=true。"
    srcs = [{"label": "课件", "path": "", "kind": "pdf", "pages": 0,
             "page_mode": "pN", "offset_note": "pN = PDF 第N页"}]
    if files:
        kind_map = {".pdf": "pdf", ".pptx": "pptx", ".ppt": "pptx", ".docx": "md",
                    ".md": "md", ".txt": "md"}
        srcs = []
        for i, f in enumerate(files):
            ext = Path(f).suffix.lower()
            srcs.append({"label": Path(f).stem if i else "课件", "path": str(f),
                         "kind": kind_map.get(ext, "md"), "pages": 0,
                         "page_mode": "pN", "offset_note": "绝对路径；构建时自动转 PDF/快照"})
    data = {
        "meta": {
            "course": course, "course_short": course[:2], "chapter": chapter,
            "scope": scope, "scope_note": "", "time_hours": float(time_hours),
            "exam_date": "", "extras": list(extras or []), "entry": "B",
            "reused_from": "", "receipt": "",
            "sources": srcs,
            "unreadable_pages": [], "courseware_errors": [],
        },
        "points": [],
        "calc": [],
        "schedule": [
            {"seg": "①", "pct": 5, "task": "读索引 + 放弃清单", "pass": "说出本章考哪几类题"},
            {"seg": "②", "pct": 45, "task": "A 详解精读 + 默写", "pass": "白纸写出 ≥80% 定义与公式"},
            {"seg": "③", "pct": 20, "task": "计算专项各题型 1 道", "pass": "公式默写、单位不错"},
            {"seg": "④", "pct": 20, "task": "自测题闭卷", "pass": "选择/判断 ≥80%"},
            {"seg": "⑤", "pct": 5, "task": "必看原图回看", "pass": "每张图能口述作用"},
            {"seg": "⑥", "pct": 5, "task": "易错对照 + 错题", "pass": "易错口径全过"},
        ],
        "files": {"detail": "01_A级详解.md", "bc": "02_BC级索引.md", "calc": "03_计算专项.md",
                  "schedule": "04_时间表.md", "selftest": "05_自测题.md"},
    }
    pj.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return (f"已写入 {pj}\n下一步：填 sources[].path与 points[]，"
            f"再写 5 个 md，最后调用 build_pack。")



# ---------------------------------------------------------------- 资料读取
def _iter_files(targets: list[str]) -> list[Path]:
    out: list[Path] = []
    for t in targets:
        p = Path(t).expanduser()
        if p.is_dir():
            out.extend(sorted(x for x in p.rglob("*") if x.suffix.lower() in
                              (".pdf", ".pptx", ".ppt", ".docx", ".md", ".txt", ".xlsx")))
        elif p.is_file():
            out.append(p)
    seen, uniq = set(), []
    for f in out:
        k = str(f.resolve()).lower()
        if k not in seen:
            seen.add(k)
            uniq.append(f)
    return uniq


def _extract(f: Path, page_from: int = 1, page_to: int = 0) -> tuple[str, int]:
    """返回 (文本, 页/张数)。page_to=0 表示到末尾；文本会被截断到 20000 字符。"""
    suf = f.suffix.lower()
    texts: list[str] = []
    total = 0
    if suf == ".pdf":
        import fitz  # PyMuPDF
        d = fitz.open(str(f))
        total = d.page_count
        end = page_to or total
        for i in range(max(1, page_from), min(end, total) + 1):
            texts.append(f"--- p{i} ---\n" + d[i - 1].get_text())
    elif suf in (".pptx", ".ppt") and suf == ".pptx":
        from pptx import Presentation
        prs = Presentation(str(f))
        total = len(prs.slides)
        end = page_to or total
        for i, slide in enumerate(prs.slides, 1):
            if i < page_from or i > end:
                continue
            buf = []
            for sh in slide.shapes:
                if sh.has_text_frame and sh.text_frame.text.strip():
                    buf.append(sh.text_frame.text.strip())
            texts.append(f"--- p{i} ---\n" + "\n".join(buf))
    elif suf == ".docx":
        from docx import Document
        doc = Document(str(f))
        total = 1
        parts = [pp.text for pp in doc.paragraphs if pp.text.strip()]
        for t in doc.tables:
            for row in t.rows:
                parts.append(" | ".join(c.text.strip() for c in row.cells))
        texts.append("\n".join(parts))
    elif suf == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(str(f), data_only=True)
        total = len(wb.sheetnames)
        for name in wb.sheetnames:
            ws = wb[name]
            rows = []
            for r in ws.iter_rows(values_only=True):
                if any(c is not None for c in r):
                    rows.append(" | ".join("" if c is None else str(c) for c in r))
            texts.append(f"--- sheet {name} ---\n" + "\n".join(rows))
    else:
        total = 1
        texts.append(f.read_text(encoding="utf-8-sig", errors="replace"))
    body = "\n".join(texts)
    return body[:20000], total


def ingest(targets: list[str]) -> str:
    files = _iter_files(targets)
    if not files:
        return "没有找到可读文件（支持 pdf / pptx / docx / md / txt / xlsx）。"
    rows, total_pages = [], 0
    for f in files:
        try:
            text, pages = _extract(f, 1, 1)   # 只取首页判断可用性，不整本读
            chars = len(text)
            ok = "是" if chars > 20 else "否（可能是扫描件/纯图页）"
            total_pages += pages
        except ModuleNotFoundError as e:
            need = {"fitz": "pip install pymupdf", "pptx": "pip install python-pptx",
                    "docx": "pip install python-docx", "openpyxl": "pip install openpyxl"}.get(
                        (e.name or "").split(".")[0], "pip install " + (e.name or "该库"))
            pages, chars, ok = 0, 0, f"缺库 {e.name}（{need}）"
        except Exception as e:  # noqa: BLE001
            pages, chars, ok = 0, 0, f"读取失败：{type(e).__name__}"
        rows.append(f"| {f.name} | {f.suffix.lower()} | {pages or '—'} | {ok} | {f} |")
    return ("共 " + str(len(files)) + " 个文件、约 " + str(total_pages) + " 页/张。\n\n"
            "| 文件 | 类型 | 页/张 | 首页有文字 | 路径 |\n|---|---|---|---|---|\n"
            + "\n".join(rows)
            + "\n\n下一步：按页段调 extract_source(path, page_from, page_to) 逐段读；"
              "扫描件（首页无文字）要先 OCR，或改走 MinerU。")


# ---------------------------------------------------------------- 元数据
TOOLS = [
    {
        "name": "budget",
        "description": "按预估小时数 T 算出：分钟预算 M、汉字预算 R、A 点数上限、各段分钟、题量下限。写任何正文前先调它。",
        "inputSchema": {"type": "object", "properties": {
            "time_hours": {"type": "number", "description": "预估复习小时数，如 4"}},
            "required": ["time_hours"]},
    },
    {
        "name": "scaffold_pack",
        "description": "在指定目录生成 pack.json 骨架（含默认时间表与文件清单），避免手写 JSON 出错。",
        "inputSchema": {"type": "object", "properties": {
            "course": {"type": "string"}, "chapter": {"type": "string"},
            "scope": {"type": "string", "description": "如 p1–p49（全册）"},
            "time_hours": {"type": "number"}, "extras": {"type": "array", "items": {"type": "string"}},
            "pack_dir": {"type": "string", "description": "整理包目录，缺省 ./整理包"},
            "files": {"type": "array", "items": {"type": "string"},
                      "description": "零散资料的文件/目录列表（可为绝对路径）；不给则留空的课件占位"},
            "force": {"type": "boolean"}}, "required": ["course", "chapter", "scope", "time_hours"]},
    },
    {
        "name": "build_pack",
        "description": "生成 00_总索引.pdf（默认，Edge/Chrome 无头打印）、注入 TOC，并跑 17 项质量门。"
                       "体积用 media 控制：link≈1.6MB（不嵌图）/ core≈2.0MB（默认，只嵌 A 级+计算题的课件页）/ embed≈3.3MB（全嵌）。"
                       "交付时报告 00_总索引.pdf 及其体积，不要报 HTML。",
        "inputSchema": {"type": "object", "properties": {
            "pack_dir": {"type": "string", "description": "含 pack.json 的整理包目录"},
            "root": {"type": "string", "description": "sources[].path 的相对基准目录；缺省自动向上找"},
            "time": {"type": "number", "description": "覆盖小时数后重算"},
            "media": {"type": "string", "enum": ["core", "embed", "link"],
                      "description": "课件页：core=只嵌 A+计算题（默认，推荐）；embed=全嵌；link=只链原文件（体积最小，整门课用）"},
            "render": {"type": "string", "enum": ["pdf", "html", "both"],
                       "description": "产出：pdf（默认）/ html / both"}},
            "required": ["pack_dir"]},
    },
    {
        "name": "ingest",
        "description": "批量清点资料：给目录或文件列表，返回每个文件的类型、页/张数、首页是否有文字层、绝对路径。用于'让 AI 把所有 PPT/PDF/Word/MD 先过一遍'的第一步。",
        "inputSchema": {"type": "object", "properties": {
            "paths": {"type": "array", "items": {"type": "string"},
                      "description": "目录或文件路径列表，如 ['E:/资料/第4章', 'E:/资料/作业4.md']"}},
            "required": ["paths"]},
    },
    {
        "name": "extract_source",
        "description": "读某个文件的指定页段（PDF 按物理页 pN，PPTX 按第 N 张），返回带页标的纯文本。分批调用即可覆盖整本。",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"},
            "page_from": {"type": "integer", "description": "起始页/张，默认 1"},
            "page_to": {"type": "integer", "description": "结束页/张，默认到末尾"}},
            "required": ["path"]},
    },
    {
        "name": "check_pack",
        "description": "只跑质量门，不写任何文件。用于改完 md 后快速验证。",
        "inputSchema": {"type": "object", "properties": {
            "pack_dir": {"type": "string"}, "root": {"type": "string"}, "time": {"type": "number"}},
            "required": ["pack_dir"]},
    },
]

RESOURCES = [
    {"uri": "exam-review-pack://SKILL.md", "name": "SKILL.md", "mimeType": "text/markdown",
     "description": "主流程：输入卡、入口判定、12 条硬规则、六步流水线、预算公式、质量门"},
    {"uri": "exam-review-pack://references/output-contract.md", "name": "output-contract.md",
     "mimeType": "text/markdown", "description": "五件套逐栏模板 + pack.json 字段纪律（写正文前必读）"},
    {"uri": "exam-review-pack://references/scoring.md", "name": "scoring.md",
     "mimeType": "text/markdown", "description": "两维度评分卡、自适应权重、三种资料形态口径"},
    {"uri": "exam-review-pack://references/budget-and-schedule.md", "name": "budget-and-schedule.md",
     "mimeType": "text/markdown", "description": "R=1700×T 推导、四档模板、间隔重复、砍单顺序"},
    {"uri": "exam-review-pack://references/clickable-index.md", "name": "clickable-index.md",
     "mimeType": "text/markdown", "description": "锚点规则、PDF/PPTX/4拼1 跳页口径"},
    {"uri": "exam-review-pack://references/extra-requests.md", "name": "extra-requests.md",
     "mimeType": "text/markdown", "description": "14 种附加要求 → 具体改动"},
    {"uri": "exam-review-pack://README.md", "name": "README.md", "mimeType": "text/markdown",
     "description": "安装与用法说明"},
]

PROMPTS = [{
    "name": "review_pack",
    "description": "生成期末复习精编整理包（五件套）。传入目标章节与小时数，返回一段可直接执行的任务说明。",
    "arguments": [
        {"name": "target", "description": "如 材测 第4章 热分析 / 整门课", "required": True},
        {"name": "hours", "description": "预估复习小时数，如 4", "required": True},
        {"name": "extras", "description": "附加要求，如 只看计算、可带公式表", "required": False},
        {"name": "files", "description": "资料路径或上传文件名", "required": False},
    ],
}]


def resource_map() -> dict[str, Path]:
    m = {"exam-review-pack://SKILL.md": SKILL / "SKILL.md",
         "exam-review-pack://README.md": SKILL / "README.md"}
    ref = SKILL / "references"
    if ref.is_dir():
        for p in sorted(ref.glob("*.md")):
            m[f"exam-review-pack://references/{p.name}"] = p
    return m


def read_resource(uri: str) -> tuple[bool, str]:
    p = resource_map().get(uri)
    if not p or not p.exists():
        return False, f"未知资源：{uri}"
    return True, p.read_text(encoding="utf-8-sig")


# ---------------------------------------------------------------- 协议分发
def ok(mid, result):
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def err(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def handle(msg: dict):
    mid = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    if method == "initialize":
        return ok(mid, {
            "protocolVersion": params.get("protocolVersion") or PROTOCOL,
            "capabilities": {"tools": {"listChanged": False},
                             "resources": {"subscribe": False, "listChanged": False},
                             "prompts": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": VERSION},
            "instructions": INSTRUCTIONS,
        })
    if method == "ping":
        return ok(mid, {})
    if method == "tools/list":
        return ok(mid, {"tools": TOOLS})
    if method == "resources/list":
        return ok(mid, {"resources": RESOURCES})
    if method == "resources/read":
        good, text = read_resource(params.get("uri", ""))
        if not good:
            return err(mid, -32602, text)
        return ok(mid, {"contents": [{"uri": params["uri"], "mimeType": "text/markdown", "text": text}]})
    if method == "prompts/list":
        return ok(mid, {"prompts": PROMPTS})
    if method == "prompts/get":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name != "review_pack":
            return err(mid, -32602, f"未知提示词：{name}")
        body = (SKILL / "SKILL.md").read_text(encoding="utf-8-sig")
        extra = f"，附加要求：{args['extras']}" if args.get("extras") else ""
        files = f"\n资料：{args['files']}" if args.get("files") else ""
        text = (f"目标：{args.get('target','（未指定）')}；预估复习 {args.get('hours','（未指定）')} 小时{extra}。{files}\n\n"
                f"请按下面的 SKILL.md 执行；需要细节时读 references/ 里对应文件。\n\n---\n\n{body}")
        return ok(mid, {"description": "期末复习整理包任务说明", "messages": [
            {"role": "user", "content": {"type": "text", "text": text}}]})
    if method == "tools/call":
        name = params.get("name")
        a = params.get("arguments") or {}
        try:
            if name == "budget":
                return ok(mid, {"content": [{"type": "text", "text": budget(a["time_hours"])}]})
            if name == "scaffold_pack":
                return ok(mid, {"content": [{"type": "text", "text": scaffold_pack(
                    a["course"], a["chapter"], a["scope"], a["time_hours"],
                    a.get("extras"), a.get("pack_dir"), bool(a.get("force")),
                    a.get("files"))}]})
            if name == "ingest":
                return ok(mid, {"content": [{"type": "text", "text": ingest(a.get("paths") or [])}]})
            if name == "extract_source":
                f = Path(a["path"]).expanduser()
                if not f.is_file():
                    return ok(mid, {"content": [{"type": "text", "text": f"文件不存在：{f}"}], "isError": True})
                text, pages = _extract(f, int(a.get("page_from") or 1), int(a.get("page_to") or 0))
                head = f"{f.name}：共 {pages} 页/张，本次返回 {len(text)} 字符\n\n"
                return ok(mid, {"content": [{"type": "text", "text": head + text}]})
            if name in ("build_pack", "check_pack"):
                good, text = _run_build(a["pack_dir"], a.get("root"),
                                        name == "check_pack", a.get("time"),
                                        a.get("media"), a.get("render"))
                return ok(mid, {"content": [{"type": "text", "text": text}], "isError": not good})
            return err(mid, -32602, f"未知工具：{name}")
        except KeyError as e:
            return err(mid, -32602, f"缺少参数：{e}")
        except Exception as e:  # noqa: BLE001
            return ok(mid, {"content": [{"type": "text", "text": f"执行出错：{e}"}], "isError": True})

    if mid is None:
        return None  # 通知类消息不回复
    return err(mid, -32601, f"不支持的方法：{method}")


def main() -> int:
    log(f"[{SERVER_NAME}] MCP server 已启动 · {SKILL}")
    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            send(err(None, -32700, f"JSON 解析失败：{e}"))
            continue
        batch = msg if isinstance(msg, list) else [msg]
        replies = [r for r in (handle(m) for m in batch if isinstance(m, dict)) if r]
        for r in replies:
            send(r)
    return 0


def send(obj) -> None:
    sys.stdout.buffer.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- 元数据
TOOLS = [
    {
        "name": "budget",
        "description": "按预估小时数 T 算出：分钟预算 M、汉字预算 R、A 点数上限、各段分钟、题量下限。写任何正文前先调它。",
        "inputSchema": {"type": "object", "properties": {
            "time_hours": {"type": "number", "description": "预估复习小时数，如 4"}},
            "required": ["time_hours"]},
    },
    {
        "name": "scaffold_pack",
        "description": "在指定目录生成 pack.json 骨架（含默认时间表与文件清单），避免手写 JSON 出错。",
        "inputSchema": {"type": "object", "properties": {
            "course": {"type": "string"}, "chapter": {"type": "string"},
            "scope": {"type": "string", "description": "如 p1–p49（全册）"},
            "time_hours": {"type": "number"}, "extras": {"type": "array", "items": {"type": "string"}},
            "pack_dir": {"type": "string", "description": "整理包目录，缺省 ./整理包"},
            "files": {"type": "array", "items": {"type": "string"},
                      "description": "零散资料的文件/目录列表（可为绝对路径）；不给则留空的课件占位"},
            "force": {"type": "boolean"}}, "required": ["course", "chapter", "scope", "time_hours"]},
    },
    {
        "name": "build_pack",
        "description": "生成 00_总索引.pdf（默认，Edge/Chrome 无头打印）、注入 TOC，并跑 17 项质量门。"
                       "体积用 media 控制：link≈1.6MB（不嵌图）/ core≈2.0MB（默认，只嵌 A 级+计算题的课件页）/ embed≈3.3MB（全嵌）。"
                       "交付时报告 00_总索引.pdf 及其体积，不要报 HTML。",
        "inputSchema": {"type": "object", "properties": {
            "pack_dir": {"type": "string", "description": "含 pack.json 的整理包目录"},
            "root": {"type": "string", "description": "sources[].path 的相对基准目录；缺省自动向上找"},
            "time": {"type": "number", "description": "覆盖小时数后重算"},
            "media": {"type": "string", "enum": ["core", "embed", "link"],
                      "description": "课件页：core=只嵌 A+计算题（默认，推荐）；embed=全嵌；link=只链原文件（体积最小，整门课用）"},
            "render": {"type": "string", "enum": ["pdf", "html", "both"],
                       "description": "产出：pdf（默认）/ html / both"}},
            "required": ["pack_dir"]},
    },
    {
        "name": "ingest",
        "description": "批量清点资料：给目录或文件列表，返回每个文件的类型、页/张数、首页是否有文字层、绝对路径。用于'让 AI 把所有 PPT/PDF/Word/MD 先过一遍'的第一步。",
        "inputSchema": {"type": "object", "properties": {
            "paths": {"type": "array", "items": {"type": "string"},
                      "description": "目录或文件路径列表，如 ['E:/资料/第4章', 'E:/资料/作业4.md']"}},
            "required": ["paths"]},
    },
    {
        "name": "extract_source",
        "description": "读某个文件的指定页段（PDF 按物理页 pN，PPTX 按第 N 张），返回带页标的纯文本。分批调用即可覆盖整本。",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"},
            "page_from": {"type": "integer", "description": "起始页/张，默认 1"},
            "page_to": {"type": "integer", "description": "结束页/张，默认到末尾"}},
            "required": ["path"]},
    },
    {
        "name": "check_pack",
        "description": "只跑质量门，不写任何文件。用于改完 md 后快速验证。",
        "inputSchema": {"type": "object", "properties": {
            "pack_dir": {"type": "string"}, "root": {"type": "string"}, "time": {"type": "number"}},
            "required": ["pack_dir"]},
    },
]

RESOURCES = [
    {"uri": "exam-review-pack://SKILL.md", "name": "SKILL.md", "mimeType": "text/markdown",
     "description": "主流程：输入卡、入口判定、12 条硬规则、六步流水线、预算公式、质量门"},
    {"uri": "exam-review-pack://references/output-contract.md", "name": "output-contract.md",
     "mimeType": "text/markdown", "description": "五件套逐栏模板 + pack.json 字段纪律（写正文前必读）"},
    {"uri": "exam-review-pack://references/scoring.md", "name": "scoring.md",
     "mimeType": "text/markdown", "description": "两维度评分卡、自适应权重、三种资料形态口径"},
    {"uri": "exam-review-pack://references/budget-and-schedule.md", "name": "budget-and-schedule.md",
     "mimeType": "text/markdown", "description": "R=1700×T 推导、四档模板、间隔重复、砍单顺序"},
    {"uri": "exam-review-pack://references/clickable-index.md", "name": "clickable-index.md",
     "mimeType": "text/markdown", "description": "锚点规则、PDF/PPTX/4拼1 跳页口径"},
    {"uri": "exam-review-pack://references/extra-requests.md", "name": "extra-requests.md",
     "mimeType": "text/markdown", "description": "14 种附加要求 → 具体改动"},
    {"uri": "exam-review-pack://README.md", "name": "README.md", "mimeType": "text/markdown",
     "description": "安装与用法说明"},
]

PROMPTS = [{
    "name": "review_pack",
    "description": "生成期末复习精编整理包（五件套）。传入目标章节与小时数，返回一段可直接执行的任务说明。",
    "arguments": [
        {"name": "target", "description": "如 材测 第4章 热分析 / 整门课", "required": True},
        {"name": "hours", "description": "预估复习小时数，如 4", "required": True},
        {"name": "extras", "description": "附加要求，如 只看计算、可带公式表", "required": False},
        {"name": "files", "description": "资料路径或上传文件名", "required": False},
    ],
}]


def resource_map() -> dict[str, Path]:
    m = {"exam-review-pack://SKILL.md": SKILL / "SKILL.md",
         "exam-review-pack://README.md": SKILL / "README.md"}
    ref = SKILL / "references"
    if ref.is_dir():
        for p in sorted(ref.glob("*.md")):
            m[f"exam-review-pack://references/{p.name}"] = p
    return m


def read_resource(uri: str) -> tuple[bool, str]:
    p = resource_map().get(uri)
    if not p or not p.exists():
        return False, f"未知资源：{uri}"
    return True, p.read_text(encoding="utf-8-sig")


# ---------------------------------------------------------------- 协议分发
def ok(mid, result):
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def err(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def handle(msg: dict):
    mid = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}

    if method == "initialize":
        return ok(mid, {
            "protocolVersion": params.get("protocolVersion") or PROTOCOL,
            "capabilities": {"tools": {"listChanged": False},
                             "resources": {"subscribe": False, "listChanged": False},
                             "prompts": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": VERSION},
            "instructions": INSTRUCTIONS,
        })
    if method == "ping":
        return ok(mid, {})
    if method == "tools/list":
        return ok(mid, {"tools": TOOLS})
    if method == "resources/list":
        return ok(mid, {"resources": RESOURCES})
    if method == "resources/read":
        good, text = read_resource(params.get("uri", ""))
        if not good:
            return err(mid, -32602, text)
        return ok(mid, {"contents": [{"uri": params["uri"], "mimeType": "text/markdown", "text": text}]})
    if method == "prompts/list":
        return ok(mid, {"prompts": PROMPTS})
    if method == "prompts/get":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name != "review_pack":
            return err(mid, -32602, f"未知提示词：{name}")
        body = (SKILL / "SKILL.md").read_text(encoding="utf-8-sig")
        extra = f"，附加要求：{args['extras']}" if args.get("extras") else ""
        files = f"\n资料：{args['files']}" if args.get("files") else ""
        text = (f"目标：{args.get('target','（未指定）')}；预估复习 {args.get('hours','（未指定）')} 小时{extra}。{files}\n\n"
                f"请按下面的 SKILL.md 执行；需要细节时读 references/ 里对应文件。\n\n---\n\n{body}")
        return ok(mid, {"description": "期末复习整理包任务说明", "messages": [
            {"role": "user", "content": {"type": "text", "text": text}}]})
    if method == "tools/call":
        name = params.get("name")
        a = params.get("arguments") or {}
        try:
            if name == "budget":
                return ok(mid, {"content": [{"type": "text", "text": budget(a["time_hours"])}]})
            if name == "scaffold_pack":
                return ok(mid, {"content": [{"type": "text", "text": scaffold_pack(
                    a["course"], a["chapter"], a["scope"], a["time_hours"],
                    a.get("extras"), a.get("pack_dir"), bool(a.get("force")),
                    a.get("files"))}]})
            if name == "ingest":
                return ok(mid, {"content": [{"type": "text", "text": ingest(a.get("paths") or [])}]})
            if name == "extract_source":
                f = Path(a["path"]).expanduser()
                if not f.is_file():
                    return ok(mid, {"content": [{"type": "text", "text": f"文件不存在：{f}"}], "isError": True})
                text, pages = _extract(f, int(a.get("page_from") or 1), int(a.get("page_to") or 0))
                head = f"{f.name}：共 {pages} 页/张，本次返回 {len(text)} 字符\n\n"
                return ok(mid, {"content": [{"type": "text", "text": head + text}]})
            if name in ("build_pack", "check_pack"):
                good, text = _run_build(a["pack_dir"], a.get("root"),
                                        name == "check_pack", a.get("time"),
                                        a.get("media"), a.get("render"))
                return ok(mid, {"content": [{"type": "text", "text": text}], "isError": not good})
            return err(mid, -32602, f"未知工具：{name}")
        except KeyError as e:
            return err(mid, -32602, f"缺少参数：{e}")
        except Exception as e:  # noqa: BLE001
            return ok(mid, {"content": [{"type": "text", "text": f"执行出错：{e}"}], "isError": True})

    if mid is None:
        return None  # 通知类消息不回复
    return err(mid, -32601, f"不支持的方法：{method}")


def main() -> int:
    log(f"[{SERVER_NAME}] MCP server 已启动 · {SKILL}")
    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            send(err(None, -32700, f"JSON 解析失败：{e}"))
            continue
        batch = msg if isinstance(msg, list) else [msg]
        replies = [r for r in (handle(m) for m in batch if isinstance(m, dict)) if r]
        for r in replies:
            send(r)
    return 0


def send(obj) -> None:
    sys.stdout.buffer.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
