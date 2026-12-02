#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""exam-review-pack · 一键安装器（MCP，跨客户端）

探测本机已装的 MCP 客户端，把 server.py 写进它们的配置；以后装了新 AI，重跑一次即可。

    python install.py                          # 只显示计划
    python install.py --write                  # 写入（先备份 .bak-时间戳）
    python install.py --write --uninstall      # 移除
    python install.py --config <路径> --format json|toml|dsh --write   # 手动指定任何客户端
    python install.py --print                  # 只打印条目（贴到任意客户端）
    python install.py --home <dir> --write     # 隔离根目录（测试）
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

SERVER_ID = "exam-review-pack"
BUNDLE = Path(__file__).resolve().parent
SERVER = BUNDLE / "server.py"
PY = sys.executable


# ---------------------------------------------------------------- 已知客户端
def candidates(home: Path, isolated: bool) -> list[dict]:
    appdata = (home / "AppData" / "Roaming") if isolated else Path(
        os.environ.get("APPDATA") or (home / "AppData" / "Roaming"))
    dsh = (home / ".dsh") if isolated else Path(os.environ.get("DSH_HOME") or (home / ".dsh"))
    out = [
        {"name": "Claude Desktop", "fmt": "json", "key": "mcpServers",
         "path": appdata / "Claude" / "claude_desktop_config.json"},
        {"name": "Claude Code", "fmt": "json", "key": "mcpServers",
         "path": home / ".claude.json"},
        {"name": "Cursor", "fmt": "json", "key": "mcpServers",
         "path": home / ".cursor" / "mcp.json"},
        {"name": "Windsurf", "fmt": "json", "key": "mcpServers",
         "path": home / ".codeium" / "windsurf" / "mcp_config.json"},
        {"name": "Qwen Code", "fmt": "json", "key": "mcpServers",
         "path": home / ".qwen" / "settings.json"},
        {"name": "Gemini CLI", "fmt": "json", "key": "mcpServers",
         "path": home / ".gemini" / "settings.json"},
        {"name": "Codex CLI", "fmt": "toml", "path": home / ".codex" / "config.toml"},
    ]
    for ext, label in (("saoudrizwan.claude-dev", "Cline"), ("rooveterinaryinc.roo-cline", "Roo Code")):
        out.append({"name": f"VS Code · {label}", "fmt": "json", "key": "mcpServers",
                    "path": appdata / "Code" / "User" / "globalStorage" / ext / "settings" / "cline_mcp_settings.json"})
    prof = dsh / "profiles"
    if prof.is_dir():
        for p in sorted(prof.iterdir()):
            yml = p / "cordis.patch.yml"
            if yml.exists():
                out.append({"name": f"DeepSeek Harness · {p.name}", "fmt": "dsh", "path": yml})
    for c in out:
        c["exists"] = Path(c["path"]).exists()
        c["parent_exists"] = Path(c["path"]).parent.exists()
    return out


def entry() -> dict:
    return {"command": PY, "args": [str(SERVER)], "env": {"PYTHONIOENCODING": "utf-8"}}


def dsh_block() -> str:
    """DSH 的 profile 补丁层：新增行必须包在 - insert: 列表里；
    裸 `- id:` 只会"覆盖已有行"，对新 id 会被静默忽略（0.3.1 修）。"""
    return (
        "# exam-review-pack MCP（install.py 写入；删除本段即卸载）\n"
        "- insert:\n"
        f"    - id: mcp-{SERVER_ID}\n"
        "      name: '@deepseek-ai/dsh-mcp-client'\n"
        "      config:\n"
        "        transport: stdio\n"
        f"        serverName: {SERVER_ID}\n"
        f"        command: '{PY}'\n"
        "        args:\n"
        f"          - '{SERVER}'\n"
        "        toolCallTimeoutMs: 120000\n"
        "        failOnStartupError: false\n"
    )


def _toml_str(s: str) -> str:
    """TOML 基本字符串：反斜杠必须转义，否则 Windows 路径里的反斜杠会被当成转义符。"""
    return s.replace("\\", "\\\\").replace('"', '\\"')


def toml_block() -> str:
    return (
        f"\n# exam-review-pack MCP（install.py 写入）\n"
        f"[mcp_servers.{SERVER_ID}]\n"
        f'command = "{_toml_str(PY)}"\n'
        f'args = ["{_toml_str(str(SERVER))}"]\n'
    )


