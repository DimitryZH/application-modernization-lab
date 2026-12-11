// Copyright 2026 Trail Supply contributors. SPDX-License-Identifier: Apache-2.0
"use strict";

const SCALE = 1000000000n;
const MIN = -(1n << 63n);
const MAX = (1n << 63n) - 1n;

function invalid() {
  throw Object.assign(new Error("Invalid currency or Money value"), { code: 3 });
}

function rate(value) {
  if (typeof value !== "string" || !/^\d+(\.\d+)?$/.test(value)) invalid();
  const [whole, fraction = ""] = value.split(".");
  const numerator = BigInt(whole + fraction);
  if (numerator === 0n) invalid();
  return [numerator, 10n ** BigInt(fraction.length)];
}

function convertMoney(from, to, rates) {
  if (!from || !Object.hasOwn(rates, from.currency_code) || !Object.hasOwn(rates, to)) invalid();
  // proto-loader supplies int64 as strings. Never coerce them through Number.
  if (typeof from.units !== "string" || !/^-?\d+$/.test(from.units)) invalid();
  const units = BigInt(from.units);
  const nanos = from.nanos;
  if (units < MIN || units > MAX || !Number.isInteger(nanos) || Math.abs(nanos) >= 1e9 ||
      (units > 0n && nanos < 0) || (units < 0n && nanos > 0)) invalid();
  const [source, sourceScale] = rate(rates[from.currency_code]);
  const [target, targetScale] = rate(rates[to]);
  const numerator = (units * SCALE + BigInt(nanos)) * target * sourceScale;
  const denominator = source * targetScale;
  let total = numerator / denominator;
  const remainder = numerator % denominator;
  // One rounding at the final nano: nearest, ties away from zero.
  if ((remainder < 0n ? -remainder : remainder) * 2n >= denominator) {
    total += numerator < 0n ? -1n : 1n;
  }
  const resultUnits = total / SCALE;
  if (resultUnits < MIN || resultUnits > MAX) {
    throw Object.assign(new Error("Converted Money exceeds int64 units"), { code: 11 });
  }
  return { currency_code: to, units: resultUnits.toString(), nanos: Number(total % SCALE) };
}

module.exports = { convertMoney };
