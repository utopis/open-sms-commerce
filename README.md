# Open SMS Commerce — Free Self-Hosted SMS & WhatsApp Commerce Engine for E-Commerce

Stop paying high monthly platform tiers and per-text markups just to recover abandoned carts, convert shoppers via 1-reply Text-to-Buy, and manage 2-way SMS & WhatsApp sales conversations.

**Open SMS Commerce** ("Free SMS Commerce") is a free, open-source, obsidian dark-mode SMS & WhatsApp revenue engine built for the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)**. Run it locally or self-host it for **$0/mo** — bring your own Twilio, WhatsApp Cloud API (or Evolution API), generic SMS gateway, Stripe, Shopify, and OpenAI-compatible AI keys, with built-in server-side compliance guardrails out of the box.

---

## What It Does

- **Conversational Text-to-Buy & Abandoned-Cart Engine:** Ingests Shopify abandoned checkouts at `POST /api/webhooks/shopify/checkout` (with optional `X-Shopify-Hmac-Sha256` verification) on a configurable delay timer. Shoppers who reply **YES** automatically receive a 1-tap **Stripe Payment Link** or **Shopify Draft Order `invoiceUrl`** (or clearly-marked test links with full API payloads in safe demo mode).
- **Visual Flow Builder & Broadcast Campaigns:** Build and reorder multi-step SMS & WhatsApp flows (`trigger`, `wait`, `condition`, `send_sms`, `send_whatsapp`, `offer_discount`, `text_to_buy`) with ready-to-use templates for **Abandoned Cart Recovery**, **Post-Purchase Upsell**, **VIP Drop**, and **60-Day Winback**. Includes a **Live Trigger Simulator** and a Broadcast Campaign studio with live **GSM-7 vs. UCS-2** character/segment counting and dry-run sends.
- **2-Way SMS & WhatsApp Inbox:** Threaded shopper conversations with catalog-grounded **AI Sales-Reply Drafts** (any OpenAI-compatible API or local Ollama, plus deterministic rules-based fallback in demo mode), instant **Send Checkout Link** and **Apply Discount** actions, and a **Human Takeover** toggle.
- **Server-Side Compliance & Deliverability Guardrails:** Enforced on every outbound send — subscriber opt-in/opt-out ledger with source and timestamp, automatic **STOP / STOPALL / UNSUBSCRIBE / CANCEL / END / QUIT**, **HELP / INFO**, and **START / UNSTOP** keyword interception, recipient-timezone **Quiet Hours** deferral, per-number and global rate throttling, plus an interactive **US 10DLC / TCPA Readiness Checklist** (informational only, not legal advice).
- **Multi-Channel Adapters & Payload Outbox:** Supports **Twilio Programmable SMS**, **WhatsApp Cloud API** (with **Evolution API**-compatible base URL support), and a **Generic Webhook SMS Gateway**, with validated inbound webhooks and an inspectable Outbox / Message Log showing exact JSON payloads in dry-run or live mode.
- **Revenue Attribution & CSV Exports:** Tracks attributed SMS/WhatsApp revenue (clearly labeled when running demo data), cart recovery rate, reply rate, click rate, opt-out rate, and per-flow ROI, with 1-click CSV exports for subscribers, messages, and flow performance.

---

## Option 1 · 1-Prompt Setup (Claude Code / Antigravity / Cursor) — Fastest

> **Built-in AI Agent Support:** This repo ships with [`SKILL.md`](SKILL.md) and [`CLAUDE.md`](CLAUDE.md) so Claude Code, Antigravity, and Cursor automatically know how to boot the server, configure Twilio/WhatsApp/Stripe/Shopify keys, simulate Text-to-Buy flows, preview SMS segments, and test compliance guardrails via the local REST API.

Paste this single prompt into Claude Code, Antigravity, or Cursor:

> *"Clone `https://github.com/utopis/open-sms-commerce`, run `./start.sh`, wait until `/api/health` responds on port 8113, and give me the local URL so I can test the Text-to-Buy simulator and connect my Twilio, WhatsApp, Stripe, and Shopify keys."*

---

## Option 2 · 1-Command Terminal Setup (Mac / Linux)

