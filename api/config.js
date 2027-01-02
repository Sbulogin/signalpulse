const { json } = require("../lib/supabase");

module.exports = function handler(req, res) {
  if (req.method !== "GET") return json(res, 405, { error: "Method not allowed" });
  const values = {
    supabaseUrl: process.env.SUPABASE_URL || "",
    supabasePublishableKey: process.env.SUPABASE_PUBLISHABLE_KEY || "",
    paddleClientToken: process.env.PADDLE_CLIENT_TOKEN || "",
    paddlePriceId: process.env.PADDLE_PRICE_ID || "",
    paddleEnvironment: process.env.PADDLE_ENVIRONMENT === "sandbox" ? "sandbox" : "production"
  };
  const missing = Object.entries(values).filter(([, value]) => !value).map(([key]) => key);
  if (missing.length) return json(res, 503, { error: "Service configuration incomplete", missing });
  return json(res, 200, values);
};
