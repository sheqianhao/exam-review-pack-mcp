# exam-review-pack

> 把一学期的课件压成"按小时数裁剪过"的复习包：**A 级详解 + AB/B/C 三类索引 + 计算专项 + 分钟级时间表 + 自测题**，再合成一份能点页码的 PDF。
> 形态：**MCP 服务器**（任何支持 MCP 的 AI 客户端都能装）+ 内置 skill 本体（SKILL.md + references）。

版本 **0.3.0** ｜ MIT ｜ 零核心依赖（`ingest` 需要可选库，见下）

## 它解决什么

| 问题 | 常见结果 | 这个插件的做法 |
|---|---|---|
| 资料太多看不出重点 | 均匀总结，每句一样重 | 两维度打分（重要性 I × 难度 D），A 硬顶 12 个 |
| 不知道哪些可以不看 | 越看越焦虑 | 强制**放弃清单**，写明"为什么不看也不亏" |
| 看了记不住 | 反复默读，考场写不出 | 每张 A 卡必须有**记忆锚**（口诀/对比/推导/数字/图/场景）+ 回忆路径 |
| 时间不够还写 6 万字 | 读不完 = 白做 | 字数由小时数反算 `R = 1700×T`，超了质量门报错 |
| 时间只够一半 | 干脆不复习 | **A 降 AB**：知识点一个不删，只降深度 |
| 页码对不上 | 无法核对 | 页码用解析物理页序；PDF 里点页码直接跳到课件原页 |
| 学的和考的不一致 | 背了不考的 | 先读作业再打分；每题标来源；答案键不采信 |

## 安装（一个命令）

```bash
cd exam-review-pack-mcp
python install.py            # 先看：本机哪些 AI 客户端能被自动配置
python install.py --write    # 写入（备份 .bak-时间戳）
```

支持自动识别：Claude Desktop / Claude Code / Cursor / Windsurf / Qwen Code / Gemini CLI / Codex CLI(TOML) / Cline / Roo Code / DeepSeek Harness(YAML)。
探测不到的：`python install.py --config <路径> --format json|toml|dsh --write`。

装完**重启客户端**，工具列表出现 `mcp__exam-review-pack__*`。
卸载：`python install.py --uninstall --write`。

### 依赖

| 能力 | 依赖 | 没有会怎样 |
|---|---|---|
| 核心工具（budget/scaffold/build/check） | Python 3.9+，标准库 | — |
| `build_pack` 出 PDF | 本机 Edge 或 Chrome（无头打印） | 退回只留 HTML，并提示手动 Ctrl+P |
| 页码跳课件页 | PyMuPDF（`pip install pymupdf`） | 页码退化为纯文字 |
| `ingest` / `extract_source` 读资料 | PyMuPDF + `python-pptx` + `python-docx` | 缺库时返回明确提示，不崩 |
| PPTX → PDF | Windows 上有 PowerPoint（COM）；或 LibreOffice | 页码只开文件，不跳页 |

## 六个工具

| 工具 | 作用 |
|---|---|
| `ingest(paths)` | 批量清点：类型、页/张数、**首页有无文字层**（扫扫描件）、绝对路径 |
| `extract_source(path, from, to)` | 按页段取文本（PDF 按 pN，PPTX 按第 N 张），供分批通读 |
| `budget(time_hours)` | 算 M / R / A 点数上限 / 各段分钟 / 题量下限 |
| `scaffold_pack(...)` | 生成 `pack.json` 骨架（默认时间表 + 文件清单） |
| `build_pack(pack_dir, root, media, render)` | 出 PDF 索引 + 注入 TOC + 17 项质量门 |
| `check_pack(...)` | 只质检，不改文件 |

`build_pack` 的两个关键开关：

- `--media core|embed|link`：`core`（默认）只把 A 级与计算题型的课件页内嵌；`embed` 全嵌；`link` 不嵌图、页码链外部 PDF（整门课用这个控体积）
- `--render pdf|html|both`：默认 `pdf`

