const crypto = require("node:crypto");

function verifyPaddleSignature(rawBody, header, secret, nowSeconds = Math.floor(Date.now() / 1000)) {
  if (!rawBody || !header || !secret) return false;
  const parts = Object.fromEntries(String(header).split(";").map((part) => {
    const index = part.indexOf("=");
    return index < 0 ? [part.trim(), ""] : [part.slice(0, index).trim(), part.slice(index + 1).trim()];
  }));
  const timestamp = Number(parts.ts);
  if (!Number.isFinite(timestamp) || Math.abs(nowSeconds - timestamp) > 300) return false;
  const expected = crypto.createHmac("sha256", secret).update(String(timestamp) + ":" + rawBody).digest();
  const signatures = String(header).split(";").filter((part) => part.trim().startsWith("h1=")).map((part) => part.trim().slice(3));
  return signatures.some((signature) => {
    if (!/^[a-f0-9]{64}$/i.test(signature)) return false;
    const supplied = Buffer.from(signature, "hex");
    return supplied.length === expected.length && crypto.timingSafeEqual(expected, supplied);
  });
}

function hasPaidAccess(status) {
  return ["active", "trialing", "past_due"].includes(String(status || "").toLowerCase());
}

module.exports = { verifyPaddleSignature, hasPaidAccess };
