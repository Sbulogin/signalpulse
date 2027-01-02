const crypto = require("node:crypto");

function safeEqualHex(expectedHex, suppliedHex) {
  if (!/^[a-f0-9]{64}$/i.test(String(suppliedHex || ""))) return false;
  const expected = Buffer.from(expectedHex, "hex");
  const supplied = Buffer.from(suppliedHex, "hex");
  return supplied.length === expected.length && crypto.timingSafeEqual(expected, supplied);
}

function verifyPaddleSignature(rawBody, header, secret, nowSeconds = Math.floor(Date.now() / 1000)) {
  if (!rawBody || !header || !secret) return false;
  const parts = Object.fromEntries(String(header).split(";").map((part) => {
    const index = part.indexOf("=");
    return index < 0 ? [part.trim(), ""] : [part.slice(0, index).trim(), part.slice(index + 1).trim()];
  }));
  const timestamp = Number(parts.ts);
  if (!Number.isFinite(timestamp) || Math.abs(nowSeconds - timestamp) > 300) return false;
  const expected = crypto.createHmac("sha256", secret).update(String(timestamp) + ":" + rawBody).digest("hex");
  const signatures = String(header).split(";").filter((part) => part.trim().startsWith("h1=")).map((part) => part.trim().slice(3));
  return signatures.some((signature) => safeEqualHex(expected, signature));
}

function createCheckoutToken(userId, secret) {
  if (!userId || !secret) throw new Error("Checkout signing is not configured");
  return crypto.createHmac("sha256", secret).update("signalpulse-user:" + userId).digest("hex");
}

function verifyCheckoutToken(userId, token, secret) {
  if (!userId || !token || !secret) return false;
  return safeEqualHex(createCheckoutToken(userId, secret), token);
}

function hasPaidAccess(status) {
  return ["active", "trialing", "past_due"].includes(String(status || "").toLowerCase());
}

module.exports = { verifyPaddleSignature, createCheckoutToken, verifyCheckoutToken, hasPaidAccess };
