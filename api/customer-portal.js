const { authUser, dbRequest, bearerToken, json } = require("../lib/supabase");
const { hasPaidAccess } = require("../lib/security");

module.exports = async function handler(req, res) {
  if (req.method !== "POST") return json(res, 405, { error: "Method not allowed" });
  try {
    const token = bearerToken(req);
    if (!token) return json(res, 401, { error: "Sign in required" });
    const user = await authUser(token);
    if (!user || !user.id) return json(res, 401, { error: "Please sign in again." });

    const rows = await dbRequest(
      "subscriptions?select=subscription_id,customer_id,status,user_id&user_id=eq." +
      encodeURIComponent(user.id) + "&paddle_environment=eq." + (process.env.PADDLE_ENVIRONMENT === "sandbox" ? "sandbox" : "production") + "&order=updated_at.desc&limit=10"
    );
    const subscription = Array.isArray(rows) ? rows.find((row) => hasPaidAccess(row.status) && row.customer_id) : null;
    if (!subscription) return json(res, 404, { error: "No active subscription was found for this account." });

    const apiKey = process.env.PADDLE_API_KEY || "";
    if (!apiKey) return json(res, 503, { error: "Paddle customer management is not configured yet." });
    const paddleBase = process.env.PADDLE_ENVIRONMENT === "sandbox" ? "https://sandbox-api.paddle.com" : "https://api.paddle.com";
    const response = await fetch(paddleBase + "/customers/" + encodeURIComponent(subscription.customer_id) + "/portal-sessions", {
      method: "POST",
      headers: { Authorization: "Bearer " + apiKey, "Content-Type": "application/json" },
      body: JSON.stringify({ subscription_ids: [subscription.subscription_id] })
    });
    const result = await response.json();
    if (!response.ok) {
      console.error("Paddle portal error:", response.status, JSON.stringify(result).slice(0, 500));
      return json(res, 502, { error: "Paddle could not open subscription management. Please contact support." });
    }
    const url = result && result.data && result.data.urls && result.data.urls.general && result.data.urls.general.overview;
    if (!url) return json(res, 502, { error: "Paddle did not return a customer portal link." });
    return json(res, 200, { url });
  } catch (error) {
    console.error("SignalPulse customer portal error:", error.message);
    return json(res, error.statusCode || 500, { error: "Unable to open subscription management." });
  }
};
