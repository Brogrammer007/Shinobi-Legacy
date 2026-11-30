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

server.listen(LISTEN_PORT, BIND, () => {
  console.log(`Shinobi Legacy edge listening on https://shinobi.legacy:${LISTEN_PORT} (bind ${BIND}, -> :${UPSTREAM_PORT})`);
});