# ---------------------------------------------------------------- 三种格式
def do_json(p: Path, key: str, uninstall: bool, write: bool) -> tuple[bool, str]:
    data = {}
    if p.exists():
        raw = p.read_text(encoding="utf-8-sig").strip()
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError as e:
            return False, f"跳过：不是合法 JSON（{e}）"
    servers = data.get(key) or {}
    has = SERVER_ID in servers
    if uninstall:
        if not has:
            return False, "未配置"
        servers.pop(SERVER_ID)
    else:
        if has and servers.get(SERVER_ID) == entry():
            return False, "已存在（内容相同）"
        servers[SERVER_ID] = entry()
    if servers:
        data[key] = servers
    else:
        data.pop(key, None)
    if write:
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists():
            shutil.copy2(p, p.with_suffix(p.suffix + f".bak-{datetime.now():%Y%m%d%H%M%S}"))
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return True, "移除" if uninstall else ("刷新" if has else "新增")


def do_dsh(p: Path, uninstall: bool, write: bool) -> tuple[bool, str]:
    text = p.read_text(encoding="utf-8-sig") if p.exists() else ""
    present = f"serverName: {SERVER_ID}" in text
    if uninstall:
        if not present:
            return False, "未配置"
        out, skip, in_insert = [], False, False
        for ln in text.splitlines():
            stripped = ln.strip()
            if "exam-review-pack MCP（install.py 写入" in ln:
                skip = True
                continue
            if skip and not in_insert and stripped == "- insert:":
                in_insert = True
                continue
            if skip and not in_insert and stripped.startswith("- id:") and f"mcp-{SERVER_ID}" in stripped:
                in_insert = False  # 旧版裸 id 写法
                continue
            if skip:
                # 本块内的行：缩进行（嵌套 config）或空行；遇到顶格新条目即结束
                if ln.startswith((" ", "\t")) or not stripped:
                    continue
                skip = False
                in_insert = False
            out.append(ln)
        new = "\n".join(out).rstrip("\n")
        new = (new + "\n") if new.strip() else "[]\n"
        if write:
            shutil.copy2(p, p.with_suffix(p.suffix + f".bak-{datetime.now():%Y%m%d%H%M%S}"))
            p.write_text(new, encoding="utf-8")
        return True, "移除"
    if present:
        return False, "已存在"
    new = (dsh_block() if text.strip() in ("", "[]") else text.rstrip("\n") + "\n" + dsh_block())
    if write:
        shutil.copy2(p, p.with_suffix(p.suffix + f".bak-{datetime.now():%Y%m%d%H%M%S}"))
        p.write_text(new, encoding="utf-8")
    return True, "新增"


def do_toml(p: Path, uninstall: bool, write: bool) -> tuple[bool, str]:
    text = p.read_text(encoding="utf-8-sig") if p.exists() else ""
    marker = f"[mcp_servers.{SERVER_ID}]"
    if uninstall:
        if marker not in text:
            return False, "未配置"
        out, skip = [], False
        for ln in text.splitlines():
            if ln.strip() == marker or "exam-review-pack MCP（install.py 写入" in ln:
                skip = True
                continue
            if skip and ln.strip().startswith("["):
                skip = False
            if not skip:
                out.append(ln)
        new = "\n".join(out).rstrip("\n") + "\n"
        if write:
            shutil.copy2(p, p.with_suffix(p.suffix + f".bak-{datetime.now():%Y%m%d%H%M%S}"))
            p.write_text(new, encoding="utf-8")
        return True, "移除"
    if marker in text:
        return False, "已存在"
    if write:
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists():
            shutil.copy2(p, p.with_suffix(p.suffix + f".bak-{datetime.now():%Y%m%d%H%M%S}"))
        p.write_text(text.rstrip("\n") + "\n" + toml_block(), encoding="utf-8")
    return True, "新增"


WRITERS = {"json": do_json, "dsh": do_dsh, "toml": do_toml}


def apply(c: dict, uninstall: bool, write: bool) -> tuple[bool, str]:
    fn = WRITERS[c["fmt"]]
    if c["fmt"] == "json":
        return fn(Path(c["path"]), c.get("key", "mcpServers"), uninstall, write)
    return fn(Path(c["path"]), uninstall, write)


