"""Channel adapters (Twilio SMS, WhatsApp Cloud / Evolution API, Generic SMS Gateway) and checkout-link generators."""

from __future__ import annotations

import hashlib
import uuid
from typing import Any
from urllib.parse import urlencode

import httpx

from app.compliance import calculate_sms_segments, normalize_phone
from app.config import (
    get_brand_name,
    get_brand_store_url,
    get_env,
    has_live_gateway,
    has_live_shopify,
    has_live_stripe,
    has_live_twilio,
    has_live_whatsapp,
)


def resolve_adapter(channel: str, preferred_adapter: str | None = None) -> str:
    if preferred_adapter in ("twilio", "whatsapp_cloud", "generic_webhook", "demo"):
        return preferred_adapter
    if channel == "whatsapp":
        return "whatsapp_cloud"
    if has_live_twilio():
        return "twilio"
    if has_live_gateway():
        return "generic_webhook"
    return "twilio"


def dispatch_channel_message(
    *,
    channel: str,
    to_phone: str,
    body: str,
    preferred_adapter: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Send via live adapter when configured, or return exact dry-run request payload for inspection."""
    norm_to = normalize_phone(to_phone)
    adapter = resolve_adapter(channel, preferred_adapter)
    segments = calculate_sms_segments(body)
    meta = metadata or {}

    if adapter == "twilio":
        sid = get_env("TWILIO_ACCOUNT_SID", "").strip()
        token = get_env("TWILIO_AUTH_TOKEN", "").strip()
        from_num = get_env("TWILIO_FROM_NUMBER", "").strip() or "+15550100100"
        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid or 'AC_DEMO_ACCOUNT_SID'}/Messages.json"
        payload = {"To": norm_to, "From": from_num, "Body": body}

        if has_live_twilio():
            try:
                resp = httpx.post(url, data=payload, auth=(sid, token), timeout=10.0)
                resp.raise_for_status()
                data = resp.json()
                return {
                    "adapter": "twilio",
                    "mode": "live",
                    "status": "sent",
                    "external_id": data.get("sid", f"SM{uuid.uuid4().hex[:16]}"),
                    "payload": {
                        "endpoint": url,
                        "method": "POST",
                        "form": payload,
                        "segments": segments,
                        "response_status": resp.status_code,
                        "meta": meta,
                    },
                }
            except Exception as exc:
                return {
                    "adapter": "twilio",
                    "mode": "live_error_fallback",
                    "status": "failed",
                    "external_id": f"err_{uuid.uuid4().hex[:10]}",
                    "error": str(exc),
                    "payload": {
                        "endpoint": url,
                        "method": "POST",
                        "form": payload,
                        "segments": segments,
                        "error": str(exc),
                        "meta": meta,
                    },
                }

        return {
            "adapter": "twilio",
            "mode": "dry_run",
            "status": "dry_run",
            "external_id": f"SM_DEMO_{uuid.uuid4().hex[:12].upper()}",
            "payload": {
                "dry_run": True,
                "endpoint": url,
                "method": "POST",
                "headers": {"Authorization": "Basic <redacted>"},
                "form": payload,
                "segments": segments,
                "meta": meta,
            },
        }

    if adapter == "whatsapp_cloud":
        api_base = (get_env("WHATSAPP_API_BASE", "https://graph.facebook.com/v21.0") or "").rstrip("/")
        phone_id = get_env("WHATSAPP_PHONE_NUMBER_ID", "").strip() or "DEMO_WA_PHONE_ID"
        token = get_env("WHATSAPP_ACCESS_TOKEN", "").strip()
        is_evolution = "graph.facebook.com" not in api_base.lower()

        if is_evolution:
            url = f"{api_base}/message/sendText/{phone_id}"
            body_json: dict[str, Any] = {
                "number": norm_to.lstrip("+"),
                "text": body,
                "options": {"delay": 0, "presence": "composing"},
            }
            headers = {"apikey": token or "<redacted>", "Content-Type": "application/json"}
        else:
            url = f"{api_base}/{phone_id}/messages"
            body_json = {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": norm_to.lstrip("+"),
                "type": "text",
                "text": {"preview_url": True, "body": body},
            }
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

        if has_live_whatsapp():
            try:
                resp = httpx.post(url, json=body_json, headers=headers, timeout=10.0)
                resp.raise_for_status()
                data = resp.json()
                ext_id = (
                    (data.get("messages") or [{}])[0].get("id")
                    or data.get("key", {}).get("id")
                    or f"wamid.{uuid.uuid4().hex[:16]}"
                )
                return {
                    "adapter": "whatsapp_cloud",
                    "mode": "live",
                    "status": "sent",
                    "external_id": ext_id,
                    "payload": {
                        "endpoint": url,
                        "method": "POST",
                        "flavor": "evolution_api" if is_evolution else "meta_cloud_api",
                        "json": body_json,
                        "response_status": resp.status_code,
                        "meta": meta,
                    },
                }
            except Exception as exc:
                return {
                    "adapter": "whatsapp_cloud",
                    "mode": "live_error_fallback",
                    "status": "failed",
                    "external_id": f"wa_err_{uuid.uuid4().hex[:10]}",
                    "error": str(exc),
                    "payload": {
                        "endpoint": url,
                        "method": "POST",
                        "flavor": "evolution_api" if is_evolution else "meta_cloud_api",
                        "json": body_json,
                        "error": str(exc),
                        "meta": meta,
                    },
                }

        return {
            "adapter": "whatsapp_cloud",
            "mode": "dry_run",
            "status": "dry_run",
            "external_id": f"wamid.DEMO_{uuid.uuid4().hex[:12].upper()}",
            "payload": {
                "dry_run": True,
                "endpoint": url,
                "method": "POST",
                "flavor": "evolution_api" if is_evolution else "meta_cloud_api",
                "headers": {"Authorization": "Bearer <redacted>"},
                "json": body_json,
                "meta": meta,
            },
        }

    # Generic Webhook SMS Gateway
    gw_url = get_env("SMS_GATEWAY_URL", "").strip() or "https://sms-gateway.local/api/send"
    gw_token = get_env("SMS_GATEWAY_TOKEN", "").strip()
    gw_payload = {
        "to": norm_to,
        "channel": channel,
        "body": body,
        "brand": get_brand_name(),
        "segments": segments["segment_count"],
        "metadata": meta,
    }

    if has_live_gateway():
        try:
            headers = {"Content-Type": "application/json"}
            if gw_token:
                headers["Authorization"] = f"Bearer {gw_token}"
            resp = httpx.post(gw_url, json=gw_payload, headers=headers, timeout=10.0)
            resp.raise_for_status()
            return {
                "adapter": "generic_webhook",
                "mode": "live",
                "status": "sent",
                "external_id": f"gw_{uuid.uuid4().hex[:12]}",
                "payload": {
                    "endpoint": gw_url,
                    "method": "POST",
                    "json": gw_payload,
                    "response_status": resp.status_code,
                },
            }
        except Exception as exc:
            return {
                "adapter": "generic_webhook",
                "mode": "live_error_fallback",
                "status": "failed",
                "external_id": f"gw_err_{uuid.uuid4().hex[:10]}",
                "error": str(exc),
                "payload": {
                    "endpoint": gw_url,
                    "method": "POST",
                    "json": gw_payload,
                    "error": str(exc),
                },
            }

    return {
        "adapter": "generic_webhook",
        "mode": "dry_run",
        "status": "dry_run",
        "external_id": f"GW_DEMO_{uuid.uuid4().hex[:12].upper()}",
        "payload": {
            "dry_run": True,
            "endpoint": gw_url,
            "method": "POST",
            "headers": {"Authorization": "Bearer <redacted>" if gw_token else "none"},
            "json": gw_payload,
        },
    }


def generate_text_to_buy_checkout(
    *,
    customer_name: str,
    phone: str,
    items: list[dict[str, Any]],
    subtotal_usd: float,
    discount_code: str | None = None,
    discount_pct: float = 0.0,
    provider_preference: str = "auto",
) -> dict[str, Any]:
    """Generate a Stripe Payment Link, Shopify draftOrder invoiceUrl/checkoutUrl, or clearly-marked demo test link."""
    discounted_total = round(max(0.50, subtotal_usd * (1.0 - max(0.0, min(discount_pct, 80.0)) / 100.0)), 2)
    amount_cents = int(round(discounted_total * 100))
    primary_title = items[0].get("title", "Selected Cart") if items else "Selected Cart"
    norm_phone = normalize_phone(phone)

    # Exact Stripe Payment Link payload blueprint
    stripe_payload = {
        "line_items": [
            {
                "price_data": {
                    "currency": "usd",
                    "unit_amount": amount_cents,
                    "product_data": {"name": f"{primary_title} ({len(items) or 1} item(s))"},
                },
                "quantity": 1,
            }
        ],
        "metadata": {
            "source": "open_sms_commerce_text_to_buy",
            "customer_phone": norm_phone,
            "discount_code": discount_code or "",
        },
    }

    # Exact Shopify Admin GraphQL draftOrderCreate blueprint
    shopify_line_items = [
        {
            "title": str(it.get("title", "Product")),
            "quantity": int(it.get("quantity", 1)),
            "originalUnitPrice": f"{float(it.get('price', discounted_total)):.2f}",
        }
        for it in (items or [{"title": primary_title, "quantity": 1, "price": discounted_total}])
    ]
    shopify_graphql_payload = {
        "query": (
            "mutation draftOrderCreate($input: DraftOrderInput!) { "
            "draftOrderCreate(input: $input) { draftOrder { id invoiceUrl } userErrors { field message } } }"
        ),
        "variables": {
            "input": {
                "note": f"Text-to-Buy order via Open SMS Commerce for {customer_name} ({norm_phone})",
                "lineItems": shopify_line_items,
                **(
                    {
                        "appliedDiscount": {
                            "title": discount_code or "SMSVIP",
                            "value": discount_pct,
                            "valueType": "PERCENTAGE",
                        }
                    }
                    if discount_pct > 0
                    else {}
                ),
            }
        },
    }

    # 1. Live Stripe Payment Link if configured
    if provider_preference in ("auto", "stripe") and has_live_stripe():
        stripe_key = get_env("STRIPE_SECRET_KEY", "").strip()
        try:
            headers = {"Authorization": f"Bearer {stripe_key}"}
            price_resp = httpx.post(
                "https://api.stripe.com/v1/prices",
                headers=headers,
                data={
                    "currency": "usd",
                    "unit_amount": str(amount_cents),
                    "product_data[name]": f"{primary_title} - {get_brand_name()}",
                },
                timeout=10.0,
            )
            price_resp.raise_for_status()
            price_id = price_resp.json()["id"]
            link_resp = httpx.post(
                "https://api.stripe.com/v1/payment_links",
                headers=headers,
                data={
                    "line_items[0][price]": price_id,
                    "line_items[0][quantity]": "1",
                    "metadata[source]": "open_sms_commerce",
                    "metadata[phone]": norm_phone,
                },
                timeout=10.0,
            )
            link_resp.raise_for_status()
            link_data = link_resp.json()
            return {
                "provider": "stripe",
                "mode": "live",
                "is_demo": False,
                "checkout_url": link_data["url"],
                "external_id": link_data["id"],
                "total_usd": discounted_total,
                "discount_code": discount_code,
                "payload": {"stripe_payment_link": stripe_payload, "stripe_id": link_data["id"]},
            }
        except Exception as exc:
            # Fall through to clearly marked fallback payload with error context
            stripe_payload["live_error"] = str(exc)

    # 2. Live Shopify Admin draftOrderCreate if configured
    if provider_preference in ("auto", "shopify") and has_live_shopify():
        domain = get_env("SHOPIFY_SHOP_DOMAIN", "").strip()
        token = get_env("SHOPIFY_ACCESS_TOKEN", "").strip()
        version = get_env("SHOPIFY_API_VERSION", "2025-01").strip() or "2025-01"
        try:
            resp = httpx.post(
                f"https://{domain}/admin/api/{version}/graphql.json",
                headers={
                    "X-Shopify-Access-Token": token,
                    "Content-Type": "application/json",
                },
                json=shopify_graphql_payload,
                timeout=10.0,
            )
            resp.raise_for_status()
            data = resp.json()
            draft = (data.get("data") or {}).get("draftOrderCreate", {}).get("draftOrder")
            if draft and draft.get("invoiceUrl"):
                return {
                    "provider": "shopify_draft_order",
                    "mode": "live",
                    "is_demo": False,
                    "checkout_url": draft["invoiceUrl"],
                    "external_id": draft["id"],
                    "total_usd": discounted_total,
                    "discount_code": discount_code,
                    "payload": {"shopify_draft_order": shopify_graphql_payload, "draft_order_id": draft["id"]},
                }
        except Exception as exc:
            shopify_graphql_payload["live_error"] = str(exc)

    # 3. Demo / dry-run clearly-marked test link
    token_seed = f"{norm_phone}:{primary_title}:{discounted_total}:{uuid.uuid4().hex[:8]}"
    short_tok = hashlib.sha256(token_seed.encode("utf-8")).hexdigest()[:12]
    query_params: dict[str, str] = {
        "mode": "DEMO_TEST_LINK",
        "total": f"{discounted_total:.2f}",
    }
    if discount_code:
        query_params["discount"] = discount_code
    base_url = get_brand_store_url()
    demo_url = f"{base_url}/demo-test-checkout/{short_tok}?{urlencode(query_params)}"

    return {
        "provider": "demo_checkout_simulator",
        "mode": "dry_run",
        "is_demo": True,
        "checkout_url": demo_url,
        "external_id": f"demo_chk_{short_tok}",
        "total_usd": discounted_total,
        "discount_code": discount_code,
        "payload": {
            "dry_run": True,
            "notice": "Clearly-marked TEST link generated in Demo Mode (no real charge created).",
            "stripe_payment_link_preview": stripe_payload,
            "shopify_draft_order_preview": shopify_graphql_payload,
        },
    }
