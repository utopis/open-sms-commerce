---
name: open-sms-commerce
description: Operate, configure, and test Open SMS Commerce (self-hosted FastAPI + DuckDB SMS & WhatsApp commerce engine with Text-to-Buy, abandoned-cart recovery, visual flows, broadcast campaigns, 2-way AI inbox, and TCPA/10DLC compliance guardrails on port 8113).
---

# Open SMS Commerce — Agent Skill

Use this skill to boot, configure, simulate flows and abandoned-cart recovery on, manage subscribers/compliance for, and operate the 2-way inbox of **Open SMS Commerce** locally at `http://localhost:8113`.

---

## 1. Boot & Health Check

Start the server with one command (creates `.env` from `.env.example`, checks port `8113`, syncs `uv`, builds `web/dist` if missing, seeds demo subscribers/flows/checkouts on first run):

```bash
./start.sh
```

Override the port if `8113` is busy:

```bash
PORT=8123 ./start.sh
```

Verify health:

```bash
curl -s http://localhost:8113/api/health
```

Expected response includes `"status": "ok"`, `"app": "Open SMS Commerce"`, `"is_demo_data"`, `"subscribers_count"`, `"flows_count"`, `"conversations_count"`, `"quiet_hours"`, `"rate_limits"`, and `"integrations"`.

---

## 2. Live REST API Reference

Base URL: `http://localhost:8113`

### Health, Analytics, Products & Demo Reset
- `GET /api/health` — Service status, quiet hours, rate limits, counts, and integration readiness.
- `GET /api/analytics` — Attributed revenue, cart recovery rate, reply rate, opt-out rate, and per-flow ROI.
- `GET /api/products` — Catalog SKUs used by Text-to-Buy and AI reply drafts.
- `POST /api/demo/reset` — Reset DuckDB to the deterministic demo workspace.

### 2-Way SMS & WhatsApp Inbox
- `GET /api/conversations?channel=sms&status=open&q=...&limit=100`
- `POST /api/conversations` — Start a new conversation (`phone`, `customer_name`, `channel`, optional `initial_message`).
- `GET /api/conversations/{conv_id}` — Thread messages, subscriber metadata, and AI draft.
- `PATCH /api/conversations/{conv_id}` — Update `status` (`open` | `awaiting_yes` | `converted` | `closed`), `human_takeover`, `active_discount_code`, or `unread_count`.
- `DELETE /api/conversations/{conv_id}` — Delete a conversation.
- `POST /api/conversations/{conv_id}/messages` — Send an outbound reply (guarded by opt-out, quiet hours, and rate limits) or simulate an inbound shopper message (`direction`: `outbound` | `inbound`, `body`, `ignore_quiet_hours`).
- `POST /api/conversations/{conv_id}/ai-draft` — Generate a catalog-grounded AI sales-reply draft.
- `POST /api/conversations/{conv_id}/checkout-link` — Generate and send a 1-tap Stripe or Shopify Draft Order checkout link (`product_sku`, `discount_code`, `discount_pct`, `provider`: `auto` | `stripe` | `shopify`).
- `POST /api/conversations/{conv_id}/apply-discount` — Apply a discount code and optionally notify the shopper.

### Abandoned Checkouts & Text-to-Buy
- `GET /api/checkouts` — List tracked abandoned checkouts.
- `POST /api/webhooks/shopify/checkout` — Ingest a Shopify abandoned checkout webhook (enforces `X-Shopify-Hmac-Sha256` when `SHOPIFY_WEBHOOK_SECRET` is set):
  ```bash
  curl -s -X POST http://localhost:8113/api/webhooks/shopify/checkout \
    -H "Content-Type: application/json" \
    -d '{"phone":"+14155550199","customer_name":"Maya Lin","channel":"sms","subtotal_price":78.0,"delay_minutes":30,"discount_code":"SAVE10","line_items":[{"sku":"HYD-CIT-30","title":"Citrus Hydration","quantity":2,"price":39.0}]}'
  ```
- `POST /api/checkouts/{checkout_id}/trigger-recovery` — Send the abandoned-cart recovery text (`discount_code`, `ignore_quiet_hours`).
- `POST /api/checkouts/{checkout_id}/reply-yes` — Simulate a shopper replying `YES` to receive a 1-tap checkout link (`provider`: `auto` | `stripe` | `shopify`, `discount_pct`).
- `POST /api/checkouts/{checkout_id}/mark-recovered` — Mark checkout recovered (`order_id`, `revenue_usd`).
- `DELETE /api/checkouts/{checkout_id}` — Delete an abandoned checkout record.

