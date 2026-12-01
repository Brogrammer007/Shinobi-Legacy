#!/usr/bin/env node
/* Local HTTPS edge for the Ninja Saga preservation server.
 *
 * The patched Flash client talks to https://shinobi.legacy/amf, /clan, /crew,
 * /game_data and /skills.  We terminate TLS here (self-signed cert, Chrome is
 * launched with --ignore-certificate-errors) and reverse-proxy dynamic
 * requests to the Laravel dev server on 127.0.0.1:8000.
 *
 * Static game assets are served straight from Laravel's public/ directory
 * (and from the client asset folders linked into it).  That keeps the PHP
 * built-in server free for AMF calls -- especially important on Windows,
 * where PHP's built-in server cannot use multiple workers.
 *
 * HTTP/2 (with HTTP/1.1 fallback): the browser sends all item/skill/panel
 * requests in parallel over one connection instead of queueing them behind
 * six HTTP/1.1 connections that may be waiting on slow AMF calls.
 */
const http2 = require("http2");
const http = require("http");
const net = require("net");
const crypto = require("crypto");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const PUBLIC_DIR = path.resolve(ROOT, "ns-server", "Database", "Laragon", "ninjasage", "public");
const CERT = path.join(ROOT, "runtime", "tls", "cert.pem");
const KEY = path.join(ROOT, "runtime", "tls", "key.pem");
const LISTEN_PORT = parseInt(process.env.EDGE_PORT || "8443", 10);
const UPSTREAM_PORT = parseInt(process.env.UPSTREAM_PORT || "8000", 10);
// Skill SWFs live outside public/; serve them from disk too (Laravel only
// handles the rare missing custom skill that needs its DB alias).
const SKILL_DIR = path.resolve(process.env.SKILL_SWF_PATH ||
  path.join(ROOT, "ns-server", "Custom Client", "NS Custom Client V1", "skills"));
// 127.0.0.1 = only this PC (default); 0.0.0.0 = friends on the LAN/Tailscale (online.bat)
const BIND = process.env.EDGE_BIND || "127.0.0.1";
// Admin tools stay reachable from this PC only, even in online mode.
const LOCAL_ONLY_PREFIXES = ["/admin", "/livewire", "/filament", "/_debugbar", "/telescope", "/horizon"];
const isLoopback = (addr) => !addr || addr === "127.0.0.1" || addr === "::1" || addr === "::ffff:127.0.0.1";

// Only these URL prefixes may be served from disk.  Everything else
// (/amf, /play, /admin, /skills/..., /enemy/...) goes to Laravel.
const STATIC_PREFIXES = [
  "/client/",
  "/game_data/",
  "/fonts/",
  "/tools/ruffle-web/",
  "/arcade/",
  "/items/",
  "/pets/",
  "/materials/",
  "/npcs/",
  "/enemy/",
  "/mission/",
  "/consumables/",
  "/essentials/",
  "/sounds/",
  "/swfpanels/",
  "/static/",
  "/css/",
  "/js/",
  "/tmp/",
];

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".htm": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".map": "application/json; charset=utf-8",
  ".wasm": "application/wasm",
  ".swf": "application/x-shockwave-flash",
  ".bin": "application/octet-stream",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".gif": "image/gif",
  ".webp": "image/webp",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
  ".ttf": "font/ttf",
  ".otf": "font/otf",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
  ".mp3": "audio/mpeg",
  ".ogg": "audio/ogg",
  ".wav": "audio/wav",
  ".xml": "application/xml; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
  ".pdf": "application/pdf",
};

function isStaticPath(pathname) {
  return STATIC_PREFIXES.some((prefix) => pathname.startsWith(prefix));
}

function safeFilePath(pathname) {
  let rel;
  try {
    rel = decodeURIComponent(pathname);
  } catch {
    return null;
  }
  rel = rel.replace(/^\/+/, "");
  if (!rel || rel.includes("\0")) return null;
  // Never serve PHP source or dotfiles.
  if (/(^|\/)\./.test(rel)) return null;
  if (/\.php$/i.test(rel)) return null;

  const candidate = path.resolve(PUBLIC_DIR, rel);
  if (candidate !== PUBLIC_DIR && !candidate.startsWith(PUBLIC_DIR + path.sep)) {
    return null;
  }
  return candidate;
}

