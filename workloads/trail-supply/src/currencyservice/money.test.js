const { test } = require("node:test");
const assert = require("node:assert/strict");
const { convertMoney } = require("./money");
const rates = require("./data/currency_conversion.json");
const money = (units, nanos = 0, currency_code = "EUR") => ({ units, nanos, currency_code });

test("original floating-point defect and exact correction", () => {
  assert.equal(Math.floor((10 * Number(rates.USD) % 1) * 1e9), 304999999);
  assert.deepEqual(convertMoney(money("10"), "USD", rates), money("11", 305000000, "USD"));
});

test("fractional amounts, identity and signed normalization", () => {
  for (const [input, expected] of [
    [money("0", 500000000), money("0", 565250000, "USD")],
    [money("-10"), money("-11", -305000000, "USD")],
    [money("0", -500000000), money("0", -565250000, "USD")],
  ]) assert.deepEqual(convertMoney(input, "USD", rates), expected);
  for (const input of [money("9223372036854775807", 999999999), money("-9223372036854775808", -999999999), money("9007199254740993", 123456789)]) {
    assert.deepEqual(convertMoney(input, "EUR", rates), input);
  }
});

test("round once to nearest nano, ties away from zero, including carry", () => {
  for (const sign of [1, -1]) {
    for (const [target, expected] of [["0.4999", 0], ["0.5", sign], ["0.5001", sign]]) {
      assert.deepEqual(convertMoney(money("0", sign), "X", { EUR: "1", X: target }), money("0", expected, "X"));
    }
    assert.deepEqual(convertMoney(money("0", sign * 999999999), "X", { EUR: "1", X: "1.000000001" }), money(String(sign), 0, "X"));
  }
  assert.deepEqual(convertMoney(money("0", 1, "X"), "X", { X: "3" }), money("0", 1, "X"));
  assert.deepEqual(convertMoney(money("9007199254740993"), "USD", rates), money("10182638757484692", 586500000, "USD"));
});

test("reject malformed Money, unsupported currency and overflow without wrapping", () => {
  for (const input of [money("1", -1), money("-1", 1), money("0", 1e9), money("0", 0.5), money("9223372036854775808"), money(9007199254740992)]) {
    assert.throws(() => convertMoney(input, "USD", rates), { code: 3 });
  }
  assert.throws(() => convertMoney(money("1"), "UNKNOWN", rates), { code: 3 });
  for (const units of ["9223372036854775807", "-9223372036854775808"]) {
    assert.throws(() => convertMoney(money(units), "USD", rates), { code: 11 });
  }
  assert.throws(() => convertMoney(money("9223372036854775807", 999999999), "X", { EUR: "1", X: "1.0000000000000000000000000001" }), { code: 11 });
});
