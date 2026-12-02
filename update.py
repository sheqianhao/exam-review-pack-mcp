#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""exam-review-pack · 更新器

    python update.py            # 看当前版本与更新方式
    python update.py --pull     # 从 git 远端拉取（仅当本目录是 git 仓库）

更新后**不需要重装配置**（只要目录路径不变），重启客户端即可生效。
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

BUNDLE = Path(__file__).resolve().parent
VERSION_FILE = BUNDLE / "VERSION"


def version() -> str:
    try:
        return VERSION_FILE.read_text(encoding="utf-8-sig").strip() or "unknown"
    except OSError:
        return "unknown"


def git(*args: str) -> tuple[int, str]:
    try:
        p = subprocess.run(["git", *args], cwd=BUNDLE, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        return p.returncode, (p.stdout or "").strip() + (("\n" + p.stderr.strip()) if p.stderr.strip() else "")
    except FileNotFoundError:
        return 1, "未安装 git"
    except Exception as e:  # noqa: BLE001
        return 1, str(e)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--pull", action="store_true", help="从 git 远端拉取更新")
    args = ap.parse_args()

    v = version()
    is_git = (BUNDLE / ".git").is_dir()
    print(f"目录：{BUNDLE}")
    print(f"版本：{v}")
    print(f"来源：{'git 仓库' if is_git else 'zip / 手动拷贝（无 .git）'}")

    if not is_git:
        print("\n更新方式：重新下载 zip，覆盖解压到本目录（先备份你改过的文件）。")
        print("更省事的做法：改成 git 安装后就能一条命令更新——")
        print("  git clone <repo> <本目录>   # 之后用 python update.py --pull")
        print("\n更新完不用重装配置：路径没变，重启客户端即可。")
        return 0

    code, remotes = git("remote", "-v")
    print(f"\n远端：{remotes.splitlines()[0] if remotes.strip() else '（未配置）'}")
    code, st = git("status", "--porcelain")
    dirty = bool(st.strip())
    if dirty:
        print("本地有未提交改动（更新可能冲突）：")
        for ln in st.splitlines()[:10]:
            print("  " + ln)

    if not args.pull:
        print("\n加 --pull 执行更新（git pull --ff-only；有本地改动会拒绝，先提交或备份）。")
        return 0

    if dirty:
        print("\n[x] 本地有改动，已中止。先 git stash 或提交，再 --pull。")
        return 1
    code, out = git("pull", "--ff-only")
    print(out)
    if code != 0:
        print("[x] 拉取失败；检查网络/远端/分支。")
        return 1
    print(f"\n更新完成，当前版本：{version()}")
    print("重启客户端生效；配置不用重装。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
