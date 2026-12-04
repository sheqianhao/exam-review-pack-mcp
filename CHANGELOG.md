# Changelog

## 0.8.1 — 2026-12-04

- **去掉会话头部的「批量导入」按钮**（`conversation.session.header.actions` 不再挂载），
  只保留输入框下方那一处。
- **弹窗排版重做**：头部（标题/说明）固定、中部内容可滚动、底部按钮固定；
  宽度 560px、最大高度 84vh；目标与用时并排；体积三档压成等宽三列，按钮不再被顶出屏幕。


## 0.8.0 — 2026-12-04

- **面板只保留复制**（按用户要求）：去掉「试写入输入框」，唯一操作是「复制并关闭」。
  依据：本构建 composer 既非 textarea 也无会话草稿对象（空白新会话没有 session id），
  两条写入通道都不可靠；剪贴板是唯一稳定出口。
- 剪贴板不可用时，面板内直接显示完整文本，可手动全选复制。
- 删掉 server.py 里的本地上传端口（8765）——面板不再上传文件，留着只是空开端口。
- bundle README 补：分层说明、为什么不做自动写入、排查表。


## 0.7.2 — 2026-12-04

- 主操作改为 **「复制并关闭」**：复制一定成功，粘贴发送即可；写入降为次要按钮「试写入输入框」。
- 空白新会话没有会话 id（DSH 行为），此时写入不可能成功；面板会明说，并自动走复制。
- DOM 兜底放宽到 `[role="textbox"]` 与任意 `contenteditable`（此前只认 placeholder 含"发消息"，而这版
  composer 两者都不是），但仍要求元素可见且高度 ≥28px，避免写进隐藏控件。


## 0.7.1 — 2026-12-04

- 修"点一下就退出"：写入成功后**不再自动关窗**，面板里显示写到了哪里，并提示先看输入框。
- 底部新增「复制」按钮（随时可把生成的指令复制走，Ctrl+V 粘贴）。
- 收紧 DOM 兜底：只写 placeholder/aria 含"发消息/消息/输入/message"的输入框；
  不再把文字塞进页面上任意一个 textarea 后假装成功。


## 0.7.0 — 2026-12-04

- **面板按用户要求简化**：去掉文件拖拽与选择文件，只保留**路径输入框**（可填文件夹或文件，多份用分号）。
- **写入输入框改为三级兜底，并把结果显示在面板里**：
  1. 会话服务 `conversation.input.for(scope).setDraft()`
  2. 页面上的 textarea / contenteditable 直接设值 + 派发 input
  3. 复制到剪贴板（提示 Ctrl+V）
  每一步的失败原因都会显示，不再静默。
- 移除客户端里的上传调用与拖放监听（服务端 8765 端口保留，供将来使用，不影响功能）。


## 0.6.3 — 2026-12-04

- **MCP 行从 bundle 移到 profile 层**：同一 bundle 里插两行时，第二行
  `@deepseek-ai/dsh-mcp-client` 在插件列表里显示"已关闭"、不激活；
  而 profile 层手写的 playwright / blender 同构行正常。现在：
  - bundle 只保留 `exam-review-pack`（加载客户端面板）；
  - `mcp-exam-review-pack` 写进 `~/.dsh/profiles/<profile>/cordis.patch.yml`，
    与 playwright 完全同构。
- `install.py` 后续同步这一分层做法。


## 0.6.2 — 2026-12-04

- **修插件行异常**：`index.js` 的 `apply` 里访问 `ctx.webServer` 却未声明 `inject`，
  触发 `cannot get property "webServer" without inject`，整行标红，连带 `dsh-mcp-client` 行不激活。
  现在 apply 不碰任何 ctx（上传已改由 `server.py` 的 127.0.0.1:8765 端口承担），保证稳定激活。
- 上传链路不变：MCP server 起来即开 8765，面板探测端口后 POST。


## 0.6.1 — 2026-12-04

- 新会话也能自动写入：`setDraft` 不可用时，直接找到页面上真正的输入框（textarea / contenteditable，
  排除面板自身的）设值并派发 `input`/`change`，仍失败才退回"可复制文案"。
- 说明 UI 未加载时的判断依据：面板第 3 栏右侧应出现「或把文件直接拖进本面板」；
  没有这句说明跑的还是旧客户端，需要重启。


## 0.6.0 — 2026-12-04

