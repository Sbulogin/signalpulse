# SignalPulse.b2b

SignalPulse is a subscription service for source-linked public hiring and market briefings. It is not a contact database, personal-data enrichment service, or outbound-messaging platform.

## Security architecture

- Supabase Auth provides email-link sign-in.
- The browser receives only the Supabase publishable key.
- Vercel API routes validate the Supabase access token against Supabase Auth.
- Subscriber entitlements are checked server-side against the subscription mirror.
- Paddle webhook signatures are verified against the raw request body with a five-second replay window.
- New Paddle subscriptions are linked to an authenticated SignalPulse user using a server-generated HMAC account token in checkout custom data.
- Briefing records are stored in Supabase with RLS enabled and no anon/authenticated table grants.
- The daily GitHub Actions job publishes feed records to Supabase through a service-role-only SQL function. It does not commit subscriber feed data to the public repository.
- The Paddle customer portal is opened only for the signed-in user whose subscription is recorded in Supabase.

## Required configuration

### Supabase

Project URL currently associated with this deployment: `https://xzkjaxlcsmqveuajujri.supabase.co`.

1. Run `supabase/migrations/202701020001_secure_subscribers.sql` in the Supabase SQL Editor.
2. In Authentication → URL Configuration, set the Site URL to `https://signalpulse-sigma-pink.vercel.app`.
3. Add `https://signalpulse-sigma-pink.vercel.app/portal-sp9482x.html` to the Redirect URLs allowlist.
4. Enable email sign-in / magic links.
5. In Settings → API Keys, use the new Publishable key (`sb_publishable_...`) and Secret key (`sb_secret_...`). If only legacy `anon` / `service_role` keys appear, create the new key pair; the code also supports the legacy service-role key as a fallback. Never expose the secret key in browser code or commit it to GitHub.

### Vercel environment variables

Set these for Production and Preview, then redeploy. Use live Paddle credentials and `PADDLE_ENVIRONMENT=production` in Production; use separate sandbox credentials and `PADDLE_ENVIRONMENT=sandbox` in Preview. Paddle sandbox has separate products, prices, API keys, client tokens and webhook destinations.

- `SUPABASE_URL`
- `SUPABASE_PUBLISHABLE_KEY`
- `SUPABASE_SECRET_KEY` (`sb_secret_...`; server-side only)
- `PADDLE_CLIENT_TOKEN` (client-side Paddle token)
- `PADDLE_ENVIRONMENT` (`production` for live; `sandbox` for preview/testing)
- `PADDLE_PRICE_ID` (existing monthly price: `pri_01mawp62ghtr9wkzg9kxtyr4gp`)
- `PADDLE_API_KEY` (server-side only)
- `PADDLE_WEBHOOK_SECRET` (server-side only)
- `CHECKOUT_SIGNING_SECRET` (server-side only; generate a long random secret)

Never commit secret values or paste them into source files.

### GitHub Actions secrets

Add these repository Actions secrets:

- `SUPABASE_URL`
- `SUPABASE_SECRET_KEY`

The daily feed workflow requires both and will fail closed if either is missing. Use the new Supabase secret key (`sb_secret_...`) where available; the code retains a fallback for the legacy service-role variable name.

### Paddle

Set Paddle Checkout's default payment link to `https://signalpulse-sigma-pink.vercel.app/`.

Create a live notification destination pointing to:

`https://signalpulse-sigma-pink.vercel.app/api/paddle-webhook`

Subscribe to these events:

- `subscription.created`
- `subscription.updated`
- `subscription.canceled`
- `subscription.paused`
- `subscription.resumed`

Copy the destination's signing secret into Vercel as `PADDLE_WEBHOOK_SECRET`. Use a live API key with customer portal-session permissions as `PADDLE_API_KEY`.

## Deployment checks

- `/api/health` reports whether required environment variables are present; it does not expose their values.
- `/api/config` returns only the Supabase publishable key and Paddle client-side configuration.
- `/api/feed` returns feed data only after server-side identity and subscription checks.
- `/api/customer-portal` creates a Paddle portal session for the signed-in subscriber.
- `/api/paddle-webhook` rejects invalid signatures and unverified account mappings.
- Automated tests cover webhook signature verification, replay protection, account binding, entitlement states, and track classification.

## Data quality

A public job listing is a hiring signal, not proof of a company's purchasing intent or internal plans. Every briefing links to its original listing. Track classification is heuristic and should be reviewed as the product evolves.
