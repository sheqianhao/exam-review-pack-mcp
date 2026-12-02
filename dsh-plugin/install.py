#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dsh-plugin-exam-review-pack · 安装器

把这个 bundle 装进 DSH 的某个 profile（默认 desktop）：
  1) 复制本包到 <profile>/node_modules/dsh-plugin-exam-review-pack
  2) 在 <profile>/package.json 里加依赖项与 dsh.profile.bundles 条目
  3) 写/更新 <profile>/cordis.patch.yml 里的两行 insert（包自身 + MCP 服务器）

用法：
    python install.py                 # 自动找 profile，patch 写本机绝对路径（推荐）
    python install.py --profile web   # 指定 profile
    python install.py --uninstall     # 卸载（恢复配置并删除包）
    python install.py --js            # patch 用 !!js 运行时求值（跨机器共享同一份配置时用）

装完重启 DSH。插件列表里应出现 dsh-plugin-exam-review-pack，工具列表出现 mcp__exam-review-pack__*。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

PKG = "dsh-plugin-exam-review-pack"
BUNDLE = Path(__file__).resolve().parent
PATCH_MARK = "# exam-review-pack MCP"

CANDIDATE_PY = [
    ("dsh-runtimes", "dsh-primary-runtime", "dependencies", "python", "python.exe"),
    ("dsh-runtimes", "dsh-primary-runtime", "dependencies", "python", "bin", "python3"),
]


def dsh_home() -> Path:
    return Path(os.environ.get("DSH_HOME") or (Path.home() / ".dsh"))


def find_python() -> str:
    home = dsh_home()
    for parts in CANDIDATE_PY:
        p = home.joinpath(*parts)
        if p.exists():
            return str(p)
    return sys.executable or "python"


def pick_profile(name: str | None) -> Path:
    profiles = dsh_home() / "profiles"
    if name:
        return profiles / name
    desktop = profiles / "desktop"
    if desktop.exists():
        return desktop
    dirs = sorted([p for p in profiles.iterdir() if p.is_dir()]) if profiles.exists() else []
    if not dirs:
        raise SystemExit(f"[x] 没找到任何 profile：{profiles}")
    return dirs[0]


def patch_text(profile: Path, absolute: bool) -> str:
    py = find_python()
    server_rel = f"/node_modules/{PKG}/server.py"
    if absolute:
        cmd = f"'{py}'"
        arg = f"'{profile.as_posix()}{server_rel}'"
    else:
        # 用正斜杠 + 不用三元表达式：YAML 里出现 ": " 会被当成 mapping
        cmd = "!!js (process.env.DSH_HOME || '') + '/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe'"
        arg = "!!js (process.env.DSH_PROFILE_DIR || '') + '" + server_rel + "'"
    return (
        f"{PATCH_MARK}（由 install.py 写入；删除本段即卸载）\n"
        "- insert:\n"
        "    - id: exam-review-pack\n"
        f"      name: '{PKG}'\n"
        "    - id: mcp-exam-review-pack\n"
        "      name: '@deepseek-ai/dsh-mcp-client'\n"
        "      config:\n"
        "        transport: stdio\n"
        "        serverName: exam-review-pack\n"
        f"        command: {cmd}\n"
        "        args:\n"
        f"          - {arg}\n"
        "        toolCallTimeoutMs: 120000\n"
        "        failOnStartupError: false\n"
    )


def strip_patch(text: str) -> str:
    """删掉本插件写的那一段：标记行 + 紧跟的 - insert: 块（含缩进子项）。"""
    if PATCH_MARK not in text:
        return text
    lines = text.splitlines()
    out, i = [], 0
    while i < len(lines):
        if PATCH_MARK in lines[i]:
            i += 1
            while i < len(lines):
                ln = lines[i]
                if ln.startswith("- insert:") or ln.startswith((" ", "\t")) or not ln.strip():
                    i += 1
                    continue
                break
            continue
        out.append(lines[i])
        i += 1
    body = "\n".join(out).rstrip("\n")
    return (body + "\n") if body.strip() else "[]\n"


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default=None, help="profile 名，默认 desktop")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--js", action="store_true", help="patch 用 !!js 运行时求值（默认写绝对路径，更稳）")
    args = ap.parse_args()

    profile = pick_profile(args.profile)
    if not profile.exists():
        print(f"[x] profile 不存在：{profile}")
        return 1
    ts = datetime.now().strftime("%Y%m%d%H%M%S")
    target = profile / "node_modules" / PKG
    pkg_path = profile / "package.json"
    cfg_path = profile / "cordis.patch.yml"

    print(f"profile：{profile}")
    print(f"python ：{find_python()}")

    if args.uninstall:
        for p in (pkg_path, cfg_path):
            if p.exists():
                shutil.copy2(p, p.with_suffix(p.suffix + f".bak-{ts}"))
        data = json.loads(pkg_path.read_text(encoding="utf-8-sig"))
        data.get("dependencies", {}).pop(PKG, None)
        bundles = data.get("dsh", {}).get("profile", {}).get("bundles", [])
        data["dsh"]["profile"]["bundles"] = [b for b in bundles if b != PKG]
        pkg_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        cfg = cfg_path.read_text(encoding="utf-8-sig") if cfg_path.exists() else "[]\n"
        cfg_path.write_text(strip_patch(cfg), encoding="utf-8")
        print("已卸载。重启 DSH 生效。")
        return 0

    # 1) 复制包
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(BUNDLE, target, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", "*.bak*"))

    # 2) package.json
    for p in (pkg_path, cfg_path):
        if p.exists():
            shutil.copy2(p, p.with_suffix(p.suffix + f".bak-{ts}"))
    data = json.loads(pkg_path.read_text(encoding="utf-8-sig"))
    data.setdefault("dependencies", {})[PKG] = f"file:{BUNDLE.as_posix()}"
    prof = data.setdefault("dsh", {}).setdefault("profile", {})
    bundles = prof.setdefault("bundles", [])
    if PKG not in bundles:
        bundles.append(PKG)
    pkg_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 3) cordis.patch.yml
    cfg = cfg_path.read_text(encoding="utf-8-sig") if cfg_path.exists() else "[]\n"
    cfg = strip_patch(cfg).rstrip("\n")
    if cfg.strip() in ("", "[]"):
        new_cfg = patch_text(profile, not args.js)
    else:
        new_cfg = cfg + "\n\n" + patch_text(profile, not args.js)
    cfg_path.write_text(new_cfg, encoding="utf-8")

    print(f"已安装到 {target}")
    print(f"bundles 现在 {len(bundles)} 项；patch 段已写入 {cfg_path.name}")
    print("重启 DSH 后：插件列表出现 dsh-plugin-exam-review-pack；工具出现 mcp__exam-review-pack__*")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