Requires Python 3.13+, [`uv`](https://docs.astral.sh/uv/), and Node.js 20+ (only needed once to build `web/dist`):

```bash
git clone https://github.com/utopis/open-sms-commerce.git && cd open-sms-commerce && ./start.sh
```

Then open **`http://localhost:8113`** in your browser.

On first launch without live API keys, Open SMS Commerce boots in safe **DEMO DATA / dry-run** mode with deterministic sample subscribers, flows, abandoned checkouts, and threaded conversations so you can test every feature without sending real texts or creating real charges.

---

## Option 3 · Docker

```bash
git clone https://github.com/utopis/open-sms-commerce.git
cd open-sms-commerce
docker compose up --build
```

Then open **`http://localhost:8113`** in your browser. Local DuckDB storage persists in `./data`.

---

## Configuration & Environment Variables

Edit `.env` directly or use the in-app **Settings** page. Secrets are validated against newline/injection characters, masked in API responses, stored only in local `.env`, and never echoed back.

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | `8113` | HTTP port served by FastAPI + React SPA |
| `DB_PATH` | `./data/sms_commerce.duckdb` | Local DuckDB database file path |
| `BRAND_NAME` | `Solstice Goods` | Store name used in templates, STOP/HELP replies, and UI |
| `BRAND_STORE_URL` | `https://solsticegoods.example` | Base storefront URL for checkout links |
| `ABANDONED_CART_DELAY_MINUTES` | `30` | Default wait timer after Shopify checkout webhook |
| `DEFAULT_QUIET_START` | `21:00` | Quiet hours start in shopper local time (24h `HH:MM`) |
| `DEFAULT_QUIET_END` | `08:00` | Quiet hours end in shopper local time (24h `HH:MM`) |
| `DEFAULT_TIMEZONE` | `America/New_York` | Fallback IANA timezone when subscriber timezone is absent |
| `RATE_LIMIT_PER_NUMBER_PER_HOUR` | `4` | Max outbound messages per recipient per hour |
| `RATE_LIMIT_GLOBAL_PER_MINUTE` | `60` | Max outbound messages globally per minute |
| `TWILIO_ACCOUNT_SID` | *(blank)* | Twilio Account SID for live SMS sends |
| `TWILIO_AUTH_TOKEN` | *(blank)* | Twilio Auth Token (masked secret) |
| `TWILIO_FROM_NUMBER` | *(blank)* | Registered E.164 Twilio sender number (`+1...`) |
| `WHATSAPP_API_BASE` | `https://graph.facebook.com/v21.0` | Meta WhatsApp Cloud API URL or Evolution API base URL |
| `WHATSAPP_PHONE_NUMBER_ID` | *(blank)* | Meta Phone Number ID or Evolution API instance name |
| `WHATSAPP_ACCESS_TOKEN` | *(blank)* | Meta system-user token or Evolution API key (masked secret) |
| `WHATSAPP_VERIFY_TOKEN` | *(blank)* | Shared verify token for `GET /api/webhooks/whatsapp` |
| `SMS_GATEWAY_URL` | *(blank)* | Optional custom HTTP SMS gateway endpoint |
| `SMS_GATEWAY_TOKEN` | *(blank)* | Optional Bearer token for generic SMS gateway (masked secret) |
| `STRIPE_SECRET_KEY` | *(blank)* | Stripe secret key (`sk_test_...` / `sk_live_...`) for Payment Links |
| `SHOPIFY_SHOP_DOMAIN` | *(blank)* | Your `your-store.myshopify.com` domain |
| `SHOPIFY_ACCESS_TOKEN` | *(blank)* | Shopify Admin API token (`shpat_...`) for `draftOrderCreate` |
| `SHOPIFY_API_VERSION` | `2025-01` | Shopify Admin GraphQL API version |
| `SHOPIFY_WEBHOOK_SECRET` | *(blank)* | Enforces `X-Shopify-Hmac-Sha256` on Shopify checkout webhooks |
| `OPENAI_API_BASE` | *(blank)* | OpenAI-compatible base URL (OpenAI, OpenRouter, Groq, or Ollama) |
| `OPENAI_API_KEY` | *(blank)* | AI provider API key (masked secret; use `ollama` for local Ollama) |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model ID sent to `/chat/completions` |
| `WEBHOOK_SHARED_SECRET` | *(blank)* | Optional `X-Webhook-Secret` check on inbound channel webhooks |

---

## Live-Mode Setup Guide

### 1. Twilio Programmable SMS
1. Create a Twilio account, register your US A2P 10DLC Brand & Campaign (or verify a toll-free number), and purchase an SMS-capable phone number.
2. Add `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_FROM_NUMBER` in **Settings**.
3. Point your Twilio number's inbound SMS webhook (`POST`) to `https://your-host/api/webhooks/twilio`.

### 2. WhatsApp Cloud API (or Evolution API)
1. **Official Meta Cloud API (recommended for production):** In Meta Developer Portal, configure the WhatsApp Business product, generate a permanent system-user token (`whatsapp_business_messaging`), and set `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, and `WHATSAPP_VERIFY_TOKEN`. Point your Meta webhook to `https://your-host/api/webhooks/whatsapp`.
2. **Self-hosted Evolution API:** Set `WHATSAPP_API_BASE` to your Evolution API base URL (e.g. `https://evolution.your-host.example`), `WHATSAPP_PHONE_NUMBER_ID` to your instance name, and `WHATSAPP_ACCESS_TOKEN` to your Evolution API key.

### 3. Generic Webhook SMS Gateway
1. If you run an Android SMS pilot gateway (`capcom6/android-sms-gateway`), an SMPP HTTP bridge (`jookies/jasmin`), or another carrier proxy, set `SMS_GATEWAY_URL` and optional `SMS_GATEWAY_TOKEN`.
2. Forward inbound SMS webhooks to `POST /api/webhooks/sms-gateway` with JSON `{ "from_phone": "+1...", "body": "..." }`.

### 4. Stripe Payment Links & Shopify Draft Orders (Text-to-Buy)
- **Stripe:** Add `STRIPE_SECRET_KEY` (`sk_test_...` first!) so shopper **YES** replies generate real Stripe Payment Links.
- **Shopify:** Create a Custom App in Shopify Admin with `write_draft_orders`, `read_checkouts`, and `read_products` scopes. Add `SHOPIFY_SHOP_DOMAIN`, `SHOPIFY_ACCESS_TOKEN`, and `SHOPIFY_WEBHOOK_SECRET`, then subscribe Shopify `checkouts/create` and `checkouts/update` webhooks to `POST https://your-host/api/webhooks/shopify/checkout`.

### 5. AI Sales-Reply Engine (OpenAI-Compatible or Local Ollama)
- **Cloud API:** Set `OPENAI_API_BASE` (`https://api.openai.com/v1`), `OPENAI_API_KEY`, and `OPENAI_MODEL`.
- **100% Local Free AI (Ollama):** Run `ollama pull llama3.1`, then set `OPENAI_API_BASE=http://localhost:11434/v1`, `OPENAI_API_KEY=ollama`, and `OPENAI_MODEL=llama3.1`.

---

## Honest Limitations

- **US A2P 10DLC & Carrier Registration:** Sending commercial SMS in the United States requires carrier Brand and Campaign registration (10DLC) or toll-free verification, which takes days to weeks. Unregistered numbers face heavy carrier filtering; phone-based gateways are suitable only for small pilots.
- **Consent Law (TCPA / CTIA / GDPR):** Open SMS Commerce stores opt-in source/timestamp, enforces STOP/HELP/START keywords, defers quiet-hours sends, and provides a readiness checklist — **this software is not legal advice** and cannot guarantee legal compliance on its own. Confirm your opt-in disclosures and state-specific quiet hours with qualified counsel.
- **WhatsApp Templates & Unofficial Sessions:** Business-initiated WhatsApp messages outside the 24-hour customer service window require approved Meta templates on the official Cloud API. Unofficial web-session engines carry account-ban risk and should be kept to local prototypes.
- **Single-Node DuckDB & Background Scheduling:** Built as a zero-ops self-hosted app on a single host. Abandoned-cart timers and flow steps can be triggered immediately via API/UI or wired to an external scheduler/cron worker for continuous unattended execution at scale.
- **Deterministic Fallback Without Live Keys:** When no live LLM or carrier keys are configured, AI reply drafts run through deterministic catalog rules and outbound messages execute in dry-run mode (logging exact adapter payloads without charging or texting real phones).

---

## Built for the AI Commerce Community

Own your SMS & WhatsApp channel without paying per-text SaaS rent. Inside the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)**, 7–9 figure DTC brand owners and media buyers build and share free open-source e-commerce infrastructure, AI creative systems, and profitable retention playbooks.

