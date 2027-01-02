const test = require("node:test");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const { verifyPaddleSignature, hasPaidAccess } = require("../lib/security");

test("accepts a valid Paddle signature", () => {
  const raw = '{"event_id":"evt_123"}';
  const secret = "test-secret";
  const ts = 1800000000;
  const h1 = crypto.createHmac("sha256", secret).update(ts + ":" + raw).digest("hex");
  assert.equal(verifyPaddleSignature(raw, "ts=" + ts + ";h1=" + h1, secret, ts), true);
});

test("rejects an invalid or stale Paddle signature", () => {
  const raw = '{"event_id":"evt_123"}';
  const secret = "test-secret";
  const ts = 1800000000;
  const h1 = crypto.createHmac("sha256", secret).update(ts + ":" + raw).digest("hex");
  assert.equal(verifyPaddleSignature(raw, "ts=" + ts + ";h1=" + h1, secret, ts + 301), false);
  assert.equal(verifyPaddleSignature(raw, "ts=" + ts + ";h1=" + "0".repeat(64), secret, ts), false);
});

test("only entitled subscription states receive access", () => {
  assert.equal(hasPaidAccess("active"), true);
  assert.equal(hasPaidAccess("trialing"), true);
  assert.equal(hasPaidAccess("past_due"), true);
  assert.equal(hasPaidAccess("canceled"), false);
  assert.equal(hasPaidAccess("paused"), false);
  assert.equal(hasPaidAccess("unknown"), false);
});
