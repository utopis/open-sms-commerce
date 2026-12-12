# Build Notes — Open SMS Commerce

## Summary of What Was Built

Built **Open SMS Commerce** ("Free SMS Commerce"), a standalone, self-hosted SMS & WhatsApp commerce engine for e-commerce brands using Python 3.13 + FastAPI + DuckDB (`uv`) on the backend and Vite + React + TypeScript + Tailwind + Recharts on the frontend (port `8113`).

### Backend (`app/`)
- `app/config.py`: Managed `.env` configuration for store defaults, quiet hours, rate throttling, Twilio SMS, WhatsApp Cloud API / Evolution API, Generic Webhook SMS Gateway, Stripe Payment Links, Shopify Admin & Checkout Webhooks, OpenAI-compatible AI, and webhook security. Enforces strict validation, blocks newline/control/shell `.env` injection, masks secret values, and never echoes raw secrets back.
- `app/db.py`: Thread-safe DuckDB persistence (`data/sms_commerce.duckdb`) covering `products`, `subscribers`, `consent_events`, `flows`, `campaigns`, `abandoned_checkouts`, `conversations`, `messages`, and `compliance_checklist`, plus revenue attribution and per-flow ROI analytics.
- `app/compliance.py`: Server-side compliance guardrails executed on every outbound message:
  - GSM-7 (basic + extended septets, 160/153 limits) vs. UCS-2 (70/67 limits) segment calculator.
  - Automatic inbound keyword interception for `STOP`, `STOPALL`, `UNSUBSCRIBE`, `CANCEL`, `END`, `QUIT` (opt-out + suppression + confirmation), `HELP`/`INFO` (support reply), and `START`/`UNSTOP` (re-subscribe).
  - Shopper-timezone quiet hours deferral using Python `zoneinfo.ZoneInfo`.
  - Per-number hourly cap and global per-minute rate throttling.
- `app/channels.py`: Multi-channel outbound adapters for Twilio Programmable SMS, WhatsApp Cloud API (with Evolution API base-URL mode), and Generic Webhook SMS Gateway, plus 1-reply Text-to-Buy checkout link builder (live Stripe Payment Link, live Shopify Admin GraphQL `draftOrderCreate` `invoiceUrl`, or clearly-marked `DEMO_TEST_LINK` with full inspectable request payloads).
- `app/ai_sales.py`: Catalog-grounded AI sales-reply draft engine supporting any OpenAI-compatible `/chat/completions` endpoint (including local Ollama) with a deterministic rules-based fallback in demo mode.
- `app/seed.py`: Deterministic, clearly-labeled demo dataset (`Solstice Goods`) with 6 products, 14 subscribers (including 2 STOP opt-outs), 4 flow templates/flows (Abandoned Cart Text-to-Buy, Post-Purchase WhatsApp Upsell, VIP Early-Access Drop, 60-Day Replenishment Winback), 3 campaigns, 5 abandoned checkouts, 5 threaded SMS/WhatsApp conversations, Outbox compliance examples, and 10 US 10DLC / TCPA checklist items.
- `app/main.py`: FastAPI REST API + SPA static server with clean 4xx validation error serialization (`RequestValidationError` & `ValueError` handlers) and 404 JSON for unknown `/api/*` paths.