- **面板真上传**：DSH 宿主路由在本构建无法注册（bundle 宿主半未激活），改由 **MCP server 自己**
  在 `127.0.0.1:8765-8774` 开一个小 HTTP 服务（`/ping`、`POST /upload?name=`，带 CORS 与 PNA 头），
  文件落到 `~/.dsh/cache/exam-review-pack/uploads/` 并回传绝对路径。
- 面板：拖拽/选择文件 → 自动探测端口 → 上传 → 路径填入"资料"框；端口没起时给明确提示。
- 已实测：`/ping` 返回 ok，`/upload` 落盘 17 B 并返回路径。


## 0.5.7 — 2026-12-04

- **移除面板内的文件上传**：本构建里 bundle 的宿主半没有被激活（诊断日志显示 `apply` 从未执行），
  `/plugin/exam-review-pack/upload` 因此永远落到静态中间件，回 405。
- 面板定位收敛为"任务参数生成器"：目标 / 用时 / 附加要求 / 体积；**文件改走输入框拖拽附件**，
  随消息一起发出，AI 用 `ingest` 读附件/工作区即可，不依赖本地路径。
- 拖文件到面板时给出明确提示（识别到几个文件、该往哪拖），不再静默或报 405。


## 0.5.5 — 2026-12-04

- 诊断版：`~/.dsh/exam-review-pack-apply.log` 记录
  `ctx.webServer` 是否可见、`register` 三种签名哪个成功、请求是否进入 handler。
- 背景：上传返回 **405 Allow: GET, HEAD**，说明请求落到 `/plugin` 下的 serve-static，
  我方路由没注册上（不是上传逻辑错）。


## 0.5.4 — 2026-12-04

- 拖拽监听改为 **window + document 双捕获注册**（window 最先拿到），并补 `dragenter`/`dragleave`；
  用 WeakSet 去重，避免同一事件被处理两次。
- 拖动文件到面板时，第 3 栏提示变为 **「松手即可导入 ✓」** —— 看到这句就说明事件已接管；
  看不到则说明拖放在更底层被拦（那就改用输入框拖拽，宿主会生成附件）。


## 0.5.3 — 2026-12-04

- 修拖拽彻底不生效：**面板打开期间接管整页 dragover/drop**（document 捕获阶段），
  否则宿主 composer 的拖放层会先把事件吃掉；放下后补发 `dragend` 解除宿主遮罩。
- 修"当前没有打开的会话"死路：新会话还没有 session id 时，退回**可复制的任务文案**
  （只读文本框 + 「复制这段」按钮），不再只报错。
- 0.5.2 的宿主上传路由（/plugin/exam-review-pack/upload）保持不变，仍负责把文件落盘并回传绝对路径。


## 0.5.2 — 2026-12-04

- bundle：文件导入改走宿主路由 `POST /plugin/exam-review-pack/upload`（Electron 32+ 不再暴露 File.path），
  宿主落盘到 `~/.dsh/cache/exam-review-pack/uploads/` 并回传绝对路径。
- 拖拽与「选择文件…」共用该通道；部分失败会列出失败项、保留成功项。
- 顺带：新会话 hero 也挂了入口（0.5.1）。


## 0.5.1 — 2026-12-04

- bundle：新会话也能看到入口（新增 `conversation.hero.options` 挂载；`composer.dock` 只在已开会话渲染）。
- bundle：资料框支持**拖拽文件**（卡片与 textarea 接管 onDrop/onDragOver，Electron 下自动取真实路径）。
- 拖拽/选择文件与「选择文件…」共用同一套取路径逻辑，失败会明确提示而非静默。


## 0.5.0 — 2026-12-02

- 新增 **DSH bundle 形态**（`dsh-plugin/`）：出现在插件列表，并在输入框下方加一栏「📥 批量导入」面板。
- 客户端 UI 用 `React.createElement`（React 19 的 `jsx()` 第三参是 key，不是 children），颜色走系统色跟随主题。
- `dsh-plugin/install.py`：复制到 profile、写 `package.json` 与 `cordis.patch.yml`，支持 `--uninstall`；
  patch 默认写本机绝对路径，`--js` 走 `!!js` 可移植版。
- 记录两处踩坑：profile 补丁层新增行必须 `- insert:`（裸 `- id:` 静默忽略）；
  写给 DSH 的 JSON 不能带 BOM。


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


