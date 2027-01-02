const { verifyPaddleSignature, verifyCheckoutToken } = require("../lib/security");
const { dbRequest } = require("../lib/supabase");

async function readRawBody(req) {
  const chunks = [];
  for await (const chunk of req) chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
  return Buffer.concat(chunks).toString("utf8");
}

async function handler(req, res) {
  if (req.method !== "POST") return res.status(405).send("Method not allowed");
  try {
    const rawBody = await readRawBody(req);
    const secret = process.env.PADDLE_WEBHOOK_SECRET || "";
    const signature = req.headers["paddle-signature"] || "";
    if (!verifyPaddleSignature(rawBody, signature, secret)) return res.status(401).send("Invalid signature");

    const event = JSON.parse(rawBody);
    const eventId = event.event_id;
    const eventType = event.event_type;
    const data = event.data || {};
    const occurredAt = event.occurred_at || new Date().toISOString();

    if (!eventId || !eventType) return res.status(400).send("Invalid event");
    if (!eventType.startsWith("subscription.")) return res.status(200).json({ received: true, ignored: true });

    const subscriptionId = data.id;
    if (!subscriptionId) return res.status(400).send("Subscription ID missing");

    const existingRows = await dbRequest(
      "subscriptions?select=user_id,customer_id,price_id,product_id,last_event_at&subscription_id=eq." +
      encodeURIComponent(subscriptionId) + "&paddle_environment=eq." + (process.env.PADDLE_ENVIRONMENT === "sandbox" ? "sandbox" : "production") + "&limit=1"
    );
    const existing = Array.isArray(existingRows) ? existingRows[0] : null;
    const customData = data.custom_data || {};
    const suppliedUserId = customData.supabase_user_id || customData.user_id || "";
    const signingSecret = process.env.CHECKOUT_SIGNING_SECRET || "";
    if (!existing && !verifyCheckoutToken(suppliedUserId, customData.sp_checkout_token, signingSecret)) {
      console.error("Paddle subscription missing valid signed account mapping", eventId, subscriptionId);
      return res.status(422).send("Subscription account mapping could not be verified");
    }
    const userId = existing ? existing.user_id : suppliedUserId;
    if (!userId) return res.status(422).send("Subscription is not linked to a SignalPulse account");

    if (existing && existing.last_event_at && Date.parse(occurredAt) < Date.parse(existing.last_event_at)) {
      await dbRequest("paddle_webhook_events", {
        method: "POST",
        headers: { Prefer: "resolution=ignore-duplicates,return=minimal" },
        body: { event_id: eventId, event_type: eventType, occurred_at: occurredAt }
      });
      return res.status(200).json({ received: true, ignored: "older_event" });
    }

    const items = Array.isArray(data.items) ? data.items : [];
    const firstPrice = items[0] && items[0].price ? items[0].price : {};
    const row = {
      user_id: userId,
      subscription_id: subscriptionId,
      paddle_environment: process.env.PADDLE_ENVIRONMENT === "sandbox" ? "sandbox" : "production",
      customer_id: data.customer_id || (existing && existing.customer_id) || null,
      status: data.status || "unknown",
      price_id: firstPrice.id || (existing && existing.price_id) || null,
      product_id: firstPrice.product_id || (existing && existing.product_id) || null,
      current_period_end: data.current_billing_period && data.current_billing_period.ends_at || null,
      scheduled_change: data.scheduled_change || null,
      last_event_at: occurredAt,
      updated_at: new Date().toISOString()
    };

    await dbRequest("rpc/apply_paddle_subscription", {
      method: "POST",
      body: { p_subscription: row }
    });
    await dbRequest("paddle_webhook_events", {
      method: "POST",
      headers: { Prefer: "resolution=ignore-duplicates,return=minimal" },
      body: { event_id: eventId, event_type: eventType, occurred_at: occurredAt }
    });
    return res.status(200).json({ received: true });
  } catch (error) {
    console.error("SignalPulse Paddle webhook error:", error.message);
    return res.status(500).send("Webhook processing failed");
  }
}

handler.config = { api: { bodyParser: false } };
module.exports = handler;
