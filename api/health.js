const { json } = require("../lib/supabase");

module.exports = function handler(req, res) {
  if (req.method !== "GET") return json(res, 405, { error: "Method not allowed" });
  const checks = {
    supabaseUrl: Boolean(process.env.SUPABASE_URL),
    supabasePublishableKey: Boolean(process.env.SUPABASE_PUBLISHABLE_KEY),
    supabaseSecretKey: Boolean(process.env.SUPABASE_SECRET_KEY || process.env.SUPABASE_SERVICE_ROLE_KEY),
    paddleClientToken: Boolean(process.env.PADDLE_CLIENT_TOKEN),
    paddlePriceId: Boolean(process.env.PADDLE_PRICE_ID),
    paddleEnvironment: !process.env.PADDLE_ENVIRONMENT || ["production", "sandbox"].includes(process.env.PADDLE_ENVIRONMENT),
    paddleApiKey: Boolean(process.env.PADDLE_API_KEY),
    paddleWebhookSecret: Boolean(process.env.PADDLE_WEBHOOK_SECRET),
    checkoutSigningSecret: Boolean(process.env.CHECKOUT_SIGNING_SECRET)
  };
  const ready = Object.values(checks).every(Boolean);
  return json(res, ready ? 200 : 503, { status: ready ? "configured" : "configuration_required", checks });
};
