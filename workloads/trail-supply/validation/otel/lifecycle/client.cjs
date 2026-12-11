"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const { performance } = require("node:perf_hooks");
const grpc = require("/usr/src/app/node_modules/@grpc/grpc-js");
const loader = require("/usr/src/app/node_modules/@grpc/proto-loader");
const [address, service] = process.argv.slice(2);
const shop = grpc.loadPackageDefinition(loader.loadSync("/usr/src/app/proto/demo.proto", {
  keepCase: true, longs: String, enums: String, defaults: true,
})).hipstershop;
const Health = grpc.loadPackageDefinition(loader.loadSync("/usr/src/app/proto/grpc/health/v1/health.proto", { enums: String })).grpc.health.v1.Health;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
let lastState, lastStateReadAt = 0, snapshotReadRetries = 0;
function state() {
  try {
    lastState = JSON.parse(fs.readFileSync("/evidence/state.json", "utf8"));
    lastStateReadAt = performance.now();
    return lastState;
  } catch (error) {
    // Docker Desktop bind sharing can briefly hide a replaced snapshot. Reuse
    // only a recent complete sample; persistent loss still fails the regression.
    if ((error.code === "ENOENT" || error instanceof SyntaxError) && lastState && performance.now() - lastStateReadAt < 1500) {
      snapshotReadRetries++;
      return lastState;
    }
    throw error;
  }
}
async function poll(check, message, timeoutMs = 25000) {
  const end = performance.now() + timeoutMs;
  do { if (check()) return; await sleep(100); } while (performance.now() < end);
  throw new Error(message);
}
function rpc(client, method, input) {
  return new Promise((resolve, reject) => {
    let timer;
    const call = client[method](input, (error, value) => {
      clearTimeout(timer);
      if (error) reject(error); else resolve(value);
    });
    timer = setTimeout(() => call.cancel(), 3000);
  });
}
const business = new shop[service === "currencyservice" ? "CurrencyService" : "PaymentService"](address, grpc.credentials.createInsecure());
// grpc-js normally pools transports across clients for the same address. The
// idle probe must own a separate transport while business traffic stays active.
const health = new Health(address, grpc.credentials.createInsecure(), {
  "grpc.use_local_subchannel_pool": 1,
});
const ids = new Set();
let businessRequests = 0, businessSession, stop = false, businessFailure;
async function businessRPC() {
  if (service === "currencyservice") {
    // Exact identity conversion: do not tolerate the separate cross-currency defect.
    const value = await rpc(business, "convert", { from: { currency_code: "EUR", units: "10", nanos: 500000000 }, to_code: "EUR" });
    assert.deepEqual(value, { currency_code: "EUR", units: "10", nanos: 500000000 });
  } else {
    const value = await rpc(business, "charge", {
      amount: { currency_code: "USD", units: "10", nanos: 0 },
      credit_card: { credit_card_number: "4111111111111111", credit_card_cvv: 123, credit_card_expiration_year: 2099, credit_card_expiration_month: 12 },
    });
    assert.match(value.transaction_id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    assert(!ids.has(value.transaction_id), "duplicate payment transaction ID");
    ids.add(value.transaction_id);
  }
  businessRequests++;
}
async function main() {
  const start = performance.now();
  await new Promise((resolve, reject) => business.waitForReady(Date.now() + 15000, (e) => e ? reject(e) : resolve()));
  if (service === "currencyservice") {
    const value = await rpc(business, "getSupportedCurrencies", {});
    assert(value.currency_codes.includes("EUR") && value.currency_codes.includes("USD"));
  }
  await businessRPC();
  await poll(() => state().sessions.some((s) => s.streams > 0), "business session not observed");
  assert.equal(state().active, 1, "unexpected initial transport");
  businessSession = state().sessions[0].id;
  const activeLoop = (async () => {
    while (!stop) {
      await businessRPC();
      assert(state().sessions.some((s) => s.id === businessSession), "active business transport was closed/replaced");
      assert(state().maxActive <= 32, "HTTP/2 sessions exceeded bound during churn");
      await sleep(250);
    }
  })().catch((error) => { businessFailure = error; });
  fs.writeFileSync("/evidence/ready.json", "{}");
  try {
    // The runner starts a real grpc-go client after ready.json, concurrently.
    await poll(() => { if (businessFailure) throw businessFailure; return fs.existsSync("/evidence/health.json"); }, "Go churn did not finish", 65000);
    const churn = JSON.parse(fs.readFileSync("/evidence/health.json", "utf8"));
    assert.equal(churn.errors, 0);
    assert(churn.requests >= 8 && churn.requests <= 10, "insufficient churn or unexpected cadence");
    assert(churn.durationSeconds >= 45 && churn.durationSeconds < 55);
    await poll(() => { if (businessFailure) throw businessFailure; return state().active === 1; }, "churn sessions did not recover to the business channel");
    const recovered = state();
    assert(recovered.closed >= churn.requests - 2, "churn connections were not closed");
    assert(recovered.maxActive <= 32);
    assert(recovered.sessions.some((s) => s.id === businessSession));

    const beforeIdle = state().created;
    assert.equal((await rpc(health, "check", {})).status, "SERVING");
    await poll(() => state().sessions.some((s) => s.id > beforeIdle && s.streams > 0), "idle health session not observed");
    const idleSession = state().sessions.find((s) => s.id > beforeIdle).id;
    await poll(() => !state().sessions.some((s) => s.id === idleSession), "idle connection did not close");
    assert.equal((await rpc(health, "check", {})).status, "SERVING");
    await poll(() => state().sessions.some((s) => s.id > idleSession && s.streams > 0), "RPC did not use a new connection after idle closure");
    health.close();
    await poll(() => state().active === 1, "health reconnect session did not recover");
    if (businessFailure) throw businessFailure;
    assert(businessRequests >= 150, "concurrent business coverage too short");
    stop = true;
    await activeLoop;
    if (businessFailure) throw businessFailure;
    const final = state();
    assert(final.sessions.some((s) => s.id === businessSession));
    assert(final.maxActive <= 32);
    const result = { status: "PASS", service, durationSeconds: (performance.now() - start) / 1000,
      businessRequests, snapshotReadRetries, healthRequests: churn.requests + 2, rpcErrors: 0,
      maxActiveSessions: final.maxActive, recoveredActiveSessions: final.active,
      checks: { goChurn: true, exactBusinessResponses: true, activeTransportPreserved: true, idleClosure: true, reconnect: true, sessionRecovery: true } };
    fs.writeFileSync("/evidence/client.json", JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result));
  } finally {
    stop = true;
    await activeLoop;
    business.close(); health.close();
  }
}
setTimeout(() => { console.error("lifecycle client watchdog exceeded"); process.exit(2); }, 135000).unref();
main().catch((error) => { console.error(error); business.close(); health.close(); process.exitCode = 1; });