### Visual Flows & Simulator
- `GET /api/flows` | `GET /api/flows/{flow_id}`
- `POST /api/flows` — Create a multi-step SMS/WhatsApp flow (`name`, `trigger_type`, `channel`, `status`, `steps`).
- `PATCH /api/flows/{flow_id}` | `DELETE /api/flows/{flow_id}` | `POST /api/flows/{flow_id}/duplicate`
- `POST /api/flows/{flow_id}/simulate` — Run the live flow trigger simulator:
  ```bash
  curl -s -X POST http://localhost:8113/api/flows/FLOW_ID/simulate \
    -H "Content-Type: application/json" \
    -d '{"shopper_name":"Alex Mercer","phone":"+14155550199","timezone":"America/New_York","cart_total_usd":88.0,"simulate_yes_reply":true,"check_quiet_hours_now":false}'
  ```

### Broadcast Campaigns
- `GET /api/campaigns`
- `POST /api/campaigns/preview` — Preview audience count, quiet-hours count, and GSM-7 vs. UCS-2 SMS segment count (`body`, `channel`, `segment`).
- `POST /api/campaigns` — Create campaign (`name`, `channel`, `segment`: `all_opted_in` | `vip` | `repeat_buyers` | `abandoned_cart` | `whatsapp_only`, `body`, `discount_code`).
- `PATCH /api/campaigns/{campaign_id}` | `DELETE /api/campaigns/{campaign_id}`
- `POST /api/campaigns/{campaign_id}/send` — Execute campaign (`ignore_quiet_hours`, `preferred_adapter`).

### Subscribers, Compliance Guardrails & 10DLC Checklist
- `GET /api/subscribers?status=opted_in&q=...`
- `POST /api/subscribers` | `PATCH /api/subscribers/{sub_id}` | `DELETE /api/subscribers/{sub_id}`
- `GET /api/compliance/ledger` — Opt-in/opt-out audit events, quiet hours, and active rate limits.
- `POST /api/compliance/test-keyword` — Test server-side `STOP` / `HELP` / `START` interception:
  ```bash
  curl -s -X POST http://localhost:8113/api/compliance/test-keyword \
    -H "Content-Type: application/json" \
    -d '{"phone":"+14155550199","body":"STOP","channel":"sms"}'
  ```
- `GET /api/compliance/checklist` | `PATCH /api/compliance/checklist/{item_id}` (`{"status": "done"|"in_progress"|"pending"}`)

### Outbox, Inbound Channel Webhooks, Exports & Settings
- `GET /api/outbox?channel=sms&status=dry_run&direction=outbound&adapter=twilio`
- `POST /api/webhooks/twilio` — Inbound Twilio webhook (form-encoded or JSON `From` & `Body`).
- `GET /api/webhooks/whatsapp` — Meta WhatsApp webhook verification (`hub.mode`, `hub.verify_token`, `hub.challenge`).
- `POST /api/webhooks/whatsapp` — Inbound WhatsApp message (Meta Cloud API or simplified JSON).
- `POST /api/webhooks/sms-gateway` — Inbound generic SMS gateway webhook (`from_phone`, `body`).
- `GET /api/exports/subscribers.csv` | `GET /api/exports/messages.csv` | `GET /api/exports/flows.csv`
- `GET /api/settings` — Masked `.env` settings and integration statuses.
- `PUT /api/settings` — Persist managed `.env` keys (`{"values": {...}}`):
  ```bash
  curl -s -X PUT http://localhost:8113/api/settings \
    -H "Content-Type: application/json" \
    -d '{"values":{"BRAND_NAME":"Acme Goods","TWILIO_ACCOUNT_SID":"AC...","TWILIO_AUTH_TOKEN":"...","TWILIO_FROM_NUMBER":"+15551234567"}}'
  ```

---

## 3. Environment Variables (`.env`)

