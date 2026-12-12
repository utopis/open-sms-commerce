"""AI sales-reply draft generator grounded in the store catalog (OpenAI-compatible + deterministic fallback)."""

from __future__ import annotations

from typing import Any

import httpx

from app.config import get_brand_name, get_env, has_live_ai


def _match_catalog_products(text: str, products: list[dict[str, Any]]) -> list[dict[str, Any]]:
    lower = (text or "").lower()
    scored: list[tuple[int, dict[str, Any]]] = []
    for p in products:
        haystack = f"{p.get('title', '')} {p.get('variant', '')} {p.get('sku', '')}".lower()
        score = 0
        for tok in lower.split():
            clean = tok.strip("?!.,")
            if len(clean) >= 3 and clean in haystack:
                score += 1
        if score > 0:
            scored.append((score, p))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [pair[1] for pair in scored[:3]] or products[:2]


def generate_sales_reply_draft(
    *,
    customer_name: str,
    channel: str,
    messages: list[dict[str, Any]],
    products: list[dict[str, Any]],
    active_discount_code: str | None = None,
    pending_checkout: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a catalog-grounded SMS/WhatsApp sales reply draft."""
    brand = get_brand_name()
    first_name = (customer_name or "there").strip().split()[0]
    shopper_msgs = [m for m in messages if m.get("direction") == "inbound"]
    latest_inbound = shopper_msgs[-1]["body"] if shopper_msgs else "Looking for product recommendations"
    matched = _match_catalog_products(latest_inbound, products)

    if has_live_ai():
        api_base = (get_env("OPENAI_API_BASE", "https://api.openai.com/v1") or "https://api.openai.com/v1").rstrip("/")
        api_key = get_env("OPENAI_API_KEY", "").strip() or "ollama"
        model = get_env("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"

        catalog_lines = "\n".join(
            f"- {p['title']} ({p['variant']}) | SKU {p['sku']} | ${p['price_usd']:.2f} | {p['inventory']} in stock"
            for p in products[:8]
        )
        transcript = "\n".join(
            f"{m['direction'].upper()}: {m['body']}" for m in messages[-6:]
        )
        system_prompt = (
            f"You are an SMS & WhatsApp sales concierge for {brand}. "
            "Write concise, high-converting, human-sounding text replies (under 240 chars for SMS). "
            "Only quote products, variants, and prices from the catalog below. Never invent discounts unless listed. "
            "Encourage 1-reply text-to-buy ('Reply YES and I will text your 1-tap checkout link').\n\n"
            f"Catalog:\n{catalog_lines}"
        )
        user_prompt = (
            f"Channel: {channel}\nCustomer: {customer_name}\n"
            f"Active discount: {active_discount_code or 'None'}\n"
            f"Pending checkout subtotal: {pending_checkout.get('subtotal_usd') if pending_checkout else 'None'}\n\n"
            f"Recent messages:\n{transcript}\n\n"
            "Draft the next single outbound sales reply:"
        )
        try:
            resp = httpx.post(
                f"{api_base}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "temperature": 0.4,
                    "max_tokens": 180,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=15.0,
            )
            resp.raise_for_status()
            data = resp.json()
            text = (data["choices"][0]["message"]["content"] or "").strip()
            if text:
                return {
                    "draft": text,
                    "source": "live_llm",
                    "model": model,
                    "matched_skus": [p["sku"] for p in matched],
                }
        except Exception:
            pass

    # Deterministic rules-based sales fallback (grounded in catalog)
    lower = latest_inbound.lower()
    top = matched[0] if matched else {"title": "Daily Hydration Mix", "variant": "30-Pack", "price_usd": 42.0, "sku": "HYD-30"}
    second = matched[1] if len(matched) > 1 else None
    disc_note = f" Use code {active_discount_code} at checkout." if active_discount_code else ""

    if any(w in lower for w in ("discount", "code", "coupon", "deal", "off", "promo")):
        code = active_discount_code or "VIP15"
        draft = (
            f"Hey {first_name}! I unlocked {code} for 15% off your {brand} order. "
            f"Want me to set up your {top['title']} ({top['variant']}, ${top['price_usd']:.2f})? "
            "Reply YES and I'll send your 1-tap checkout link."
        )
    elif any(w in lower for w in ("ship", "shipping", "deliver", "fast", "arrive")):
        draft = (
            f"Hi {first_name} — orders over $50 ship free via 2-day priority from our US warehouse! "
            f"Your {top['title']} (${top['price_usd']:.2f}) is in stock and ships today.{disc_note} "
            "Reply YES to grab your instant checkout link."
        )
    elif any(w in lower for w in ("flavor", "size", "variant", "recommend", "best", "which", "option")):
        alt = f" or {second['title']} ({second['variant']}, ${second['price_usd']:.2f})" if second else ""
        draft = (
            f"Hey {first_name}! Most shoppers start with {top['title']} ({top['variant']}, ${top['price_usd']:.2f}){alt}. "
            f"Both are in stock right now.{disc_note} Reply YES and I'll text your 1-tap checkout link."
        )
    elif pending_checkout:
        sub = float(pending_checkout.get("subtotal_usd", top["price_usd"]))
        draft = (
            f"Hey {first_name}, your ${sub:.2f} {brand} cart is still reserved for you.{disc_note} "
            "Reply YES to finish in 1 tap with your saved checkout link, or let me know if you have any questions!"
        )
    else:
        draft = (
            f"Hey {first_name}! Thanks for texting {brand}. "
            f"Our {top['title']} ({top['variant']}, ${top['price_usd']:.2f}) is in stock and ready to ship.{disc_note} "
            "Reply YES and I'll send your instant checkout link."
        )

    return {
        "draft": draft,
        "source": "deterministic_fallback",
        "model": "rules-catalog-v1",
        "matched_skus": [p["sku"] for p in matched],
    }
