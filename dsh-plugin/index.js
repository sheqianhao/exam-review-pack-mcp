/**
 * 宿主半：给客户端面板提供"上传并返回真实路径"的路由，并写诊断日志。
 *
 *   POST /plugin/exam-review-pack/upload?name=<文件名>
 *   → <home>/.dsh/cache/exam-review-pack/uploads/<时间戳>-<文件名>
 *
 * 诊断日志：~/.dsh/exam-review-pack-apply.log
 * （用来确认 ctx.webServer 是否可见、register 是否成功、请求有没有进 handler）
 */
import { appendFileSync, mkdirSync } from 'node:fs';
import { mkdir, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { basename, join } from 'node:path';

const ROUTE = '/plugin/exam-review-pack';
const MAX_BYTES = 300 * 1024 * 1024;
const LOG = join(homedir(), '.dsh', 'exam-review-pack-apply.log');

function log(line) {
  try {
    mkdirSync(join(homedir(), '.dsh'), { recursive: true });
    appendFileSync(LOG, new Date().toISOString() + ' ' + line + '\n');
  } catch (e) { /* 日志失败不影响功能 */ }
}

function uploadDir() {
  return join(homedir(), '.dsh', 'cache', 'exam-review-pack', 'uploads');
}

function safeName(raw) {
  const name = basename(String(raw || 'file')).replace(/[<>:"/\\|?*\u0000-\u001f]/g, '_');
  return name.slice(0, 120) || 'file';
}

function sendJson(res, status, payload) {
  const body = JSON.stringify(payload);
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(body);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on('data', (chunk) => {
      size += chunk.length;
      if (size > MAX_BYTES) {
        reject(new Error('文件超过 300 MB 上限'));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => resolve(Buffer.concat(chunks)));
    req.on('error', reject);
  });
}

async function handle(req, res) {
  log('handler hit ' + req.method + ' ' + req.url);
  try {
    const url = new URL(req.url || ROUTE, 'http://localhost');
    if (!url.pathname.endsWith('/upload')) {
      sendJson(res, 404, { ok: false, error: 'not found' });
      return;
    }
    if (req.method !== 'POST') {
      sendJson(res, 405, { ok: false, error: 'method not allowed' });
      return;
    }
    const name = safeName(url.searchParams.get('name'));
    const bytes = await readBody(req);
    if (!bytes.length) {
      sendJson(res, 400, { ok: false, error: '空文件' });
      return;
    }
    const dir = uploadDir();
    await mkdir(dir, { recursive: true });
    const stamp = new Date().toISOString().replace(/[:.]/g, '-');
    const target = join(dir, stamp + '-' + name);
    await writeFile(target, bytes);
    log('saved ' + target + ' (' + bytes.length + ' B)');
    sendJson(res, 200, { ok: true, path: target, bytes: bytes.length });
  } catch (err) {
    log('handler error ' + String(err && err.message ? err.message : err));
    sendJson(res, 500, { ok: false, error: String(err && err.message ? err.message : err) });
  }
}

export const name = 'exam-review-pack';
// 不声明 inject：服务名写错会直接导致插件不激活；运行时用 ctx.webServer / ctx.get 探测。
export const inject = [];

log('module evaluated');

export function apply(ctx) {
  log('apply start: name=' + name + ' webServer=' + !!ctx.webServer
    + ' get=' + typeof ctx.get
    + ' effect=' + typeof ctx.effect);

  let ws = ctx.webServer;
  if (!ws && typeof ctx.get === 'function') {
    try { ws = ctx.get('webServer'); } catch (e) { log('ctx.get(webServer) threw: ' + e); }
  }
  log('resolved webServer=' + !!ws + ' keys=' + (ws ? Object.keys(ws).join(',') : '-'));

  if (!ws) { log('no webServer -> skip route'); return; }

  const shapes = [
    { kind: 'prefix', path: ROUTE, handler: handle },
    { path: ROUTE, handler: handle },
    { kind: 'prefix', path: ROUTE + '/', handler: handle },
  ];
  for (let i = 0; i < shapes.length; i++) {
    const shape = shapes[i];
    try {
      ctx.effect(() => ws.register(shape));
      log('register OK #' + i + ' shape=' + JSON.stringify({ kind: shape.kind || null, path: shape.path }));
      return;
    } catch (e) {
      log('register FAIL #' + i + ' err=' + String(e && e.message ? e.message : e)
        + ' fn=' + (typeof ws.register));
    }
  }
}
