const test = require("node:test");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const { verifyPaddleSignature, createCheckoutToken, verifyCheckoutToken, hasPaidAccess } = require("../lib/security");

test("accepts a valid Paddle signature", () => {
  const raw = '{"event_id":"evt_123"}', secret = "test-secret", ts = 1800000000;
  const h1 = crypto.createHmac("sha256", secret).update(ts + ":" + raw).digest("hex");
  assert.equal(verifyPaddleSignature(raw, "ts=" + ts + ";h1=" + h1, secret, ts), true);
});

test("rejects an invalid or stale Paddle signature", () => {
  const raw = '{"event_id":"evt_123"}', secret = "test-secret", ts = 1800000000;
  const h1 = crypto.createHmac("sha256", secret).update(ts + ":" + raw).digest("hex");
  assert.equal(verifyPaddleSignature(raw, "ts=" + ts + ";h1=" + h1, secret, ts + 301), false);
  assert.equal(verifyPaddleSignature(raw, "ts=" + ts + ";h1=" + "0".repeat(64), secret, ts), false);
});

test("checkout account mapping cannot be forged for another user", () => {
  const signature = createCheckoutToken("user-123", "strong-secret");
  assert.equal(verifyCheckoutToken("user-123", signature, "strong-secret"), true);
  assert.equal(verifyCheckoutToken("user-456", signature, "strong-secret"), false);
});

test("only active, trialing and past_due subscriptions receive access", () => {
  for (const status of ["active", "trialing", "past_due"]) assert.equal(hasPaidAccess(status), true);
  for (const status of ["canceled", "paused", "unknown", ""]) assert.equal(hasPaidAccess(status), false);
});