### Frontend (`web/`)
- Obsidian dark-mode UI (`#09090b` canvas, `#111114` cards, subtle borders, `#10b981` emerald accent) with persistent light-mode toggle (`localStorage` key `sms_commerce_theme` + anti-flash script in `web/index.html`).
- Responsive desktop sidebar + mobile top bar and slide-out drawer, `DEMO DATA` / `LIVE MODE` status badge, and footer CTA linking to `https://ai-commerce-community.up.railway.app`.
- 7 pages:
  - `/` (`OverviewPage.tsx`): Attributed revenue KPIs (demo-labeled), 7-day Recharts AreaChart, SMS vs. WhatsApp BarChart, Per-Flow ROI table, CSV export buttons.
  - `/inbox` (`InboxPage.tsx`): 2-way SMS & WhatsApp threaded inbox, AI sales-reply drafts, instant Send Checkout Link and Apply Discount actions, Human Takeover toggle, and inline shopper reply simulator (`YES`, `HELP`, `STOP`, `START`, or custom).
  - `/flows` (`FlowsPage.tsx`): Drag-and-drop Visual Flow Builder (`trigger`, `wait`, `condition`, `send_sms`, `send_whatsapp`, `offer_discount`, `text_to_buy`), template cloning, Live Flow Trigger Simulator, and Abandoned Checkout Queue with Shopify webhook simulator.
  - `/campaigns` (`CampaignsPage.tsx`): Broadcast composer with live GSM-7 vs. UCS-2 encoding and segment preview, quiet-hours count, and compliance-enforced dry-run send.
  - `/compliance` (`CompliancePage.tsx`): Subscriber opt-in/opt-out manager, Consent Ledger, interactive STOP/HELP/START keyword tester, and US 10DLC / TCPA Readiness Checklist (informational only, not legal advice).
  - `/outbox` (`OutboxPage.tsx`): Channel adapter status grid, inbound webhook testers (Twilio, WhatsApp, Generic SMS Gateway), and Outbox / Message Log with expandable JSON payload inspector.
  - `/settings` (`SettingsPage.tsx`): Grouped `.env` key editor with masked secrets, validation error feedback, and Reset Demo Data control.

### Infrastructure & Packaging
- `start.sh` (executable): Copies `.env.example` to `.env` if missing, enforces active loopback connect + `SO_REUSEADDR` bind port check (exits 1 with a clear message if busy), runs `uv sync --extra dev`, builds `web/dist` if missing, and launches `uvicorn` on `PORT` (default `8113`).
- `Dockerfile`, `docker-compose.yml`, `.env.example`, `.gitignore`, `.dockerignore`, `LICENSE` (MIT), `pyproject.toml`, `uv.lock`, `README.md`.

---

## API Routes

### System & Attribution
- `GET /api/health`
- `GET /api/analytics`
- `GET /api/products`
- `POST /api/demo/reset`

### 2-Way SMS & WhatsApp Inbox
- `GET /api/conversations`
- `POST /api/conversations`
- `GET /api/conversations/{conv_id}`
- `PATCH /api/conversations/{conv_id}`
- `DELETE /api/conversations/{conv_id}`
- `POST /api/conversations/{conv_id}/messages`
- `POST /api/conversations/{conv_id}/ai-draft`
- `POST /api/conversations/{conv_id}/checkout-link`
- `POST /api/conversations/{conv_id}/apply-discount`

### Abandoned Checkouts & Text-to-Buy
- `GET /api/checkouts`
- `POST /api/webhooks/shopify/checkout`
- `POST /api/checkouts/{checkout_id}/trigger-recovery`
- `POST /api/checkouts/{checkout_id}/reply-yes`
- `POST /api/checkouts/{checkout_id}/mark-recovered`
- `DELETE /api/checkouts/{checkout_id}`

### Visual Flow Builder & Simulator
- `GET /api/flows`
- `POST /api/flows`
- `GET /api/flows/{flow_id}`
- `PATCH /api/flows/{flow_id}`
- `DELETE /api/flows/{flow_id}`
- `POST /api/flows/{flow_id}/duplicate`
- `POST /api/flows/{flow_id}/simulate`

### Broadcast Campaigns
- `GET /api/campaigns`
- `POST /api/campaigns/preview`
- `POST /api/campaigns`
- `PATCH /api/campaigns/{campaign_id}`
- `DELETE /api/campaigns/{campaign_id}`
- `POST /api/campaigns/{campaign_id}/send`

### Subscribers, Consent Ledger & Compliance
- `GET /api/subscribers`
- `POST /api/subscribers`
- `PATCH /api/subscribers/{sub_id}`
- `DELETE /api/subscribers/{sub_id}`
- `GET /api/compliance/ledger`
- `POST /api/compliance/test-keyword`
- `GET /api/compliance/checklist`
- `PATCH /api/compliance/checklist/{item_id}`

