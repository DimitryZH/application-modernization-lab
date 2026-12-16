"use strict";
// Local-only observer: no GC forcing, inspector, business or transport option changes.
const fs = require('fs');
const http2 = require('http2');
const counters = {created:0, closed:0, active:0, maxActive:0, streams:0};
const original = http2.createServer;
http2.createServer = function(...args) {
  const server = original.apply(this,args);
  server.on('session',session=>{
    counters.created++; counters.active++; counters.maxActive=Math.max(counters.maxActive,counters.active);
    session.once('close',()=>{counters.closed++; counters.active--;});
  });
  server.on('stream',()=>counters.streams++);
  return server;
};
function read(p) {try{return fs.readFileSync(p,'utf8').trim();}catch{return null;}}
function tcp(p) {const s=read(p); if(!s)return null;const states={};for(const line of s.split('\n').slice(1)){const state=line.trim().split(/\s+/)[3];states[state]=(states[state]||0)+1;}return states;}
function sample() {
  const resources={};for(const name of process.getActiveResourcesInfo()) resources[name]=(resources[name]||0)+1;
  const handles=process._getActiveHandles().map(h=>h.constructor.name);
  const row={at:new Date().toISOString(),uptime:process.uptime(),pid:process.pid,memory:process.memoryUsage(),resourceUsage:process.resourceUsage(),stdoutBuffered:process.stdout.writableLength,resources,handles,http2:{...counters},tcp:tcp('/proc/net/tcp'),tcp6:tcp('/proc/net/tcp6'),cgroupCurrent:read('/sys/fs/cgroup/memory.current'),cgroupMax:read('/sys/fs/cgroup/memory.max'),cgroupEvents:read('/sys/fs/cgroup/memory.events'),cgroupStat:read('/sys/fs/cgroup/memory.stat')};
  const fd=fs.openSync('/evidence/samples.jsonl','a');try{fs.writeSync(fd,JSON.stringify(row)+'\n');fs.fsyncSync(fd);}finally{fs.closeSync(fd);}
}
fs.writeFileSync('/evidence/runtime.json',JSON.stringify({node:process.version,versions:process.versions,arch:process.arch,platform:process.platform,grpc:require('/usr/src/app/node_modules/@grpc/grpc-js/package.json').version,otel:require('/usr/src/app/node_modules/@opentelemetry/sdk-trace-node/package.json').version,env:Object.fromEntries(Object.entries(process.env).filter(([k])=>/^(PORT|OTEL_|ONLINE_SHOP_|DISABLE_PROFILER)/.test(k)))},null,2));
sample();setInterval(sample,30000).unref();process.on('SIGUSR2',sample);
