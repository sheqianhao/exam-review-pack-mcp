/**
 * 宿主半：给客户端面板提供一个"上传并返回真实路径"的路由。
 *
 *   POST /plugin/exam-review-pack/upload?name=<文件名>
 *   → 写到 <home>/.dsh/cache/exam-review-pack/uploads/<时间戳>-<文件名>
 *   → 返回 { ok: true, path: "<绝对路径>", bytes: N }
 *
 * 为什么需要它：Electron 32+ 的渲染进程不再给 File 对象暴露 .path，
 * 浏览器也拿不到本地路径；只能把字节上传到宿主，由宿主落盘后把路径交回。
 */
import { mkdir, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { basename, join } from 'node:path';

const ROUTE = '/plugin/exam-review-pack';
const MAX_BYTES = 300 * 1024 * 1024; // 300 MB 上限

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
    sendJson(res, 200, { ok: true, path: target, bytes: bytes.length });
  } catch (err) {
    sendJson(res, 500, { ok: false, error: String(err && err.message ? err.message : err) });
  }
}

export function apply(ctx) {
  const webServer = ctx && ctx.webServer;
  if (!webServer) return; // 非 Web profile（如 tui）没有这个服务，跳过
  ctx.effect(() =>
    webServer.register({ kind: 'prefix', path: ROUTE, handler: handle })
  );
}