function serveStatic(req, res, pathname) {
  if (req.method !== "GET" && req.method !== "HEAD") return false;

  let file;
  if (pathname.startsWith("/skills/")) {
    const name = pathname.slice("/skills/".length);
    if (!/^[A-Za-z0-9_-]+\.swf$/.test(name)) return false;
    file = path.join(SKILL_DIR, name);
  } else {
    if (!isStaticPath(pathname)) return false;
    file = safeFilePath(pathname);
  }
  if (!file) return false;

  let stat;
  try {
    stat = fs.statSync(file);
  } catch {
    return false;
  }
  if (!stat.isFile()) return false;

  const ext = path.extname(file).toLowerCase();
  const type = MIME[ext] || "application/octet-stream";
  const headers = {
    "Content-Type": type,
    "Accept-Ranges": "bytes",
    // revalidate every time (cheap 304): a rebuilt client/panel shows up at once
    "Cache-Control": "no-cache",
    "Last-Modified": stat.mtime.toUTCString(),
    "Access-Control-Allow-Origin": "*",
  };

  // Revalidation after max-age: answer 304 instead of resending the file.
  const ims = Date.parse(req.headers["if-modified-since"] || "");
  if (!req.headers.range && !isNaN(ims) && Math.floor(stat.mtimeMs / 1000) <= Math.floor(ims / 1000)) {
    res.writeHead(304, headers);
    return res.end();
  }

  // Minimal byte-range support (used by some browsers for large SWFs/WASM).
  const range = req.headers.range;
  if (range) {
    const m = /^bytes=(\d*)-(\d*)$/.exec(range);
    if (m) {
      let start = m[1] === "" ? null : parseInt(m[1], 10);
      let end = m[2] === "" ? null : parseInt(m[2], 10);
      if (start === null && end !== null) {
        // suffix range: last N bytes
        start = Math.max(0, stat.size - end);
        end = stat.size - 1;
      } else if (start !== null && end === null) {
        end = stat.size - 1;
      }
      if (start !== null && end !== null && start <= end && start < stat.size) {
        end = Math.min(end, stat.size - 1);
        res.writeHead(206, {
          ...headers,
          "Content-Range": `bytes ${start}-${end}/${stat.size}`,
          "Content-Length": end - start + 1,
        });
        if (req.method === "HEAD") return res.end();
        return fs.createReadStream(file, { start, end }).pipe(res);
      }
    }
    res.writeHead(416, { ...headers, "Content-Range": `bytes */${stat.size}` });
    return res.end();
  }

  res.writeHead(200, { ...headers, "Content-Length": stat.size });
  if (req.method === "HEAD") return res.end();
  return fs.createReadStream(file).pipe(res);
}

// Connection-level headers that must not be copied between HTTP/1.1 and HTTP/2.
const HOP_BY_HOP = ["connection", "keep-alive", "proxy-connection", "transfer-encoding", "upgrade", "host", "http2-settings"];

const server = http2.createSecureServer(
  { key: fs.readFileSync(KEY), cert: fs.readFileSync(CERT), allowHTTP1: true },
  (req, res) => {
    // The client also talks to ninjasage.id / ns-assets.ninjasage.id (mapped
    // here by Chrome).  Allow those cross-origin loads so the Flash event
    // banners and colour endpoint behave like the original.
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Headers", "*");
    if (req.method === "OPTIONS") {
      res.writeHead(204);
      res.end();
      return;
    }

    const pathname = (req.url || "/").split("?")[0];
    if (!isLoopback(req.socket.remoteAddress) &&
        LOCAL_ONLY_PREFIXES.some((p) => pathname === p || pathname.startsWith(p + "/"))) {
      res.writeHead(403, { "content-type": "text/plain; charset=utf-8" });
      res.end("The admin panel is only available on the host PC.");
      return;
    }
    try {
      if (serveStatic(req, res, pathname)) return;
    } catch (err) {
      console.error("static error:", err.message);
    }

    const headers = {};
    for (const [k, v] of Object.entries(req.headers)) {
      if (!k.startsWith(":") && !HOP_BY_HOP.includes(k)) headers[k] = v;
    }
    headers.host = `127.0.0.1:${UPSTREAM_PORT}`;
    headers["x-forwarded-proto"] = "https";
    headers["x-forwarded-host"] = req.headers.host || req.headers[":authority"] || "shinobi.legacy";
    delete headers["accept-encoding"]; // keep proxying simple / byte-exact

    const upstream = http.request(
      {
        host: "127.0.0.1",
        port: UPSTREAM_PORT,
        method: req.method,
        path: req.url,
        headers,
      },
      (up) => {
        const outHeaders = { ...up.headers };
        for (const h of HOP_BY_HOP) delete outHeaders[h];
        res.writeHead(up.statusCode || 502, outHeaders);
        up.pipe(res);
      }
    );

    upstream.on("error", (err) => {
      if (!res.headersSent) res.writeHead(502, { "content-type": "text/plain" });
      res.end("Shinobi Legacy edge: upstream error: " + err.message);
    });

    req.pipe(upstream);
  }
);

