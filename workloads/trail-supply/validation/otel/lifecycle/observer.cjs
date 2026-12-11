"use strict";
// Validation-only observation of public HTTP/2 events; no transport overrides.
// Observe only the service entry process, never diagnostic docker exec processes.
if (process.pid === 1) {
const fs = require("node:fs");
const http2 = require("node:http2");
const sessions = new Map();
let created = 0, closed = 0, maxActive = 0, streams = 0;
const createServer = http2.createServer;
http2.createServer = function (...args) {
  const server = createServer.apply(this, args);
  server.on("session", (session) => {
    const id = ++created;
    sessions.set(id, { id, streams: 0 });
    maxActive = Math.max(maxActive, sessions.size);
    session.on("stream", () => { sessions.get(id).streams++; streams++; });
    session.once("close", () => { sessions.delete(id); closed++; });
  });
  return server;
};
function sample() {
  const row = {
    uptimeSeconds: process.uptime(), utcMillis: Date.now(), rssBytes: process.memoryUsage().rss,
    created, closed, active: sessions.size, maxActive, streams,
    sessions: [...sessions.values()],
  };
  fs.writeFileSync("/evidence/state.json.tmp", JSON.stringify(row));
  fs.renameSync("/evidence/state.json.tmp", "/evidence/state.json");
  fs.appendFileSync("/evidence/samples.jsonl", JSON.stringify(row) + "\n");
}
sample();
setInterval(sample, 250).unref();
}