实测（一章 46 点 / 5 h）：`embed` 4.7 MB / 81 页 ｜ `core` 2.4 MB / 51 页 ｜ `link` 1.8 MB / 31 页。

## 资源与指令

`exam-review-pack://SKILL.md` + `references/`（评分卡、产出契约、预算、索引规范、附加要求）。
`initialize.instructions` 下发约 600 字操作协议；不支持 instructions 的客户端用 `prompts/get review_pack`。

## 零散文件 / 换机器（v0.4）

没有工作区目录也能用：

```bash
python install.py --skill --write        # 技能装到用户级（~/.dsh/skills、~/.qwen/skills）
```

```
scaffold_pack(..., files=["D:/随便/第4章.pptx", "D:/随便/作业4.md"])
build_pack(pack_dir, copy_sources=True)  # 课件快照进包内，整理包可整体拷走
```

搜源文件顺序：绝对路径 → 工作区根 → 整理包 → `_资料/` → `_课件/` → 按文件名递归。

## 典型对话

```
你：整理 金属相变 第4章 5h，重点看计算
模型：ingest(["…/金属相变"]) → 第4章.pptx 57 张、测验4.md、作业4.md
      extract_source(pptx, 1, 30) / (31, 57) 分批读
      budget(5) → R=8500、A≤12、300 min
      抽点定级 → 写 01–05 → build_pack → 0 失败 → 交付 00_总索引.pdf
```

## 目录结构

```
exam-review-pack-mcp/
├─ install.py                  # 探测 + 写入 9 种客户端
├─ update.py                   # git 更新 / 版本检查
├─ server.py                   # MCP server（stdio，单文件）
├─ configs/                    # 手工配置模板
├─ skills/exam-review-pack/    # skill 本体：SKILL.md + references + scripts
│  └─ scripts/
│     ├─ build_pack.py         # 索引生成 + 质量门（17 项）
│     ├─ pptx2pdf.ps1          # PowerPoint COM 导出
│     └─ testdata/pack/        # 8 点 / 2 h 回归样例
├─ VERSION
└─ CHANGELOG.md
```

`server.py` 每次请求现读 `skills/` 下的文件：改规则不用重启服务器。

## 验证

```bash
python -c "import json,subprocess,sys; print(subprocess.run([sys.executable,'server.py'],input='{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}',capture_output=True,text=True).stdout)"
python -c "…" # 或直接 python install.py 看探测结果
```

回归样例：

```bash
python skills/exam-review-pack/scripts/build_pack.py --pack skills/exam-review-pack/scripts/testdata/pack --check-only
```

应 0 失败退出。

## 边界

- **不替你看图**：纯图页只进"必看原图清单"；`core` 模式会把关键页内嵌成图，但那不是"AI 读懂了图"。
- **扫描件必须 OCR**：`ingest` 会标出"首页无文字"，这种要先 OCR 或走 MinerU。
- **MCP 是工具层**：客户端是否采纳 `instructions`，决定模型会不会主动用；不采纳就明说"用 exam-review-pack 做"。
- **纯网页版客户端装不了**：没有本地文件系统与进程，只能手动贴 SKILL.md，功能降级。
- **页码口径**：一律物理页序 pN；印刷页有偏移时在包头部声明。

## License

MIT

## DSH bundle（可选，带图形面板）

`dsh-plugin/` 是同一套能力的 **DSH 插件（bundle）** 形态：装上后出现在插件列表，并在输入框下方加一栏
「📥 批量导入」——一次填完目标 / 用时 / 资料 / 附加要求 / 索引体积，写进输入框后再发送。

```bash
cd dsh-plugin
python install.py            # 复制到 profile、写 package.json 与 cordis.patch.yml（先备份）
# 重启 DSH
```

- 卸载：`python install.py --uninstall`
- patch 默认写**本机绝对路径**（最稳）；想用跨机共享的 `!!js` 求值版加 `--js`
- 装完没出现面板/工具，先看 `dsh-plugin/README.md` 的排查三条

两种形态可共存，但**不要同时启用**：它们注册同一个 `serverName: exam-review-pack`，会重复。
