const { authUser, bearerToken, json } = require("../lib/supabase");
const { createCheckoutToken } = require("../lib/security");

module.exports = async function handler(req, res) {
  if (req.method !== "POST") return json(res, 405, { error: "Method not allowed" });
  try {
    const token = bearerToken(req);
    if (!token) return json(res, 401, { error: "Sign in required" });
    const user = await authUser(token);
    if (!user || !user.id) return json(res, 401, { error: "Please sign in again." });
    const signingSecret = process.env.CHECKOUT_SIGNING_SECRET || "";
    if (!signingSecret) return json(res, 503, { error: "Secure checkout is not configured yet." });
    return json(res, 200, {
      customData: {
        supabase_user_id: user.id,
        sp_checkout_token: createCheckoutToken(user.id, signingSecret)
      }
    });
  } catch (error) {
    console.error("SignalPulse checkout context error:", error.message);
    return json(res, error.statusCode || 500, { error: "Unable to prepare secure checkout." });
  }
};
