# dsh-plugin-exam-review-pack

以 bundle 插件形式给 DSH 加一个「📥 批量导入」面板：填目标 / 用时 / 资料路径 / 附加要求 / 体积，
生成一段标准任务指令并**复制到剪贴板**，粘贴发送即可。

## 安装

```bash
cd dsh-plugin
python install.py          # 复制到 profile、写 package.json 与 cordis.patch.yml（先备份）
# 重启 DSH
```

- `--uninstall` 卸载；`--js` 让 patch 用 `!!js` 求值（默认写本机绝对路径，更稳）
- 装完在输入框下方出现「📥 批量导入」

## 为什么只做"复制"，不自动写输入框

这个构建里 composer 既不是 `<textarea>`，也没有可用的会话草稿服务（空白新会话没有 session id），
任何程序化写入都不可靠。0.7.x 试过 `conversation.input.for(scope).setDraft` 和 DOM 直写，
前者无会话 id 时无对象可写，后者找不到目标元素；与其静默失败，不如只保留一定能成功的复制。

## 结构

```
dsh-plugin-exam-review-pack/
├─ package.json        dsh.bundle.patch + dsh.client(inject: slots, platform: web)
├─ cordis.patch.yml    只插一行：exam-review-pack（MCP 行放 profile 层，见下）
├─ index.js            export function apply() {}（不碰 ctx，避免 inject 报错）
├─ client/client.js    面板 UI
├─ server.py           MCP 服务器（六个工具）
└─ skills/             exam-review-pack skill 本体
```

**分层说明**：同一 bundle 里插两行时，第二行 `@deepseek-ai/dsh-mcp-client` 不激活；
所以 MCP 行要写进 `~/.dsh/profiles/<profile>/cordis.patch.yml`（与 playwright 同构）。
`install.py` 会同时处理这两层。

## 排查

| 现象 | 处理 |
|---|---|
| 插件行报 `cannot get property "webServer" without inject` | `index.js` 访问了未声明的服务；本包已改为空 apply |
| 面板不出现 | 客户端只在启动时加载，确认已重启；确认 `dsh.client` 与 `exports["./client"]` 在 package.json 里 |
| 插件列表显示"已关闭" | 点该行开关启用；MCP 行在 profile 层才可切换 |