# ---------------------------------------------------------------- 主流程
def install_skill(home: Path, write: bool) -> list[tuple[str, str]]:
    """把 skills/exam-review-pack 复制到用户级 skills 根，返回 [(路径, 状态)]。"""
    import shutil as _sh
    src = BUNDLE / "skills" / "exam-review-pack"
    if not src.is_dir():
        return [("skills/exam-review-pack", "源目录不存在")]
    targets = [home / ".dsh" / "skills" / "exam-review-pack"]
    if (home / ".qwen").is_dir():
        targets.append(home / ".qwen" / "skills" / "exam-review-pack")
    out = []
    for t in targets:
        if write:
            if t.exists():
                _sh.rmtree(t)
            t.parent.mkdir(parents=True, exist_ok=True)
            _sh.copytree(src, t)
            out.append((str(t), "已安装"))
        else:
            out.append((str(t), "将安装" if not t.exists() else "将覆盖"))
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="真正写文件；缺省只显示计划")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--all", action="store_true", help="连未安装（但目录存在）的客户端也建配置")
    ap.add_argument("--config", default=None, help="手动指定任意客户端的配置文件")
    ap.add_argument("--format", default="json", choices=["json", "toml", "dsh"])
    ap.add_argument("--key", default="mcpServers", help="JSON 里的顶层键，默认 mcpServers")
    ap.add_argument("--print", action="store_true", help="只打印条目，便于手工粘贴")
    ap.add_argument("--home", default=None, help="覆盖用户主目录（测试/隔离）")
    ap.add_argument("--skill", action="store_true",
                    help="另外把 skill 装到用户级目录（~/.dsh/skills、~/.qwen/skills），不依赖任何工作区")
    args = ap.parse_args()

    if not SERVER.exists():
        print(f"[x] 找不到 {SERVER}")
        return 1

    if args.print:
        if args.format == "toml":
            print(toml_block())
        elif args.format == "dsh":
            print(dsh_block())
        else:
            print(json.dumps({SERVER_ID: entry()}, ensure_ascii=False, indent=2))
        return 0

    home = Path(args.home) if args.home else Path(
        os.environ.get("USERPROFILE") or os.environ.get("HOME") or "~").expanduser()
    print(f"服务器：{SERVER}")
    print(f"解释器：{PY}")

    if args.config:
        target = {"name": "手动指定", "fmt": args.format, "key": args.key, "path": Path(args.config)}
        ok, note = apply(target, args.uninstall, args.write)
        print(f"配置：{args.config}  →  {note}")
        return 0 if ok or "已存在" in note else 1

    print(f"主目录：{home}\n")

    if args.skill:
        rows = install_skill(home, args.write)
        for path, note in rows:
            print(f"[skill] {note}  {path}")
        if not any(p.endswith(".qwen\\skills\\exam-review-pack") for p, _ in rows):
            print("[skill] 没检测到 ~/.qwen，跳过 Qwen Code 用户级技能目录")

    rows, changed = [], 0
    for c in candidates(home, isolated=bool(args.home)):
        if not c["exists"] and not (args.all and c["parent_exists"]):
            rows.append((c["name"], "未安装", "—", str(c["path"])))
            continue
        ok, note = apply(c, args.uninstall, args.write)
        rows.append((c["name"], ("将" if not args.write else "") + note, "✓" if ok else "—", str(c["path"])))
        changed += 1 if ok else 0

    w = [max(len(r[i]) for r in rows) for i in range(4)]
    print(f"{'客户端'.ljust(w[0])}  {'动作'.ljust(w[1])}  {'结果'.ljust(w[2])}  配置路径")
    print("-" * (sum(w) + 44))
    for r in rows:
        print(f"{r[0].ljust(w[0])}  {r[1].ljust(w[1])}  {r[2].ljust(w[2])}  {r[3]}")
    print()
    if args.write:
        if args.uninstall:
            print(f"完成：{changed} 处变更已移除。重启客户端后该服务器的工具消失。")
        else:
            print(f"完成：{changed} 处变更。重启客户端后工具列表出现 mcp__{SERVER_ID}__* 。")
            print("以后装了新 AI：重跑本命令即可（已配好的会自动跳过）。")
    else:
        print(f"计划中可写 {changed} 处。确认后加 --write。")
        print("探测不到的客户端：python install.py --config <它的配置文件> --format json|toml --write")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