server.on("clientError", (err, socket) => {
  if (socket && socket.writable) socket.end("HTTP/1.1 400 Bad Request\r\n\r\n");
});
server.on("sessionError", () => {});

/* ---------- Flash TCP sockets for Ruffle (PvP + world chat) ----------
 * The Flash client opens raw TCP sockets (flash.net.Socket) to the Socket.IO
 * servers on 127.0.0.1:3000 (PvP) and :3002 (chat). A browser cannot do that,
 * so Ruffle's `socketProxy` (play.html) tunnels each socket through a
 * WebSocket to wss://<host>/sockproxy/<port>; here every binary WebSocket
 * message is relayed to/from that local port. Only these ports are allowed.
 */
const SOCKET_PORTS = new Set([3000, 3002]);
const WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";

function wsFrame(opcode, payload) {
  const len = payload.length;
  let head;
  if (len < 126) {
    head = Buffer.from([0x80 | opcode, len]);
  } else if (len < 65536) {
    head = Buffer.alloc(4);
    head[0] = 0x80 | opcode; head[1] = 126; head.writeUInt16BE(len, 2);
  } else {
    head = Buffer.alloc(10);
    head[0] = 0x80 | opcode; head[1] = 127; head.writeBigUInt64BE(BigInt(len), 2);
  }
  return Buffer.concat([head, payload]);
}

server.on("upgrade", (req, socket, head) => {
  const m = /^\/sockproxy\/(\d+)$/.exec((req.url || "").split("?")[0]);
  const port = m ? parseInt(m[1], 10) : 0;
  const key = req.headers["sec-websocket-key"];
  if (!SOCKET_PORTS.has(port) || !key || (req.headers.upgrade || "").toLowerCase() !== "websocket") {
    socket.end("HTTP/1.1 404 Not Found\r\n\r\n");
    return;
  }
  const accept = crypto.createHash("sha1").update(key + WS_GUID).digest("base64");
  const proto = (req.headers["sec-websocket-protocol"] || "").split(",")[0].trim();
  socket.write(
    "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n" +
    `Sec-WebSocket-Accept: ${accept}\r\n` + (proto ? `Sec-WebSocket-Protocol: ${proto}\r\n` : "") + "\r\n"
  );
  socket.setNoDelay(true);

  const tcp = net.connect(port, "127.0.0.1");
  tcp.setNoDelay(true);
  const closeBoth = () => { tcp.destroy(); socket.destroy(); };
  tcp.on("data", (d) => { if (socket.writable) socket.write(wsFrame(2, d)); });
  tcp.on("close", () => { if (socket.writable) socket.end(wsFrame(8, Buffer.alloc(0))); });
  tcp.on("error", closeBoth);
  socket.on("error", closeBoth);
  socket.on("close", () => tcp.destroy());

  let buf = head && head.length ? Buffer.from(head) : Buffer.alloc(0);
  const pump = () => {
    for (;;) {
      if (buf.length < 2) return;
      const opcode = buf[0] & 0x0f;
      const masked = (buf[1] & 0x80) !== 0;
      let len = buf[1] & 0x7f;
      let off = 2;
      if (len === 126) { if (buf.length < 4) return; len = buf.readUInt16BE(2); off = 4; }
      else if (len === 127) { if (buf.length < 10) return; len = Number(buf.readBigUInt64BE(2)); off = 10; }
      const maskOff = off;
      if (masked) off += 4;
      if (buf.length < off + len) return;
      const payload = Buffer.from(buf.subarray(off, off + len));
      if (masked) for (let i = 0; i < len; i++) payload[i] ^= buf[maskOff + (i & 3)];
      buf = buf.subarray(off + len);
      if (opcode === 0 || opcode === 1 || opcode === 2) tcp.write(payload);
      else if (opcode === 8) { closeBoth(); return; }
      else if (opcode === 9) socket.write(wsFrame(10, payload));
    }
  };
  socket.on("data", (d) => { buf = buf.length ? Buffer.concat([buf, d]) : d; pump(); });
  pump();
});

server.listen(LISTEN_PORT, BIND, () => {
  console.log(`Shinobi Legacy edge listening on https://shinobi.legacy:${LISTEN_PORT} (bind ${BIND}, -> :${UPSTREAM_PORT})`);
});
