# Changelog

## 0.5.2 — 2026-12-04

- **修文件导入**：Electron 32+ 的渲染进程不再暴露 `File.path`，浏览器也拿不到本地路径。
  新增宿主路由 `POST /plugin/exam-review-pack/upload?name=...`：客户端把字节传上去，宿主落到
  `~/.dsh/cache/exam-review-pack/uploads/` 并返回**绝对路径**，再填进"资料"框。
- 拖拽与「选择文件…」都走这条通道；部分失败会列出失败文件并保留成功的。
- 路由已单测：POST 22 字节 → 200 `{ok:true,path}`，文件内容一致；上限 300 MB。


## 0.5.1 — 2026-12-04

- 新会话也能用：除 `conversation.composer.dock` 外，再挂 `conversation.hero.options`
  （`composer.dock` 只在已打开的会话里渲染，空白首页没有它）。
- **资料支持拖拽**：表单卡片与路径框接管 `onDrop`/`onDragOver`，从资源管理器拖文件进来即自动填入路径
  （Electron 的 File 带真实 path）；拖不进来时会明确提示，而不是静默失败。
- 「选择文件…」与拖拽共用同一套取路径逻辑。


## 0.5.0 — 2026-12-02

- **新增客户端 UI**：输入框工具条多一个「📥 批量导入」按钮（slot `conversation.composer.bar`），
  弹窗内一次填完：目标（课程/章节）· 期望用时（小时）· 资料路径 · 附加要求（多选）· 索引体积（core/embed/link）。
  提交后**只写入输入框，不自动发送**（`conversation.input.for(scope).setDraft`）。
- package.json 增加 `dsh.client`（inject: slots/sessions/conversation）+ `exports["./client"]` + `index.js` 空入口。
- MCP 服务器部分不变（cordis.patch.yml 仍注册 exam-review-pack）。


## 0.4.0 — 2026-12-02

- **零散文件可用**：`scaffold_pack` 新增 `files`（可为绝对路径）；`build_pack --copy-sources` 把课件快照进
  `整理包/_课件|_资料/` 并改写 `pack.json`，整个整理包可单独拷到另一台机器照跑。
- **路径解析升级**：绝对路径 → 工作区根 → 整理包 → `_资料/` → `_课件/` → 按文件名递归；`root` 不再必须是存在的工作区。
- **技能可装到用户级**：`install.py --skill` → `~/.dsh/skills` 与 `~/.qwen/skills`，任何工作区都能命中。
- 包内已有 PDF 时不再重复复制（`_课件` 复用）。
- 本机只保留最新版本产物。


## 0.3.3 — 2026-12-02

- **修 `00_索引.md` 指向已被删除的 HTML**：`build_pack.py` 生成 md 索引的模板硬编码"先开 `00_总索引.html`"，
  而 0.3.0 起默认的 `--render pdf` 转完就把 HTML 删掉 → 每次重跑都得手改两行，否则索引指向不存在的文件。
  改为按**实际产物**取 `index_main`：PDF 生成成功指向 `00_总索引.pdf`，只有打印失败才退回 `.html`。
- docstring 同步：输出清单改为以 PDF 为主产物（HTML 标注为中间产物），`--check-only` 说明改为"不写任何文件"。
- 实测：回归样例 18 项、真实章节 17 项质量门全过；`server.py` 以 subprocess 调用脚本，**改完无需重启客户端**。

## 0.3.2 — 2026-12-02

> 补记：该版本发布时只 bump 了 VERSION、漏写本条目（CHANGELOG 仅多一个空行）。以下据 `v0.3.1..v0.3.2` 的提交与 diff 补录。

- **交付物统一为 PDF**：`SKILL.md` 与 MCP 工具描述去掉 HTML 表述，明确"索引产物是 `00_总索引.pdf`，不是 HTML"。
- `build_pack` 工具描述暴露 `media` 三档（link / core / embed）及其实测体积。
- 构建结束时输出产出摘要（PDF 体积与页数）。

 — 2026-12-02

- **修 DSH 安装格式**：`install.py` 写入 profile 补丁层时改为 `- insert:` 嵌套列表。
  原来写成裸 `- id:`，而 DSH 的补丁层语义是"裸 id = 覆盖已有行"，新 id 会被**静默忽略** → 装完重启看不到工具。
  `--uninstall` 同步支持新格式（只删自己那段，保留同文件里的其他 insert 块），旧裸格式也能清。
- `configs/dsh.cordis.patch.yml` 模板同步为 insert 形式，并写明这个坑。
- 实测：空 profile `[]` → 安装 → 卸载回 `[]`；已有 playwright 块的 profile → 安装出两行、卸载后 playwright 原样保留。

## 0.3.0 — 2026-12-02

- **PDF 成为主产物**：`build_pack.py` 用本机 Edge/Chrome 无头打印生成 `00_总索引.pdf`，不再默认产出 HTML（`--render pdf|html|both`）。
- **课件页三种模式**（`--media`）：`core` 只嵌 A 级+计算题型页（默认，2.4 MB / 51 页）、`embed` 全嵌（4.7 MB / 81 页）、`link` 链外部 PDF（1.8 MB / 31 页，整门课用）。
- 未内嵌的页码退化为纯文字，不产生死链。
- MCP `build_pack` 工具透传 `media` / `render`。

## 0.2.1 — 2026-12-02

- 修复"点页码没反应"：GUI/预览是 `http://` 页面，浏览器禁止跳 `file://`。改为把课件页渲染成 JPEG **base64 内嵌**，点页码就地显示。
- `references/clickable-index.md` 新增硬规则：索引不许链本地相对路径。

## 0.2.0 — 2026-12-02

- 新增 **AB 级**：时间不足时把 A 降为 AB（保留一句话骨架 + 页码，**知识点不删**）；质量门按 `A+AB` 校验 20%–35%。
- **三类索引分开**（AB / B / C 各一张表），每张三列：知识点 ｜ 关键点总结 ｜ 可点击索引。
- 新增工具 `ingest` / `extract_source`：批量清点资料（类型、页数、有无文字层）与按页段取文本。
- PPTX 自动导出为 1 页 1 张 PDF（PowerPoint COM / LibreOffice），页码可跳。

## 0.1.0 — 2026-12-02

首个可分发版本。

- MCP server（stdio，stdlib only）：工具 `budget` / `scaffold_pack` / `build_pack` / `check_pack`，
  资源 `SKILL.md` + 5 份 references，提示词 `review_pack`，`initialize.instructions` 下发操作协议。
- `install.py`：自动探测并写入 9 种客户端（JSON / TOML / DSH YAML），幂等、备份 `.bak-时间戳`、
  `--uninstall` 可逆、`--config` 可配任意客户端、`--print` 只输出条目。
- `update.py`：git 仓库可 `--pull` 更新；zip 安装给出覆盖指引；更新后无需重装配置。
- 内置 skill 本体：五件套契约、评分卡、预算公式（R = 1700×T）、可点击索引规范、附加要求决策表。
- 质量门 17 项：A 占比、页码、字数、题量、来源标注、放弃清单、断链等。


