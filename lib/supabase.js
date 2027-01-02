const BASE = (process.env.SUPABASE_URL || "").replace(/\/$/, "");
const SERVICE_KEY = process.env.SUPABASE_SECRET_KEY || process.env.SUPABASE_SERVICE_ROLE_KEY || "";
const PUBLISHABLE_KEY = process.env.SUPABASE_PUBLISHABLE_KEY || "";

function assertServerConfig() {
  if (!BASE || !SERVICE_KEY || !PUBLISHABLE_KEY) {
    const error = new Error("Supabase server configuration is incomplete");
    error.statusCode = 503;
    throw error;
  }
}

async function authUser(token) {
  assertServerConfig();
  const response = await fetch(BASE + "/auth/v1/user", {
    headers: { apikey: PUBLISHABLE_KEY, Authorization: "Bearer " + token }
  });
  if (!response.ok) return null;
  return response.json();
}

async function dbRequest(path, options = {}) {
  assertServerConfig();
  const response = await fetch(BASE + "/rest/v1/" + path, {
    method: options.method || "GET",
    headers: {
      apikey: SERVICE_KEY,
      ...(SERVICE_KEY.startsWith("sb_secret_") ? {} : { Authorization: "Bearer " + SERVICE_KEY }),
      "Content-Type": "application/json",
      ...(options.headers || {})
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body)
  });
  const body = await response.text();
  if (!response.ok) {
    const error = new Error("Supabase database request failed (" + response.status + ")");
    error.statusCode = 502;
    error.detail = body.slice(0, 500);
    throw error;
  }
  return body ? JSON.parse(body) : null;
}

function bearerToken(req) {
  const value = req.headers.authorization || "";
  const match = /^Bearer\s+(.+)$/i.exec(value);
  return match ? match[1] : "";
}

function json(res, status, payload) {
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Cache-Control", "no-store, max-age=0");
  res.status(status).json(payload);
}

module.exports = { authUser, dbRequest, bearerToken, json, assertServerConfig, BASE, SERVICE_KEY, PUBLISHABLE_KEY };
