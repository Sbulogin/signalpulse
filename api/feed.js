const { authUser, dbRequest, bearerToken, json } = require("../lib/supabase");
const { hasPaidAccess } = require("../lib/security");

module.exports = async function handler(req, res) {
  if (req.method !== "GET") return json(res, 405, { error: "Method not allowed" });
  try {
    const token = bearerToken(req);
    if (!token) return json(res, 401, { error: "Sign in required" });
    const user = await authUser(token);
    if (!user || !user.id) return json(res, 401, { error: "Your session is invalid or expired. Please sign in again." });

    const priceId = process.env.PADDLE_PRICE_ID || "";
    const paddleEnvironment = process.env.PADDLE_ENVIRONMENT === "sandbox" ? "sandbox" : "production";
    if (!priceId) return json(res, 503, { error: "Subscription configuration incomplete" });

    const userFilter = encodeURIComponent(user.id);
    const priceFilter = encodeURIComponent(priceId);
    const subscriptions = await dbRequest(
      "subscriptions?select=status,price_id,current_period_end&user_id=eq." + userFilter +
      "&price_id=eq." + priceFilter + "&paddle_environment=eq." + paddleEnvironment + "&order=updated_at.desc&limit=10"
    );
    const entitled = Array.isArray(subscriptions) && subscriptions.some((item) => hasPaidAccess(item.status));
    if (!entitled) return json(res, 403, { error: "An active SignalPulse subscription is required.", subscription_required: true });

    const items = await dbRequest("briefings?select=detected,source,company,role,track,tags,url,briefing_note&order=detected.desc,company.asc&limit=2000");
    return json(res, 200, { updated: items.length ? items[0].detected : null, total: items.length, items });
  } catch (error) {
    console.error("SignalPulse feed error:", error.message);
    return json(res, error.statusCode || 500, { error: error.statusCode === 503 ? error.message : "Unable to load subscriber briefings." });
  }
};