👉 **[Join the AI Commerce Community →](https://ai-commerce-community.up.railway.app)**

---

---

## Unlock All 13+ Free E-Commerce Repos & Private AI Agent Skills

This tool is just **1 of 13+ open-source e-commerce SaaS replacements** built by the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)** — covering Creative Analytics, 1st-Party Attribution, Store & Meta Ad Spy, GEO/SEO AI Search, AI Ad Ripper, Creator CRM, Landing Page Builder, MMM Budget Planner, Server-Side Tracking, AI Helpdesk, LTV Cohorts, AI Shopping Agent, and SMS Commerce.

Inside the **[AI Commerce Community](https://ai-commerce-community.up.railway.app)** you get:
- **Every free & member-only e-commerce repo** in one place (with `SKILL.md` agent setups for Claude Code, Antigravity & Cursor)
- **Private agentic ad-creation, AI B-roll, and one-shot creative workflows**
- **50%+ off frontier AI models** and 40+ 8- and 9-figure operators sharing what is working right now

👉 **[Join the AI Commerce Community for all our other repos →](https://ai-commerce-community.up.railway.app)**


## License & Attribution

MIT License — see [LICENSE](LICENSE).

Architecture and conversational SMS/WhatsApp commerce workflows were informed by open-source community projects including [`evolution-foundation/evolution-api`](https://github.com/evolution-foundation/evolution-api), [`devlikeapro/waha`](https://github.com/devlikeapro/waha), [`brightbeanxyz/brightbean-chat`](https://github.com/brightbeanxyz/brightbean-chat), [`melgarafael/DeskcommCRM`](https://github.com/melgarafael/DeskcommCRM), [`rapidpro/rapidpro`](https://github.com/rapidpro/rapidpro), [`nyaruka/courier`](https://github.com/nyaruka/courier), [`jookies/jasmin`](https://github.com/jookies/jasmin), [`capcom6/android-sms-gateway`](https://github.com/capcom6/android-sms-gateway), and [`stripe/ai`](https://github.com/stripe/ai). Open SMS Commerce is an original MIT-licensed FastAPI + DuckDB + React implementation.
