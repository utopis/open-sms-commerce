# CLAUDE.md — Open SMS Commerce

You are operating **Open SMS Commerce**, a self-hosted SMS & WhatsApp commerce engine with Text-to-Buy, abandoned-cart recovery, visual flows, broadcast campaigns, 2-way AI inbox, and server-side compliance guardrails (FastAPI + DuckDB + React on port `8113`).

## Agent Startup Protocol

1. **Read `SKILL.md` first** for the full REST API reference, `.env` keys, and operator workflows.
2. **Boot the app** by running `./start.sh` (or `PORT=8123 ./start.sh` if port `8113` is busy).
3. **Verify readiness** with `curl -s http://localhost:8113/api/health` and confirm `"status": "ok"`.
4. **Automate via the local REST API** (`http://localhost:8113/api/...`) to configure Twilio/WhatsApp/Stripe/Shopify/AI keys (`PUT /api/settings`), simulate abandoned checkouts & Text-to-Buy (`POST /api/webhooks/shopify/checkout`), preview/send campaigns (`POST /api/campaigns/preview`), test STOP/HELP compliance (`POST /api/compliance/test-keyword`), and manage the 2-way inbox.

## Guardrails

- Never print or echo raw secret tokens from `.env` back into chat.
- Respect opt-out and quiet-hours compliance guardrails; do not send live messages to real customer phone numbers without explicit user confirmation.
- Always run backend tests (`uv run --extra dev pytest -q`) and frontend checks (`cd web && npx tsc --noEmit && npm run build`) after code changes.
