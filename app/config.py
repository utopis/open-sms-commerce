"""Configuration, integration readiness, and safe .env management for Open SMS Commerce."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import dotenv_values, load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
ENV_PATH = PROJECT_ROOT / ".env"
ENV_EXAMPLE_PATH = PROJECT_ROOT / ".env.example"

load_dotenv(ENV_PATH, override=False)

MANAGED_ENV_KEYS: list[dict[str, Any]] = [
    {
        "key": "BRAND_NAME",
        "group": "general",
        "label": "Brand Name",
        "secret": False,
        "placeholder": "Solstice Goods",
        "help": "Displayed in SMS/WhatsApp signatures, STOP/HELP replies, and the UI.",
    },
    {
        "key": "BRAND_STORE_URL",
        "group": "general",
        "label": "Storefront Base URL",
        "secret": False,
        "placeholder": "https://solsticegoods.example",
        "help": "Used for cart permalinks and storefront checkout links.",
    },
    {
        "key": "ABANDONED_CART_DELAY_MINUTES",
        "group": "general",
        "label": "Default Abandoned-Cart Delay (min)",
        "secret": False,
        "placeholder": "30",
        "help": "Minutes to wait after a Shopify checkout webhook before triggering recovery (1 to 1440).",
    },
    {
        "key": "DEFAULT_QUIET_START",
        "group": "compliance",
        "label": "Quiet Hours Start (Shopper Local HH:MM)",
        "secret": False,
        "placeholder": "21:00",
        "help": "24-hour local time when outbound promotional texts pause (default 21:00 / 9 PM).",
    },
    {
        "key": "DEFAULT_QUIET_END",
        "group": "compliance",
        "label": "Quiet Hours End (Shopper Local HH:MM)",
        "secret": False,
        "placeholder": "08:00",
        "help": "24-hour local time when outbound texts resume (default 08:00 / 8 AM).",
    },
    {
        "key": "DEFAULT_TIMEZONE",
        "group": "compliance",
        "label": "Fallback Shopper Timezone (IANA)",
        "secret": False,
        "placeholder": "America/New_York",
        "help": "Used when a subscriber has no timezone on file (e.g. America/New_York, America/Los_Angeles).",
    },
    {
        "key": "RATE_LIMIT_PER_NUMBER_PER_HOUR",
        "group": "compliance",
        "label": "Per-Number Hourly Cap",
        "secret": False,
        "placeholder": "4",
        "help": "Maximum outbound messages to a single phone number per hour (1 to 100).",
    },
    {
        "key": "RATE_LIMIT_GLOBAL_PER_MINUTE",
        "group": "compliance",
        "label": "Global Per-Minute Throttle",
        "secret": False,
        "placeholder": "60",
        "help": "Maximum outbound messages across all recipients per minute (1 to 10000).",
    },
    {
        "key": "TWILIO_ACCOUNT_SID",
        "group": "twilio",
        "label": "Twilio Account SID",
        "secret": False,
        "placeholder": "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
        "help": "Twilio Account SID for live programmable SMS sends.",
    },
    {
        "key": "TWILIO_AUTH_TOKEN",
        "group": "twilio",
        "label": "Twilio Auth Token",
        "secret": True,
        "placeholder": "auth_token...",
        "help": "Stored only in local .env; never returned in API responses.",
    },
    {
        "key": "TWILIO_FROM_NUMBER",
        "group": "twilio",
        "label": "Twilio From Number (E.164)",
        "secret": False,
        "placeholder": "+15551234567",
        "help": "Registered 10DLC, toll-free, or short-code sender number in E.164 format.",
    },
    {
        "key": "WHATSAPP_API_BASE",
        "group": "whatsapp",
        "label": "WhatsApp API Base URL",
        "secret": False,
        "placeholder": "https://graph.facebook.com/v21.0",
        "help": "Meta Cloud API base URL, or your self-hosted Evolution API URL.",
    },
    {
        "key": "WHATSAPP_PHONE_NUMBER_ID",
        "group": "whatsapp",
        "label": "WhatsApp Phone Number ID / Instance",
        "secret": False,
        "placeholder": "102938475610",
        "help": "Meta WhatsApp Cloud API Phone Number ID (or Evolution API instance name).",
    },
    {
        "key": "WHATSAPP_ACCESS_TOKEN",
        "group": "whatsapp",
        "label": "WhatsApp Access Token / API Key",
        "secret": True,
        "placeholder": "EAA...",
        "help": "System user token with whatsapp_business_messaging permission (or Evolution API key).",
    },
    {
        "key": "WHATSAPP_VERIFY_TOKEN",
        "group": "whatsapp",
        "label": "WhatsApp Webhook Verify Token",
        "secret": True,
        "placeholder": "verify-token-...",
        "help": "Shared verify token validated on GET /api/webhooks/whatsapp challenge.",
    },
    {
        "key": "SMS_GATEWAY_URL",
        "group": "gateway",
        "label": "Generic SMS Gateway Webhook URL",
        "secret": False,
        "placeholder": "https://sms-gateway.local/api/send",
        "help": "Optional custom HTTP SMS gateway (e.g. Android SMS Gateway, Jasmin HTTP API, or carrier proxy).",
    },
    {
        "key": "SMS_GATEWAY_TOKEN",
        "group": "gateway",
        "label": "Generic SMS Gateway Bearer Token",
        "secret": True,
        "placeholder": "gw_token_...",
        "help": "Sent as Authorization: Bearer <token> when calling SMS_GATEWAY_URL.",
    },
    {
        "key": "STRIPE_SECRET_KEY",
        "group": "stripe",
        "label": "Stripe Secret Key",
        "secret": True,
        "placeholder": "sk_test_... or sk_live_...",
        "help": "Used to generate real Stripe Payment Links when a shopper replies YES to buy.",
    },
    {
        "key": "SHOPIFY_SHOP_DOMAIN",
        "group": "shopify",
        "label": "Shopify Shop Domain",
        "secret": False,
        "placeholder": "your-store.myshopify.com",
        "help": "Your .myshopify.com domain without https://.",
    },
    {
        "key": "SHOPIFY_ACCESS_TOKEN",
        "group": "shopify",
        "label": "Shopify Admin API Access Token",
        "secret": True,
        "placeholder": "shpat_...",
        "help": "Admin API token with write_draft_orders, read_products, read_checkouts scopes.",
    },
    {
        "key": "SHOPIFY_API_VERSION",
        "group": "shopify",
        "label": "Shopify Admin API Version",
        "secret": False,
        "placeholder": "2025-01",
        "help": "Shopify GraphQL Admin API version (YYYY-MM).",
    },
    {
        "key": "SHOPIFY_WEBHOOK_SECRET",
        "group": "shopify",
        "label": "Shopify Webhook Signing Secret",
        "secret": True,
        "placeholder": "shpss_...",
        "help": "When set, POST /api/webhooks/shopify/checkout enforces X-Shopify-Hmac-Sha256.",
    },
    {
        "key": "OPENAI_API_BASE",
        "group": "ai",
        "label": "OpenAI-Compatible API Base URL",
        "secret": False,
        "placeholder": "https://api.openai.com/v1 or http://localhost:11434/v1",
        "help": "Works with OpenAI, OpenRouter, Groq, Together, or local Ollama.",
    },
    {
        "key": "OPENAI_API_KEY",
        "group": "ai",
        "label": "AI Provider API Key",
        "secret": True,
        "placeholder": "sk-... (or 'ollama' for local Ollama)",
        "help": "Used for AI sales-reply drafts in the 2-way inbox.",
    },
    {
        "key": "OPENAI_MODEL",
        "group": "ai",
        "label": "AI Model Name",
        "secret": False,
        "placeholder": "gpt-4o-mini",
        "help": "Model ID sent to /chat/completions.",
    },
    {
        "key": "WEBHOOK_SHARED_SECRET",
        "group": "webhooks",
        "label": "Inbound Webhook Shared Secret",
        "secret": True,
        "placeholder": "whsec_...",
        "help": "Optional X-Webhook-Secret header check on inbound Twilio/WhatsApp/Gateway webhooks.",
    },
]

ALLOWED_ENV_KEYS = {item["key"] for item in MANAGED_ENV_KEYS}
SECRET_KEYS = {item["key"] for item in MANAGED_ENV_KEYS if item["secret"]}

_SHOP_DOMAIN_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9-]{0,100}\.myshopify\.com$")
_API_VERSION_RE = re.compile(r"^\d{4}-\d{2}$")
_HHMM_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_E164_RE = re.compile(r"^\+?[1-9]\d{6,14}$")
_CONTROL_CHARS_RE = re.compile(r"[\r\n\x00]")


def get_env_path() -> Path:
    custom = os.getenv("SMS_COMMERCE_ENV_PATH")
    if custom:
        return Path(custom)
    return ENV_PATH


def get_db_path() -> Path:
    custom = os.getenv("DB_PATH")
    if custom:
        return Path(custom)
    return DATA_DIR / "sms_commerce.duckdb"


def get_env(key: str, default: str = "") -> str:
    """Read setting prioritizing process env, then local .env file."""
    val = os.getenv(key)
    if val is not None and val != "":
        return val
    env_file = get_env_path()
    if env_file.exists():
        file_vals = dotenv_values(env_file)
        fval = file_vals.get(key)
        if fval:
            return str(fval)
    return default


def get_port() -> int:
    try:
        return int(get_env("PORT", "8113"))
    except ValueError:
        return 8113


def get_brand_name() -> str:
    return get_env("BRAND_NAME", "Solstice Goods")


def get_brand_store_url() -> str:
    return get_env("BRAND_STORE_URL", "https://solsticegoods.example").rstrip("/")


def get_abandoned_cart_delay_minutes() -> int:
    try:
        val = int(get_env("ABANDONED_CART_DELAY_MINUTES", "30"))
        return max(1, min(val, 1440))
    except ValueError:
        return 30


def get_quiet_hours() -> tuple[str, str]:
    start = get_env("DEFAULT_QUIET_START", "21:00").strip()
    end = get_env("DEFAULT_QUIET_END", "08:00").strip()
    if not _HHMM_RE.match(start):
        start = "21:00"
    if not _HHMM_RE.match(end):
        end = "08:00"
    return start, end


def get_default_timezone() -> str:
    tz = get_env("DEFAULT_TIMEZONE", "America/New_York").strip()
    try:
        ZoneInfo(tz)
        return tz
    except ZoneInfoNotFoundError:
        return "America/New_York"


def get_rate_limit_per_number_per_hour() -> int:
    try:
        return max(1, min(int(get_env("RATE_LIMIT_PER_NUMBER_PER_HOUR", "4")), 100))
    except ValueError:
        return 4


def get_rate_limit_global_per_minute() -> int:
    try:
        return max(1, min(int(get_env("RATE_LIMIT_GLOBAL_PER_MINUTE", "60")), 10000))
    except ValueError:
        return 60


def mask_value(value: str, is_secret: bool) -> str:
    if not value:
        return ""
    if not is_secret:
        return value
    if len(value) <= 6:
        return "••••••"
    return f"{value[:3]}••••••{value[-4:]}"


def get_masked_settings() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in MANAGED_ENV_KEYS:
        raw = get_env(item["key"], "").strip()
        rows.append(
            {
                **item,
                "configured": bool(raw),
                "masked_value": mask_value(raw, item["secret"]),
            }
        )
    return rows


def has_live_twilio() -> bool:
    return bool(
        get_env("TWILIO_ACCOUNT_SID", "").strip()
        and get_env("TWILIO_AUTH_TOKEN", "").strip()
        and get_env("TWILIO_FROM_NUMBER", "").strip()
    )


def has_live_whatsapp() -> bool:
    return bool(
        get_env("WHATSAPP_PHONE_NUMBER_ID", "").strip()
        and get_env("WHATSAPP_ACCESS_TOKEN", "").strip()
    )


def has_live_gateway() -> bool:
    return bool(get_env("SMS_GATEWAY_URL", "").strip())


def has_live_stripe() -> bool:
    return bool(get_env("STRIPE_SECRET_KEY", "").strip())


def has_live_shopify() -> bool:
    return bool(
        get_env("SHOPIFY_SHOP_DOMAIN", "").strip()
        and get_env("SHOPIFY_ACCESS_TOKEN", "").strip()
    )


def has_live_ai() -> bool:
    key = get_env("OPENAI_API_KEY", "").strip()
    base = get_env("OPENAI_API_BASE", "").strip()
    if key:
        return True
    if base and ("localhost" in base or "127.0.0.1" in base):
        return True
    return False


def has_any_live_keys() -> bool:
    return any(
        [
            has_live_twilio(),
            has_live_whatsapp(),
            has_live_gateway(),
            has_live_stripe(),
            has_live_shopify(),
            has_live_ai(),
        ]
    )


def get_integrations_status() -> list[dict[str, Any]]:
    return [
        {
            "id": "twilio",
            "name": "Twilio Programmable SMS",
            "mode": "live" if has_live_twilio() else "demo",
            "configured": has_live_twilio(),
            "detail": (
                f"Sending from {get_env('TWILIO_FROM_NUMBER')}"
                if has_live_twilio()
                else "Dry-run mode: exact Twilio API payloads logged in Outbox."
            ),
        },
        {
            "id": "whatsapp",
            "name": "WhatsApp Cloud / Evolution API",
            "mode": "live" if has_live_whatsapp() else "demo",
            "configured": has_live_whatsapp(),
            "detail": (
                f"Connected via {get_env('WHATSAPP_API_BASE', 'https://graph.facebook.com/v21.0')}"
                if has_live_whatsapp()
                else "Dry-run mode: Meta Cloud API & Evolution-compatible payloads logged in Outbox."
            ),
        },
        {
            "id": "generic_webhook",
            "name": "Generic Webhook SMS Gateway",
            "mode": "live" if has_live_gateway() else "demo",
            "configured": has_live_gateway(),
            "detail": (
                f"Posting to {get_env('SMS_GATEWAY_URL')}"
                if has_live_gateway()
                else "Dry-run mode: ready for custom HTTP / Android / SMPP gateway URL."
            ),
        },
        {
            "id": "stripe",
            "name": "Stripe Payment Links",
            "mode": "live" if has_live_stripe() else "demo",
            "configured": has_live_stripe(),
            "detail": (
                "Live Stripe Payment Links active for YES text-to-buy replies."
                if has_live_stripe()
                else "Demo mode: generates clearly-marked test links with exact Stripe API payloads."
            ),
        },
        {
            "id": "shopify",
            "name": "Shopify Checkouts & Draft Orders",
            "mode": "live" if has_live_shopify() else "demo",
            "configured": has_live_shopify(),
            "detail": (
                f"Connected to {get_env('SHOPIFY_SHOP_DOMAIN')}"
                if has_live_shopify()
                else "Demo mode: webhook receiver active; draftOrderCreate payloads simulated."
            ),
        },
        {
            "id": "ai",
            "name": "AI Sales-Reply Engine",
            "mode": "live" if has_live_ai() else "demo",
            "configured": has_live_ai(),
            "detail": (
                f"OpenAI-compatible ({get_env('OPENAI_MODEL', 'gpt-4o-mini')})"
                if has_live_ai()
                else "Deterministic rules-based catalog sales fallback active."
            ),
        },
    ]


def validate_env_updates(updates: dict[str, Any]) -> dict[str, str]:
    """Validate and sanitize managed .env updates, blocking injection and bad inputs."""
    if not isinstance(updates, dict):
        raise ValueError("Settings payload must be a JSON object.")

    cleaned: dict[str, str] = {}
    for k, v in updates.items():
        if k not in ALLOWED_ENV_KEYS:
            raise ValueError(f"Unsupported setting key '{k}'.")
        if not isinstance(v, str):
            raise ValueError(f"Setting '{k}' must be a string.")
        if _CONTROL_CHARS_RE.search(v):
            raise ValueError(f"Setting '{k}' contains forbidden newline or control characters.")

        val = v.strip()
        if "••••••" in val:
            continue

        if any(tok in val for tok in ("$(", "`", "\n", "\r")):
            raise ValueError(f"Setting '{k}' contains forbidden shell or .env injection characters.")

        if len(val) > 512:
            raise ValueError(f"Setting '{k}' exceeds maximum length (512 characters).")

        if k == "BRAND_NAME" and len(val) > 100:
            raise ValueError("BRAND_NAME must be 100 characters or fewer.")

        if k in ("BRAND_STORE_URL", "WHATSAPP_API_BASE", "SMS_GATEWAY_URL", "OPENAI_API_BASE") and val:
            parsed = urlparse(val)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError(f"{k} must be a valid http:// or https:// URL.")

        if k in ("DEFAULT_QUIET_START", "DEFAULT_QUIET_END") and val:
            if not _HHMM_RE.match(val):
                raise ValueError(f"{k} must match 24-hour HH:MM format (e.g. 21:00).")

        if k == "DEFAULT_TIMEZONE" and val:
            try:
                ZoneInfo(val)
            except ZoneInfoNotFoundError as exc:
                raise ValueError(f"Invalid IANA timezone '{val}'.") from exc

        if k == "ABANDONED_CART_DELAY_MINUTES" and val:
            try:
                num = int(val)
            except ValueError as exc:
                raise ValueError("ABANDONED_CART_DELAY_MINUTES must be an integer.") from exc
            if not (1 <= num <= 1440):
                raise ValueError("ABANDONED_CART_DELAY_MINUTES must be between 1 and 1440.")

        if k == "RATE_LIMIT_PER_NUMBER_PER_HOUR" and val:
            try:
                num = int(val)
            except ValueError as exc:
                raise ValueError("RATE_LIMIT_PER_NUMBER_PER_HOUR must be an integer.") from exc
            if not (1 <= num <= 100):
                raise ValueError("RATE_LIMIT_PER_NUMBER_PER_HOUR must be between 1 and 100.")

        if k == "RATE_LIMIT_GLOBAL_PER_MINUTE" and val:
            try:
                num = int(val)
            except ValueError as exc:
                raise ValueError("RATE_LIMIT_GLOBAL_PER_MINUTE must be an integer.") from exc
            if not (1 <= num <= 10000):
                raise ValueError("RATE_LIMIT_GLOBAL_PER_MINUTE must be between 1 and 10000.")

        if k == "TWILIO_FROM_NUMBER" and val:
            if not _E164_RE.match(val):
                raise ValueError("TWILIO_FROM_NUMBER must be a valid E.164 phone number (e.g. +15551234567).")

        if k == "SHOPIFY_SHOP_DOMAIN" and val:
            if not _SHOP_DOMAIN_RE.match(val):
                raise ValueError("SHOPIFY_SHOP_DOMAIN must look like 'your-store.myshopify.com'.")

        if k == "SHOPIFY_API_VERSION" and val:
            if not _API_VERSION_RE.match(val):
                raise ValueError("SHOPIFY_API_VERSION must match YYYY-MM (e.g. 2025-01).")

        cleaned[k] = val

    return cleaned


def save_env_settings(updates: dict[str, Any]) -> dict[str, Any]:
    """Persist validated settings to local .env and refresh os.environ."""
    cleaned = validate_env_updates(updates)
    env_file = get_env_path()

    if not env_file.exists() and ENV_EXAMPLE_PATH.exists():
        env_file.parent.mkdir(parents=True, exist_ok=True)
        env_file.write_text(ENV_EXAMPLE_PATH.read_text(encoding="utf-8"), encoding="utf-8")

    existing_lines: list[str] = []
    if env_file.exists():
        existing_lines = env_file.read_text(encoding="utf-8").splitlines()

    seen: set[str] = set()
    new_lines: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in cleaned:
                new_lines.append(f"{key}={cleaned[key]}")
                seen.add(key)
                continue
        new_lines.append(line)

    for key, val in cleaned.items():
        if key not in seen:
            new_lines.append(f"{key}={val}")

    env_file.parent.mkdir(parents=True, exist_ok=True)
    env_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

    for key, val in cleaned.items():
        if val:
            os.environ[key] = val
        else:
            os.environ.pop(key, None)

    return {"updated_keys": sorted(cleaned.keys()), "count": len(cleaned)}