| Key | Default | Unlocks / Purpose | How to Obtain |
|---|---|---|---|
| `PORT` | `8113` | Local HTTP port | Any free local port. |
| `DB_PATH` | `./data/sms_commerce.duckdb` | Local DuckDB path | Created automatically under `data/`. |
| `BRAND_NAME`, `BRAND_STORE_URL` | `Solstice Goods` / `https://solsticegoods.example` | Brand signature & cart links | Your brand name and storefront URL. |
| `ABANDONED_CART_DELAY_MINUTES` | `30` | Abandoned checkout delay timer | Integer 1–1440. |
| `DEFAULT_QUIET_START`, `DEFAULT_QUIET_END`, `DEFAULT_TIMEZONE` | `21:00` / `08:00` / `America/New_York` | Recipient-local quiet hours | 24h `HH:MM` and IANA timezone. |
| `RATE_LIMIT_PER_NUMBER_PER_HOUR`, `RATE_LIMIT_GLOBAL_PER_MINUTE` | `4` / `60` | Outbound throttling caps | Integers. |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` | *(blank)* | Live Twilio Programmable SMS | Twilio Console (register US A2P 10DLC or toll-free). |
| `WHATSAPP_API_BASE`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_VERIFY_TOKEN` | `https://graph.facebook.com/v21.0` / *(blank)* | Live WhatsApp Cloud API or Evolution API | Meta Developer Portal or self-hosted Evolution API. |
| `SMS_GATEWAY_URL`, `SMS_GATEWAY_TOKEN` | *(blank)* | Generic HTTP SMS gateway | Android SMS Gateway / Jasmin / custom carrier bridge. |
| `STRIPE_SECRET_KEY` | *(blank)* | Live Stripe Payment Links on `YES` | Stripe Dashboard (`sk_test_...` / `sk_live_...`). |
| `SHOPIFY_SHOP_DOMAIN`, `SHOPIFY_ACCESS_TOKEN`, `SHOPIFY_API_VERSION`, `SHOPIFY_WEBHOOK_SECRET` | *(blank)* / `2025-01` | Live Shopify Draft Orders & HMAC webhooks | Shopify Admin → Develop apps (`write_draft_orders`, `read_checkouts`, `read_products`). |
| `OPENAI_API_BASE`, `OPENAI_API_KEY`, `OPENAI_MODEL` | `https://api.openai.com/v1` / *(blank)* / `gpt-4o-mini` | Live AI sales-reply drafts | OpenAI / OpenRouter / Groq / `http://localhost:11434/v1` (Ollama). |
| `WEBHOOK_SHARED_SECRET` | *(blank)* | `X-Webhook-Secret` header auth | Any shared random secret string. |

---

## 4. Operator Workflows

1. **Test End-to-End Abandoned Cart → Text-to-Buy (`YES`) Flow**
   - Ingest a test checkout via `POST /api/webhooks/shopify/checkout`.
   - Call `POST /api/checkouts/{id}/trigger-recovery` to send the recovery text (logged in Outbox).
   - Call `POST /api/checkouts/{id}/reply-yes` and inspect the generated 1-tap checkout link and Stripe/Shopify payload.

2. **Connect Live Twilio, Stripe & Shopify Credentials**
   - Save credentials via `PUT /api/settings`.
   - Verify `GET /api/health` shows `mode: "live"` for Twilio, Stripe, and Shopify, and confirm outbound dry-run switches to live mode.

3. **Draft, Preview & Send a Segmented SMS/WhatsApp Broadcast**
   - Call `POST /api/campaigns/preview` to verify segment audience size, quiet-hours deferrals, and GSM-7 vs. UCS-2 segment count (avoid emoji surprises that double SMS cost).
   - Create via `POST /api/campaigns` and send via `POST /api/campaigns/{id}/send`.

4. **Verify TCPA / Opt-Out Compliance Guardrails**
   - Run `POST /api/compliance/test-keyword` with `body: "STOP"` for a test phone.
   - Attempt to send a campaign or message to that phone and verify the server blocks it (`status: "blocked_opted_out"`) and logs it in `GET /api/compliance/ledger`.

5. **Triage 2-Way Inbox with AI Sales Drafts**
   - List open threads via `GET /api/conversations?status=open`.
   - Generate catalog-grounded replies via `POST /api/conversations/{id}/ai-draft`, apply a discount (`POST /api/conversations/{id}/apply-discount`), or push a 1-tap checkout link (`POST /api/conversations/{id}/checkout-link`).

---

## 5. Troubleshooting

- **Port 8113 already in use:** Run `PORT=8123 ./start.sh` or stop the conflicting process (`lsof -iTCP:8113 -sTCP:LISTEN`).
- **Missing `uv` or Node.js:** Install `uv` with `curl -LsSf https://astral.sh/uv/install.sh | sh` and Node.js 20+.
- **Messages deferred during testing:** Quiet hours default to `21:00–08:00` in the subscriber's timezone; pass `"ignore_quiet_hours": true` for test sends or adjust `DEFAULT_QUIET_START`/`DEFAULT_QUIET_END` in Settings.
- **Resetting the database:** Call `POST /api/demo/reset` or run `uv run python -m app.seed`, or delete `data/sms_commerce.duckdb*` and restart `./start.sh`.
