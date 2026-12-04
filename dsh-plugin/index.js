/**
 * 宿主半（bundle 行）
 *
 * 本包不需要注册任何宿主服务：
 *   - MCP 服务器由 cordis.patch.yml 里 @deepseek-ai/dsh-mcp-client 那一行挂载；
 *   - 面板上传走 MCP server 自己开的 127.0.0.1:8765 端口（server.py 内），
 *     不依赖 DSH 的 webServer。
 *
 * 早期版本在这里访问 ctx.webServer 注册上传路由，但没有声明 inject，
 * 触发 "cannot get property 'webServer' without inject"，导致整行异常、连带 MCP 行不激活。
 * 现在 apply 不碰 ctx，保证插件稳定激活。
 */
export function apply() {}
