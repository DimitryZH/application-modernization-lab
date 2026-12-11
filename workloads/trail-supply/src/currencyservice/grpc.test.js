const { test } = require("node:test");
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const grpc = require("@grpc/grpc-js");
const loader = require("./proto");
const path = require("node:path");

test("real server preserves exact Money over protobuf gRPC", { timeout: 20000 }, async (t) => {
  const net = require("node:net");
  const reservation = net.createServer();
  await new Promise(resolve => reservation.listen(0, "127.0.0.1", resolve));
  const port = reservation.address().port;
  await new Promise(resolve => reservation.close(resolve));
  const server = spawn(process.execPath, [path.join(__dirname, "server.js")], {
    env: { ...process.env, PORT: String(port), DISABLE_PROFILER: "1", ONLINE_SHOP_TELEMETRY_ENABLED: "false" },
    stdio: "ignore",
  });
  t.after(async () => {
    if (server.exitCode === null) {
      const exited = new Promise(resolve => server.once("exit", resolve));
      server.kill("SIGTERM");
      await exited;
    }
  });
  const proto = grpc.loadPackageDefinition(loader.loadSync(path.join(__dirname, "proto/demo.proto"), {
    keepCase: true, longs: String, defaults: true,
  })).hipstershop;
  const client = new proto.CurrencyService(`127.0.0.1:${port}`, grpc.credentials.createInsecure());
  t.after(() => client.close());
  await new Promise((resolve, reject) => client.waitForReady(Date.now() + 10000, e => e ? reject(e) : resolve()));
  const convert = (from, to_code = "USD") => new Promise((resolve, reject) => client.convert(
    { from, to_code }, { deadline: Date.now() + 3000 }, (e, r) => e ? reject(e) : resolve(r)));
  for (const [units, nanos, target, expectedUnits, expectedNanos] of [
    ["10", 0, "USD", "11", 305000000],
    ["0", 500000000, "USD", "0", 565250000],
    ["-10", 0, "USD", "-11", -305000000],
    ["0", 10000, "USD", "0", 11305],
    ["0", 1000, "USD", "0", 1131],
    ["0", -1000, "USD", "0", -1131],
    ["9223372036854775807", 999999999, "EUR", "9223372036854775807", 999999999],
    ["-9223372036854775808", -999999999, "EUR", "-9223372036854775808", -999999999],
    ["9007199254740993", 0, "USD", "10182638757484692", 586500000],
  ]) assert.deepEqual(await convert({ currency_code: "EUR", units, nanos }, target).catch(error => { error.message += ` input=${units}/${nanos}/${target}`; throw error; }), {
    currency_code: target, units: expectedUnits, nanos: expectedNanos,
  });
  await assert.rejects(convert({ currency_code: "EUR", units: "9223372036854775807", nanos: 0 }), { code: grpc.status.OUT_OF_RANGE });
  await assert.rejects(convert({ currency_code: "EUR", units: "1", nanos: -1 }), { code: grpc.status.INVALID_ARGUMENT });
  await assert.rejects(convert({ currency_code: "EUR", units: "1", nanos: 0 }, "UNKNOWN"), { code: grpc.status.INVALID_ARGUMENT });
});