### Outbox, Inbound Webhooks, Exports & Settings
- `GET /api/outbox`
- `POST /api/webhooks/twilio`
- `GET /api/webhooks/whatsapp`
- `POST /api/webhooks/whatsapp`
- `POST /api/webhooks/sms-gateway`
- `GET /api/exports/subscribers.csv`
- `GET /api/exports/messages.csv`
- `GET /api/exports/flows.csv`
- `GET /api/settings`
- `PUT /api/settings`

---

## Observed Test, Build & Live Smoke Results

### 1. Automated Pytest Suite
Command: `uv run pytest -q`
- Result: **`8 passed, 1 warning in 4.53s`** (exit code `0`; warning is upstream Starlette deprecation notice regarding `httpx` in `TestClient`).

### 2. Frontend Build & TypeScript Check
Command: `cd web && npm install && npm run build && npx tsc --noEmit`
- `npm install`: `audited 173 packages`, `found 0 vulnerabilities`.
- `npm run build` (`tsc -b && vite build`): `✓ 2002 modules transformed`, `✓ built in 2.36s`, generated:
  - `dist/index.html` (`1.06 kB`)
  - `dist/assets/index-CRfXyk2s.css` (`20.79 kB`)
  - `dist/assets/index-Dm3whKVo.js` (`666.94 kB`)
- `npx tsc --noEmit`: exit code `0` (zero errors).

### 3. Live Server Boot (`./start.sh`) & `curl` Route Verification
Booted via `./start.sh` on port `8113` and verified:
- Port-in-use guard: running a second `./start.sh` while server was running exited with code `1` and printed `Error: Port 8113 is already in use.`
- SPA & GET routes (all returned HTTP `200`): `/`, `/api/health`, `/api/analytics`, `/api/products`, `/api/conversations`, `/api/checkouts`, `/api/flows`, `/api/campaigns`, `/api/subscribers`, `/api/compliance/ledger`, `/api/compliance/checklist`, `/api/outbox`, `/api/settings`, `/api/webhooks/whatsapp?hub.mode=subscribe&hub.challenge=LIVEOK`.
- CSV exports (all returned HTTP `200`): `/api/exports/subscribers.csv`, `/api/exports/messages.csv`, `/api/exports/flows.csv`.
- Write / CRUD / Webhook / Simulator routes:
  - Subscribers `POST` (`201`) -> `PATCH` (`200`) -> `DELETE` (`200`)
  - Shopify Checkout Webhook `POST` (`201`) -> `trigger-recovery` (`200`) -> `reply-yes` (`200`) -> `mark-recovered` (`200`) -> `DELETE` (`200`)
  - Flows `POST` (`201`) -> `simulate` (`200`) -> `duplicate` (`201`) -> `DELETE` (`200`)
  - Campaigns `preview` (`200`) -> `POST` (`201`) -> `send` (`200`) -> `DELETE` (`200`)
  - Conversations `POST` (`201`) -> `ai-draft` (`200`) -> `apply-discount` (`200`) -> `checkout-link` (`200`) -> `messages` (`201`) -> `DELETE` (`200`)
  - Compliance & Inbound Webhooks: `POST /api/compliance/test-keyword` (`200`), `POST /api/webhooks/twilio` (`201`), `POST /api/webhooks/whatsapp` (`201`), `POST /api/webhooks/sms-gateway` (`201`).
- Bad-input checks (all returned `4xx`, zero `500`s): unknown route (`404`), bad subscriber filter (`400`), invalid phone (`422`), missing checkout phone (`400`), missing Twilio Body (`400`), `.env` newline injection (`400`), unknown setting key (`400`).
- Demo reset: `POST /api/demo/reset` (`200`).

### 4. Cleanup & Compliance Scan
- Server stopped and port `8113` confirmed **FREE** (neither IPv4 `127.0.0.1:8113` nor IPv6 `[::1]:8113` listening).
- Content audit across all 41 source files confirmed zero CJK characters, zero prohibited geographic terms, and zero competitor vendor brand names.
