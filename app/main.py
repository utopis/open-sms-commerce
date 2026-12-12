"""FastAPI backend, SMS/WhatsApp webhooks, compliance engine, and SPA server for Open SMS Commerce."""

from __future__ import annotations

import base64
import csv
import hashlib
import hmac
import io
import json
import logging
import re
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app.ai_sales import generate_sales_reply_draft
from app.channels import dispatch_channel_message, generate_text_to_buy_checkout, resolve_adapter
from app.compliance import (
    calculate_sms_segments,
    check_quiet_hours,
    detect_compliance_keyword,
    evaluate_outbound_guardrails,
    normalize_phone,
)
from app.config import (
    PROJECT_ROOT,
    get_abandoned_cart_delay_minutes,
    get_brand_name,
    get_default_timezone,
    get_env,
    get_integrations_status,
    get_masked_settings,
    get_port,
    get_quiet_hours,
    get_rate_limit_global_per_minute,
    get_rate_limit_per_number_per_hour,
    has_any_live_keys,
    save_env_settings,
)
from app.db import (
    VALID_CHANNELS,
    VALID_CHECKLIST_STATUSES,
    VALID_CONV_STATUSES,
    VALID_FLOW_CHANNELS,
    VALID_FLOW_STATUSES,
    VALID_FLOW_TRIGGERS,
    VALID_SEGMENTS,
    VALID_STEP_TYPES,
    VALID_SUBSCRIBER_STATUSES,
    SMSCommerceDB,
    close_all_connections,
    utc_now_iso,
)
from app.seed import seed_demo_database

logger = logging.getLogger(__name__)
WEB_DIST = PROJECT_ROOT / "web" / "dist"
_YES_REPLY_RE = re.compile(r"^(yes|y|yep|yeah|buy|order|confirm)(\b|!|\.)", re.IGNORECASE)


def get_db() -> SMSCommerceDB:
    return SMSCommerceDB()


def _ensure_bootstrapped(db: SMSCommerceDB) -> None:
    if db.count_subscribers() == 0 and db.count_flows() == 0:
        seed_demo_database(db, reset=False)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db = get_db()
    _ensure_bootstrapped(db)
    yield
    close_all_connections()


app = FastAPI(
    title="Open SMS Commerce",
    description="Free self-hosted SMS & WhatsApp commerce engine: text-to-buy, abandoned-cart recovery, visual flows, 2-way AI inbox, and compliance guardrails.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    cleaned_errors = []
    for err in exc.errors():
        item = dict(err)
        if isinstance(item.get("ctx"), dict):
            item["ctx"] = {k: str(v) for k, v in item["ctx"].items()}
        cleaned_errors.append(item)
    return JSONResponse(status_code=422, content={"detail": jsonable_encoder(cleaned_errors)})


@app.exception_handler(ValueError)
async def value_error_handler(_request: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


# ── Helpers ─────────────────────────────────────────────────────────────


def _rows_to_csv_response(
    rows: list[dict[str, Any]],
    filename: str,
    default_fieldnames: list[str],
) -> StreamingResponse:
    buf = io.StringIO()
    fieldnames = list(rows[0].keys()) if rows else default_fieldnames
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for r in rows:
        flat: dict[str, Any] = {}
        for k in fieldnames:
            val = r.get(k, "")
            if isinstance(val, (dict, list)):
                flat[k] = json.dumps(val)
            else:
                flat[k] = val
        writer.writerow(flat)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _verify_webhook_secret(header_secret: str | None) -> None:
    expected = get_env("WEBHOOK_SHARED_SECRET", "").strip()
    if not expected:
        return
    if not header_secret or not hmac.compare_digest(header_secret.strip(), expected):
        raise HTTPException(status_code=401, detail="Invalid or missing X-Webhook-Secret header.")


def _verify_shopify_hmac(raw_body: bytes, hmac_header: str | None) -> None:
    secret = get_env("SHOPIFY_WEBHOOK_SECRET", "").strip()
    if not secret:
        return
    if not hmac_header:
        raise HTTPException(status_code=401, detail="Missing X-Shopify-Hmac-Sha256 header.")
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
    computed = base64.b64encode(digest).decode("utf-8")
    if not hmac.compare_digest(computed, hmac_header.strip()):
        raise HTTPException(status_code=401, detail="Invalid Shopify HMAC signature.")


def _send_outbound_guarded(
    db: SMSCommerceDB,
    *,
    phone: str,
    channel: str,
    body: str,
    sender_type: str,
    conversation_id: str | None = None,
    flow_id: str | None = None,
    campaign_id: str | None = None,
    checkout_url: str | None = None,
    discount_code: str | None = None,
    preferred_adapter: str | None = None,
    is_compliance_reply: bool = False,
    ignore_quiet_hours: bool = False,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Single mandatory choke-point for all outbound SMS/WhatsApp sends."""
    norm_phone = normalize_phone(phone)
    guard = evaluate_outbound_guardrails(
        db,
        phone=norm_phone,
        is_compliance_reply=is_compliance_reply,
        ignore_quiet_hours=ignore_quiet_hours,
    )
    sub = guard["subscriber"]
    adapter = resolve_adapter(channel, preferred_adapter)
    is_demo = not has_any_live_keys()

    if not guard["allowed"]:
        msg = db.add_message(
            conversation_id=conversation_id,
            subscriber_id=sub["id"] if sub else None,
            phone=norm_phone,
            channel=channel,
            adapter=adapter,
            direction="outbound",
            sender_type=sender_type,
            body=body,
            status=guard["status"],
            compliance_note=guard["reason"],
            flow_id=flow_id,
            campaign_id=campaign_id,
            checkout_url=checkout_url,
            discount_code=discount_code,
            payload={"guardrail_blocked": True, "status": guard["status"], "reason": guard["reason"], "quiet_check": guard["quiet_check"]},
            is_demo=is_demo,
        )
        return {"sent": False, "guardrail": guard, "message": msg, "dispatch": None}

    dispatch = dispatch_channel_message(
        channel=channel,
        to_phone=norm_phone,
        body=body,
        preferred_adapter=adapter,
        metadata=metadata,
    )
    msg = db.add_message(
        conversation_id=conversation_id,
        subscriber_id=sub["id"] if sub else None,
        phone=norm_phone,
        channel=channel,
        adapter=dispatch["adapter"],
        direction="outbound",
        sender_type=sender_type,
        body=body,
        status=dispatch["status"],
        compliance_note=guard["reason"],
        flow_id=flow_id,
        campaign_id=campaign_id,
        checkout_url=checkout_url,
        discount_code=discount_code,
        payload=dispatch["payload"],
        external_id=dispatch["external_id"],
        is_demo=dispatch["mode"] != "live",
    )
    return {"sent": dispatch["status"] in ("sent", "dry_run"), "guardrail": guard, "message": msg, "dispatch": dispatch}


def _handle_inbound_message(
    db: SMSCommerceDB,
    *,
    phone: str,
    body: str,
    channel: str,
    adapter: str,
    customer_name: str | None = None,
    external_id: str | None = None,
    raw_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Process inbound SMS/WhatsApp: compliance keywords -> text-to-buy YES -> conversation routing & AI draft."""
    norm_phone = normalize_phone(phone)
    if not norm_phone:
        raise ValueError("Valid sender phone number is required.")
    clean_body = (body or "").strip()
    if not clean_body:
        raise ValueError("Message body cannot be blank.")

    is_demo = not has_any_live_keys()
    sub = db.ensure_subscriber(
        phone=norm_phone,
        name=customer_name or f"Shopper {norm_phone[-4:]}",
        channel_pref=channel,
        opt_in_source=f"Inbound {adapter}",
        is_demo=is_demo,
    )
    conv = db.get_or_create_conversation(
        phone=norm_phone,
        customer_name=customer_name or sub["name"],
        channel=channel,
        is_demo=is_demo,
    )

    inbound_msg = db.add_message(
        conversation_id=conv["id"],
        subscriber_id=sub["id"],
        phone=norm_phone,
        channel=channel,
        adapter=adapter,
        direction="inbound",
        sender_type="shopper",
        body=clean_body,
        status="received",
        payload=raw_payload,
        external_id=external_id,
        is_demo=is_demo,
    )

    # 1. Server-side STOP / HELP / START interception
    kw = detect_compliance_keyword(clean_body)
    if kw:
        rec = db.record_compliance_action(
            phone=norm_phone,
            action=kw["action"],
            keyword=kw["keyword"],
            channel=channel,
            source=f"Inbound {adapter} webhook",
        )
        auto_reply = _send_outbound_guarded(
            db,
            phone=norm_phone,
            channel=channel,
            body=kw["reply"],
            sender_type="compliance",
            conversation_id=conv["id"],
            preferred_adapter=adapter,
            is_compliance_reply=True,
            metadata={"compliance_keyword": kw["keyword"]},
        )
        if kw["action"] == "opt_out":
            db.update_conversation(conv["id"], {"status": "closed", "unread_count": 0})
        return {
            "event": f"compliance_{kw['action']}",
            "keyword": kw["keyword"],
            "inbound_message": inbound_msg,
            "auto_reply": auto_reply["message"],
            "subscriber": rec["subscriber"],
            "conversation": db.get_conversation(conv["id"]),
        }

    # 2. Check 1-reply Text-to-Buy ("YES") if an open checkout exists and human takeover is off
    open_checkout = (
        db.get_checkout(conv["pending_checkout_id"])
        if conv.get("pending_checkout_id")
        else db.get_latest_open_checkout_for_phone(norm_phone)
    )
    if _YES_REPLY_RE.match(clean_body) and open_checkout and open_checkout["status"] != "recovered":
        disc_code = open_checkout.get("discount_code") or conv.get("active_discount_code")
        disc_pct = 10.0 if disc_code else 0.0
        chk_res = generate_text_to_buy_checkout(
            customer_name=conv["customer_name"],
            phone=norm_phone,
            items=open_checkout.get("cart_items") or [],
            subtotal_usd=float(open_checkout.get("subtotal_usd", 44.0)),
            discount_code=disc_code,
            discount_pct=disc_pct,
        )
        db.update_checkout(
            open_checkout["id"],
            {
                "checkout_url": chk_res["checkout_url"],
                "status": "awaiting_yes",
            },
        )
        mode_tag = " [DEMO TEST LINK]" if chk_res["is_demo"] else ""
        reply_body = (
            f"Awesome {conv['customer_name'].split()[0]}! Here is your 1-tap checkout link"
            f"{mode_tag} (${chk_res['total_usd']:.2f}"
            + (f", code {disc_code} applied" if disc_code else "")
            + f"): {chk_res['checkout_url']}"
        )
        out = _send_outbound_guarded(
            db,
            phone=norm_phone,
            channel=channel,
            body=reply_body,
            sender_type="ai",
            conversation_id=conv["id"],
            checkout_url=chk_res["checkout_url"],
            discount_code=disc_code,
            preferred_adapter=adapter,
            ignore_quiet_hours=True,  # Immediate reply to shopper-initiated YES
            metadata={"text_to_buy": True, "checkout": chk_res["payload"]},
        )
        db.update_conversation(conv["id"], {"status": "awaiting_yes", "pending_checkout_id": open_checkout["id"]})
        return {
            "event": "text_to_buy_checkout_sent",
            "inbound_message": inbound_msg,
            "auto_reply": out["message"],
            "checkout": chk_res,
            "conversation": db.get_conversation(conv["id"]),
        }

    # 3. Refresh AI sales-reply draft for the inbox
    full_conv = db.get_conversation(conv["id"])
    assert full_conv is not None
    draft_res = generate_sales_reply_draft(
        customer_name=full_conv["customer_name"],
        channel=channel,
        messages=full_conv.get("messages", []),
        products=db.list_products(),
        active_discount_code=full_conv.get("active_discount_code"),
        pending_checkout=open_checkout,
    )
    updated_conv = db.update_conversation(
        conv["id"],
        {
            "ai_draft": draft_res["draft"],
            "unread_count": int(full_conv.get("unread_count", 0)) + 1,
            "status": "open" if full_conv["status"] == "closed" else full_conv["status"],
        },
    )
    return {
        "event": "message_received",
        "inbound_message": inbound_msg,
        "ai_draft": draft_res,
        "conversation": updated_conv,
    }


# ── Pydantic Models ─────────────────────────────────────────────────────


class SubscriberCreateRequest(BaseModel):
    phone: str = Field(..., min_length=7, max_length=32)
    name: str = Field(..., min_length=1, max_length=120)
    email: str | None = Field(default=None, max_length=200)
    timezone: str = Field(default="America/New_York", max_length=64)
    channel_pref: Literal["sms", "whatsapp"] = "sms"
    status: Literal["opted_in", "opted_out"] = "opted_in"
    opt_in_source: str = Field(default="Manual Console Import", min_length=1, max_length=140)
    opt_in_wording: str | None = Field(default=None, max_length=500)
    tags: list[str] = Field(default_factory=list)

    @field_validator("phone", "name", "opt_in_source")
    @classmethod
    def _non_blank(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank.")
        return s

    @field_validator("phone")
    @classmethod
    def _valid_phone(cls, v: str) -> str:
        norm = normalize_phone(v)
        if len(norm) < 8 or len(norm) > 16:
            raise ValueError("Phone number must contain 7 to 15 digits in E.164 format.")
        return norm


class SubscriberUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = Field(default=None, max_length=200)
    timezone: str | None = Field(default=None, max_length=64)
    channel_pref: Literal["sms", "whatsapp"] | None = None
    status: Literal["opted_in", "opted_out"] | None = None
    tags: list[str] | None = None


class FlowStepModel(BaseModel):
    id: str = Field(..., min_length=1, max_length=60)
    type: Literal["trigger", "wait", "condition", "send_sms", "send_whatsapp", "offer_discount", "text_to_buy"]
    label: str = Field(..., min_length=1, max_length=160)
    delay_minutes: int = Field(default=0, ge=0, le=43200)
    condition: str = Field(default="", max_length=240)
    channel: Literal["sms", "whatsapp"] = "sms"
    body: str = Field(default="", max_length=1600)
    discount_code: str | None = Field(default=None, max_length=40)
    discount_pct: float = Field(default=0.0, ge=0.0, le=80.0)
    product_sku: str | None = Field(default=None, max_length=60)


class FlowCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str = Field(default="", max_length=600)
    trigger_type: Literal["abandoned_checkout", "post_purchase", "vip_drop", "winback", "keyword"] = "abandoned_checkout"
    channel: Literal["sms", "whatsapp", "omnichannel"] = "sms"
    status: Literal["active", "paused", "draft"] = "draft"
    steps: list[FlowStepModel] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Flow name cannot be blank.")
        return s


class FlowUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=600)
    trigger_type: Literal["abandoned_checkout", "post_purchase", "vip_drop", "winback", "keyword"] | None = None
    channel: Literal["sms", "whatsapp", "omnichannel"] | None = None
    status: Literal["active", "paused", "draft"] | None = None
    steps: list[FlowStepModel] | None = None


class FlowSimulateRequest(BaseModel):
    shopper_name: str = Field(default="Alex Mercer", min_length=1, max_length=120)
    phone: str = Field(default="+14155550199", min_length=7, max_length=32)
    timezone: str = Field(default="America/New_York", max_length=64)
    cart_total_usd: float = Field(default=88.0, ge=1.0, le=50000.0)
    simulate_yes_reply: bool = True
    check_quiet_hours_now: bool = False


class CampaignCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    channel: Literal["sms", "whatsapp"] = "sms"
    segment: Literal["all_opted_in", "vip", "repeat_buyers", "abandoned_cart", "whatsapp_only"] = "all_opted_in"
    body: str = Field(..., min_length=1, max_length=1600)
    discount_code: str | None = Field(default=None, max_length=40)

    @field_validator("name", "body")
    @classmethod
    def _clean_fields(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Field cannot be blank.")
        return s


class CampaignUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    channel: Literal["sms", "whatsapp"] | None = None
    segment: Literal["all_opted_in", "vip", "repeat_buyers", "abandoned_cart", "whatsapp_only"] | None = None
    body: str | None = Field(default=None, min_length=1, max_length=1600)
    discount_code: str | None = Field(default=None, max_length=40)


class CampaignPreviewRequest(BaseModel):
    body: str = Field(default="", max_length=1600)
    channel: Literal["sms", "whatsapp"] = "sms"
    segment: Literal["all_opted_in", "vip", "repeat_buyers", "abandoned_cart", "whatsapp_only"] = "all_opted_in"


class CampaignSendRequest(BaseModel):
    ignore_quiet_hours: bool = False
    preferred_adapter: Literal["twilio", "whatsapp_cloud", "generic_webhook"] | None = None


class ConversationCreateRequest(BaseModel):
    phone: str = Field(..., min_length=7, max_length=32)
    customer_name: str = Field(..., min_length=1, max_length=120)
    channel: Literal["sms", "whatsapp"] = "sms"
    initial_message: str | None = Field(default=None, max_length=1600)


class ConversationUpdateRequest(BaseModel):
    status: Literal["open", "awaiting_yes", "converted", "closed"] | None = None
    human_takeover: bool | None = None
    active_discount_code: str | None = Field(default=None, max_length=40)
    unread_count: int | None = Field(default=None, ge=0)


class ConversationMessageRequest(BaseModel):
    direction: Literal["outbound", "inbound"] = "outbound"
    body: str = Field(..., min_length=1, max_length=1600)
    sender_type: Literal["agent", "ai", "shopper"] = "agent"
    ignore_quiet_hours: bool = False
    preferred_adapter: Literal["twilio", "whatsapp_cloud", "generic_webhook"] | None = None

    @field_validator("body")
    @classmethod
    def _clean_body(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Message body cannot be blank.")
        return s


class SendCheckoutLinkRequest(BaseModel):
    product_sku: str | None = Field(default=None, max_length=60)
    custom_subtotal_usd: float | None = Field(default=None, gt=0, le=50000)
    discount_code: str | None = Field(default=None, max_length=40)
    discount_pct: float = Field(default=0.0, ge=0.0, le=80.0)
    provider: Literal["auto", "stripe", "shopify"] = "auto"
    ignore_quiet_hours: bool = True


class ApplyDiscountRequest(BaseModel):
    discount_code: str = Field(..., min_length=2, max_length=40)
    discount_pct: float = Field(default=10.0, ge=1.0, le=80.0)
    send_message: bool = True
    ignore_quiet_hours: bool = True


class ShopifyCheckoutLineItem(BaseModel):
    sku: str | None = Field(default="HYD-CIT-30", max_length=60)
    title: str = Field(..., min_length=1, max_length=200)
    quantity: int = Field(default=1, ge=1, le=99)
    price: float = Field(..., ge=0.0, le=50000.0)


class ShopifyCheckoutWebhookPayload(BaseModel):
    id: str | int | None = None
    token: str | None = None
    phone: str | None = Field(default=None, max_length=32)
    email: str | None = Field(default=None, max_length=200)
    customer_name: str | None = Field(default=None, max_length=120)
    customer: dict[str, Any] | None = None
    shipping_address: dict[str, Any] | None = None
    line_items: list[ShopifyCheckoutLineItem] = Field(default_factory=list)
    subtotal_price: float | str | None = None
    total_price: float | str | None = None
    currency: str = Field(default="USD", max_length=10)
    abandoned_checkout_url: str | None = Field(default=None, max_length=500)
    channel: Literal["sms", "whatsapp"] = "sms"
    delay_minutes: int | None = Field(default=None, ge=1, le=1440)
    discount_code: str | None = Field(default="SAVE10", max_length=40)


class TriggerRecoveryRequest(BaseModel):
    discount_code: str | None = Field(default=None, max_length=40)
    ignore_quiet_hours: bool = False


class ReplyYesRequest(BaseModel):
    provider: Literal["auto", "stripe", "shopify"] = "auto"
    discount_pct: float = Field(default=10.0, ge=0.0, le=80.0)


class MarkRecoveredRequest(BaseModel):
    order_id: str = Field(default="SH-DEMO-9001", min_length=1, max_length=80)
    revenue_usd: float | None = Field(default=None, gt=0)


class ComplianceKeywordTestRequest(BaseModel):
    phone: str = Field(..., min_length=7, max_length=32)
    body: str = Field(..., min_length=1, max_length=300)
    channel: Literal["sms", "whatsapp"] = "sms"


class ChecklistUpdateRequest(BaseModel):
    status: Literal["done", "in_progress", "pending"]


class GenericGatewayWebhookPayload(BaseModel):
    from_phone: str = Field(..., min_length=7, max_length=32)
    body: str = Field(..., min_length=1, max_length=1600)
    sender_name: str | None = Field(default=None, max_length=120)
    channel: Literal["sms", "whatsapp"] = "sms"
    message_id: str | None = Field(default=None, max_length=120)


class SettingsUpdateRequest(BaseModel):
    values: dict[str, Any]


# ── Health & Overview ───────────────────────────────────────────────────


@app.get("/api/health")
def health() -> dict[str, Any]:
    db = get_db()
    live = has_any_live_keys()
    q_start, q_end = get_quiet_hours()
    return {
        "status": "ok",
        "app": "Open SMS Commerce",
        "version": "0.1.0",
        "port": get_port(),
        "brand_name": get_brand_name(),
        "is_demo_data": not live,
        "has_live_keys": live,
        "subscribers_count": db.count_subscribers(),
        "flows_count": db.count_flows(),
        "conversations_count": db.count_conversations(),
        "quiet_hours": {"start": q_start, "end": q_end, "default_timezone": get_default_timezone()},
        "rate_limits": {
            "per_number_per_hour": get_rate_limit_per_number_per_hour(),
            "global_per_minute": get_rate_limit_global_per_minute(),
        },
        "integrations": get_integrations_status(),
    }


@app.get("/api/analytics")
def analytics() -> dict[str, Any]:
    db = get_db()
    return db.get_analytics(is_demo=not has_any_live_keys())


@app.get("/api/products")
def list_products() -> dict[str, Any]:
    db = get_db()
    return {"products": db.list_products()}


@app.post("/api/demo/reset")
def reset_demo_data() -> dict[str, Any]:
    db = get_db()
    summary = seed_demo_database(db, reset=True)
    return {"status": "reset", "summary": summary}


# ── 2-Way SMS & WhatsApp Inbox ──────────────────────────────────────────


@app.get("/api/conversations")
def list_conversations(
    channel: str | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    if channel and channel not in VALID_CHANNELS:
        raise HTTPException(status_code=400, detail=f"Invalid channel '{channel}'.")
    if status and status not in VALID_CONV_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status '{status}'.")
    db = get_db()
    rows = db.list_conversations(channel=channel, status=status, q=q, limit=limit)
    return {"conversations": rows, "total": len(rows)}


@app.post("/api/conversations", status_code=201)
def create_conversation(req: ConversationCreateRequest) -> dict[str, Any]:
    norm = normalize_phone(req.phone)
    if len(norm) < 8:
        raise HTTPException(status_code=400, detail="Valid phone number is required.")
    db = get_db()
    conv = db.get_or_create_conversation(
        phone=norm,
        customer_name=req.customer_name,
        channel=req.channel,
        is_demo=not has_any_live_keys(),
    )
    if req.initial_message and req.initial_message.strip():
        _send_outbound_guarded(
            db,
            phone=norm,
            channel=req.channel,
            body=req.initial_message.strip(),
            sender_type="agent",
            conversation_id=conv["id"],
            ignore_quiet_hours=False,
        )
        conv = db.get_conversation(conv["id"])  # type: ignore[assignment]
    return {"conversation": conv}


@app.get("/api/conversations/{conv_id}")
def get_conversation(conv_id: str) -> dict[str, Any]:
    db = get_db()
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"conversation": conv}


@app.patch("/api/conversations/{conv_id}")
def update_conversation(conv_id: str, req: ConversationUpdateRequest) -> dict[str, Any]:
    db = get_db()
    updated = db.update_conversation(conv_id, req.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"conversation": updated}


@app.delete("/api/conversations/{conv_id}")
def delete_conversation(conv_id: str) -> dict[str, Any]:
    db = get_db()
    if not db.delete_conversation(conv_id):
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"status": "deleted", "conversation_id": conv_id}


@app.post("/api/conversations/{conv_id}/messages", status_code=201)
def post_conversation_message(conv_id: str, req: ConversationMessageRequest) -> dict[str, Any]:
    db = get_db()
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    if req.direction == "inbound":
        result = _handle_inbound_message(
            db,
            phone=conv["phone"],
            body=req.body,
            channel=conv["channel"],
            adapter=resolve_adapter(conv["channel"], req.preferred_adapter),
            customer_name=conv["customer_name"],
            raw_payload={"simulated_inbound": True, "conversation_id": conv_id},
        )
        return result

    out = _send_outbound_guarded(
        db,
        phone=conv["phone"],
        channel=conv["channel"],
        body=req.body,
        sender_type=req.sender_type,
        conversation_id=conv_id,
        preferred_adapter=req.preferred_adapter,
        ignore_quiet_hours=req.ignore_quiet_hours,
    )
    if out["sent"]:
        db.update_conversation(conv_id, {"unread_count": 0})
    return {
        "sent": out["sent"],
        "guardrail": out["guardrail"],
        "message": out["message"],
        "conversation": db.get_conversation(conv_id),
    }


@app.post("/api/conversations/{conv_id}/ai-draft")
def generate_conversation_ai_draft(conv_id: str) -> dict[str, Any]:
    db = get_db()
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    draft_res = generate_sales_reply_draft(
        customer_name=conv["customer_name"],
        channel=conv["channel"],
        messages=conv.get("messages", []),
        products=db.list_products(),
        active_discount_code=conv.get("active_discount_code"),
        pending_checkout=conv.get("pending_checkout"),
    )
    updated = db.update_conversation(conv_id, {"ai_draft": draft_res["draft"]})
    return {"ai_draft": draft_res, "conversation": updated}


@app.post("/api/conversations/{conv_id}/checkout-link")
def send_conversation_checkout_link(conv_id: str, req: SendCheckoutLinkRequest) -> dict[str, Any]:
    db = get_db()
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    items: list[dict[str, Any]] = []
    subtotal = req.custom_subtotal_usd or 0.0
    if req.product_sku:
        prod = db.get_product_by_sku(req.product_sku)
        if not prod:
            raise HTTPException(status_code=404, detail=f"Product SKU '{req.product_sku}' not found.")
        items = [{"sku": prod["sku"], "title": f"{prod['title']} ({prod['variant']})", "quantity": 1, "price": prod["price_usd"]}]
        subtotal = float(prod["price_usd"])
    elif conv.get("pending_checkout"):
        pchk = conv["pending_checkout"]
        items = pchk.get("cart_items") or []
        subtotal = float(req.custom_subtotal_usd or pchk.get("subtotal_usd", 44.0))
    else:
        products = db.list_products()
        first = products[0] if products else {"sku": "HYD-CIT-30", "title": "Daily Electrolyte Mix", "price_usd": 44.0}
        items = [{"sku": first["sku"], "title": first["title"], "quantity": 1, "price": first["price_usd"]}]
        subtotal = float(req.custom_subtotal_usd or first["price_usd"])

    disc_code = req.discount_code or conv.get("active_discount_code")
    disc_pct = req.discount_pct or (10.0 if disc_code else 0.0)
    chk = generate_text_to_buy_checkout(
        customer_name=conv["customer_name"],
        phone=conv["phone"],
        items=items,
        subtotal_usd=subtotal,
        discount_code=disc_code,
        discount_pct=disc_pct,
        provider_preference=req.provider,
    )
    tag = " [DEMO TEST LINK]" if chk["is_demo"] else ""
    body = (
        f"Here is your 1-tap checkout link{tag} (${chk['total_usd']:.2f}"
        + (f", code {disc_code} applied" if disc_code else "")
        + f"): {chk['checkout_url']}"
    )
    out = _send_outbound_guarded(
        db,
        phone=conv["phone"],
        channel=conv["channel"],
        body=body,
        sender_type="agent",
        conversation_id=conv_id,
        checkout_url=chk["checkout_url"],
        discount_code=disc_code,
        ignore_quiet_hours=req.ignore_quiet_hours,
        metadata={"checkout": chk["payload"]},
    )
    db.update_conversation(conv_id, {"status": "awaiting_yes", "active_discount_code": disc_code})
    return {
        "checkout": chk,
        "sent": out["sent"],
        "guardrail": out["guardrail"],
        "message": out["message"],
        "conversation": db.get_conversation(conv_id),
    }


@app.post("/api/conversations/{conv_id}/apply-discount")
def apply_conversation_discount(conv_id: str, req: ApplyDiscountRequest) -> dict[str, Any]:
    db = get_db()
    conv = db.get_conversation(conv_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    code = req.discount_code.strip().upper()
    db.update_conversation(conv_id, {"active_discount_code": code})
    if conv.get("pending_checkout_id"):
        db.update_checkout(conv["pending_checkout_id"], {"discount_code": code})

    sent_result = None
    if req.send_message:
        body = (
            f"Good news {conv['customer_name'].split()[0]} — I applied {code} for {int(req.discount_pct)}% off your "
            f"{get_brand_name()} order! Reply YES whenever you're ready for your 1-tap checkout link."
        )
        sent_result = _send_outbound_guarded(
            db,
            phone=conv["phone"],
            channel=conv["channel"],
            body=body,
            sender_type="agent",
            conversation_id=conv_id,
            discount_code=code,
            ignore_quiet_hours=req.ignore_quiet_hours,
        )
    return {
        "discount_code": code,
        "discount_pct": req.discount_pct,
        "dispatch": sent_result,
        "conversation": db.get_conversation(conv_id),
    }


# ── Abandoned Checkouts & Text-to-Buy Engine ────────────────────────────


@app.get("/api/checkouts")
def list_checkouts(status: str | None = Query(default=None)) -> dict[str, Any]:
    db = get_db()
    rows = db.list_checkouts(status=status)
    return {"checkouts": rows, "total": len(rows)}


@app.post("/api/webhooks/shopify/checkout", status_code=201)
async def shopify_abandoned_checkout_webhook(
    request: Request,
    x_shopify_hmac_sha256: str | None = Header(default=None),
) -> dict[str, Any]:
    raw_body = await request.body()
    _verify_shopify_hmac(raw_body, x_shopify_hmac_sha256)

    try:
        raw_json = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON payload.") from exc

    payload = ShopifyCheckoutWebhookPayload.model_validate(raw_json)

    # Extract phone and name from top-level or nested Shopify customer/shipping_address
    cust = payload.customer or {}
    ship = payload.shipping_address or {}
    raw_phone = payload.phone or cust.get("phone") or ship.get("phone")
    if not raw_phone:
        raise HTTPException(status_code=400, detail="Shopify checkout payload must include a customer phone number.")
    norm_phone = normalize_phone(str(raw_phone))
    if len(norm_phone) < 8:
        raise HTTPException(status_code=400, detail="Invalid phone number in Shopify checkout payload.")

    name = (
        payload.customer_name
        or f"{cust.get('first_name', '')} {cust.get('last_name', '')}".strip()
        or ship.get("name")
        or "Shopify Shopper"
    )
    items = [it.model_dump() for it in payload.line_items]
    subtotal_val = payload.subtotal_price if payload.subtotal_price is not None else payload.total_price
    if subtotal_val is None:
        subtotal = sum(float(it["price"]) * int(it["quantity"]) for it in items)
    else:
        try:
            subtotal = float(subtotal_val)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="subtotal_price must be numeric.") from exc

    delay = payload.delay_minutes or get_abandoned_cart_delay_minutes()
    db = get_db()
    is_demo = not has_any_live_keys()
    sub = db.ensure_subscriber(
        phone=norm_phone,
        name=name,
        email=payload.email or cust.get("email"),
        channel_pref=payload.channel,
        opt_in_source="Shopify Checkout Webhook",
        is_demo=is_demo,
    )
    checkout = db.create_checkout(
        {
            "external_checkout_id": str(payload.id or payload.token or f"sh_chk_{norm_phone[-4:]}"),
            "subscriber_id": sub["id"],
            "phone": norm_phone,
            "customer_name": name,
            "customer_email": payload.email or cust.get("email"),
            "channel": payload.channel,
            "cart_items": items,
            "subtotal_usd": round(subtotal, 2),
            "currency": payload.currency,
            "discount_code": payload.discount_code,
            "checkout_url": payload.abandoned_checkout_url,
            "delay_minutes": delay,
            "status": "scheduled",
            "is_demo": is_demo,
        }
    )
    conv = db.get_or_create_conversation(
        phone=norm_phone,
        customer_name=name,
        channel=payload.channel,
        pending_checkout_id=checkout["id"],
        is_demo=is_demo,
    )
    return {
        "status": "scheduled",
        "hmac_verified": bool(get_env("SHOPIFY_WEBHOOK_SECRET", "").strip()),
        "checkout": checkout,
        "conversation_id": conv["id"],
    }


@app.post("/api/checkouts/{checkout_id}/trigger-recovery")
def trigger_checkout_recovery(checkout_id: str, req: TriggerRecoveryRequest) -> dict[str, Any]:
    db = get_db()
    chk = db.get_checkout(checkout_id)
    if not chk:
        raise HTTPException(status_code=404, detail="Abandoned checkout not found.")

    conv = db.get_or_create_conversation(
        phone=chk["phone"],
        customer_name=chk["customer_name"],
        channel=chk["channel"],
        pending_checkout_id=checkout_id,
        is_demo=not has_any_live_keys(),
    )
    code = req.discount_code or chk.get("discount_code") or "SAVE10"
    first_name = chk["customer_name"].split()[0]
    body = (
        f"Hey {first_name}, you left ${float(chk['subtotal_usd']):.2f} in your {get_brand_name()} cart. "
        f"Reply YES to buy in 1 tap with code {code} (10% off) via your instant checkout link! Reply STOP to opt out."
    )
    out = _send_outbound_guarded(
        db,
        phone=chk["phone"],
        channel=chk["channel"],
        body=body,
        sender_type="flow",
        conversation_id=conv["id"],
        flow_id="flow_abandoned_cart",
        discount_code=code,
        ignore_quiet_hours=req.ignore_quiet_hours,
        metadata={"checkout_id": checkout_id, "step": "abandoned_cart_text_to_buy"},
    )
    if out["sent"]:
        db.update_checkout(checkout_id, {"status": "awaiting_yes", "discount_code": code})
        db.update_conversation(conv["id"], {"status": "awaiting_yes", "active_discount_code": code})
    return {
        "sent": out["sent"],
        "guardrail": out["guardrail"],
        "message": out["message"],
        "checkout": db.get_checkout(checkout_id),
    }


@app.post("/api/checkouts/{checkout_id}/reply-yes")
def checkout_reply_yes(checkout_id: str, req: ReplyYesRequest) -> dict[str, Any]:
    db = get_db()
    chk = db.get_checkout(checkout_id)
    if not chk:
        raise HTTPException(status_code=404, detail="Abandoned checkout not found.")

    conv = db.get_or_create_conversation(
        phone=chk["phone"],
        customer_name=chk["customer_name"],
        channel=chk["channel"],
        pending_checkout_id=checkout_id,
        is_demo=not has_any_live_keys(),
    )
    # Record inbound YES from shopper
    in_msg = db.add_message(
        conversation_id=conv["id"],
        subscriber_id=chk.get("subscriber_id"),
        phone=chk["phone"],
        channel=chk["channel"],
        adapter=resolve_adapter(chk["channel"]),
        direction="inbound",
        sender_type="shopper",
        body="YES",
        status="received",
        is_demo=not has_any_live_keys(),
    )

    code = chk.get("discount_code")
    disc_pct = req.discount_pct if code else 0.0
    link_res = generate_text_to_buy_checkout(
        customer_name=chk["customer_name"],
        phone=chk["phone"],
        items=chk.get("cart_items") or [],
        subtotal_usd=float(chk["subtotal_usd"]),
        discount_code=code,
        discount_pct=disc_pct,
        provider_preference=req.provider,
    )
    mode_tag = " [DEMO TEST LINK]" if link_res["is_demo"] else ""
    reply_body = (
        f"Confirmed {chk['customer_name'].split()[0]}! Tap to complete your order"
        f"{mode_tag} (${link_res['total_usd']:.2f}"
        + (f", code {code} applied" if code else "")
        + f"): {link_res['checkout_url']}"
    )
    out = _send_outbound_guarded(
        db,
        phone=chk["phone"],
        channel=chk["channel"],
        body=reply_body,
        sender_type="ai",
        conversation_id=conv["id"],
        flow_id="flow_abandoned_cart",
        checkout_url=link_res["checkout_url"],
        discount_code=code,
        ignore_quiet_hours=True,
        metadata={"text_to_buy_link": link_res["payload"]},
    )
    db.update_checkout(checkout_id, {"checkout_url": link_res["checkout_url"], "status": "awaiting_yes"})
    return {
        "inbound_message": in_msg,
        "outbound_message": out["message"],
        "checkout_link": link_res,
        "checkout": db.get_checkout(checkout_id),
    }


@app.post("/api/checkouts/{checkout_id}/mark-recovered")
def mark_checkout_recovered(checkout_id: str, req: MarkRecoveredRequest) -> dict[str, Any]:
    db = get_db()
    chk = db.get_checkout(checkout_id)
    if not chk:
        raise HTTPException(status_code=404, detail="Abandoned checkout not found.")
    rev = round(float(req.revenue_usd or chk["subtotal_usd"]), 2)
    updated = db.update_checkout(
        checkout_id,
        {"status": "recovered", "recovered_order_id": req.order_id, "recovered_revenue_usd": rev},
    )
    flow = db.get_flow("flow_abandoned_cart")
    if flow:
        db.update_flow(
            flow["id"],
            {"attributed_revenue_usd": round(float(flow["attributed_revenue_usd"]) + rev, 2)},
        )
    return {"checkout": updated}


@app.delete("/api/checkouts/{checkout_id}")
def delete_checkout(checkout_id: str) -> dict[str, Any]:
    db = get_db()
    if not db.delete_checkout(checkout_id):
        raise HTTPException(status_code=404, detail="Abandoned checkout not found.")
    return {"status": "deleted", "checkout_id": checkout_id}


# ── Visual Flow Builder & Simulator ─────────────────────────────────────


@app.get("/api/flows")
def list_flows(
    status: str | None = Query(default=None),
    trigger_type: str | None = Query(default=None),
) -> dict[str, Any]:
    if status and status not in VALID_FLOW_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid flow status '{status}'.")
    if trigger_type and trigger_type not in VALID_FLOW_TRIGGERS:
        raise HTTPException(status_code=400, detail=f"Invalid trigger_type '{trigger_type}'.")
    db = get_db()
    flows = db.list_flows(status=status, trigger_type=trigger_type)
    return {"flows": flows, "total": len(flows)}


@app.post("/api/flows", status_code=201)
def create_flow(req: FlowCreateRequest) -> dict[str, Any]:
    db = get_db()
    flow = db.create_flow(
        {
            **req.model_dump(),
            "steps": [s.model_dump() for s in req.steps],
            "is_demo": not has_any_live_keys(),
        }
    )
    return {"flow": flow}


@app.get("/api/flows/{flow_id}")
def get_flow(flow_id: str) -> dict[str, Any]:
    db = get_db()
    flow = db.get_flow(flow_id)
    if not flow:
        raise HTTPException(status_code=404, detail="Flow not found.")
    return {"flow": flow}


@app.patch("/api/flows/{flow_id}")
def update_flow(flow_id: str, req: FlowUpdateRequest) -> dict[str, Any]:
    db = get_db()
    updates = req.model_dump(exclude_unset=True)
    if "steps" in updates and req.steps is not None:
        updates["steps"] = [s.model_dump() for s in req.steps]
    updated = db.update_flow(flow_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Flow not found.")
    return {"flow": updated}


@app.delete("/api/flows/{flow_id}")
def delete_flow(flow_id: str) -> dict[str, Any]:
    db = get_db()
    if not db.delete_flow(flow_id):
        raise HTTPException(status_code=404, detail="Flow not found.")
    return {"status": "deleted", "flow_id": flow_id}


@app.post("/api/flows/{flow_id}/duplicate", status_code=201)
def duplicate_flow(flow_id: str) -> dict[str, Any]:
    db = get_db()
    orig = db.get_flow(flow_id)
    if not orig:
        raise HTTPException(status_code=404, detail="Flow not found.")
    copy = db.create_flow(
        {
            "name": f"{orig['name']} (Copy)",
            "description": orig.get("description", ""),
            "trigger_type": orig["trigger_type"],
            "channel": orig["channel"],
            "status": "draft",
            "is_template": False,
            "steps": orig.get("steps", []),
            "is_demo": not has_any_live_keys(),
        }
    )
    return {"flow": copy}


@app.post("/api/flows/{flow_id}/simulate")
def simulate_flow(flow_id: str, req: FlowSimulateRequest) -> dict[str, Any]:
    """Walk a test shopper through every step of a flow and return rendered messages + exact adapter payloads."""
    db = get_db()
    flow = db.get_flow(flow_id)
    if not flow:
        raise HTTPException(status_code=404, detail="Flow not found.")

    norm_phone = normalize_phone(req.phone)
    if len(norm_phone) < 8:
        raise HTTPException(status_code=400, detail="Valid phone number is required for simulation.")

    brand = get_brand_name()
    first_name = req.shopper_name.strip().split()[0]
    quiet_info = check_quiet_hours(req.timezone)
    active_discount: str | None = None
    active_discount_pct: float = 0.0
    elapsed_minutes = 0
    trace: list[dict[str, Any]] = []

    for idx, step in enumerate(flow.get("steps", []), start=1):
        stype = step.get("type", "send_sms")
        step_channel = step.get("channel") or ("whatsapp" if stype == "send_whatsapp" else "sms")
        rendered = (
            (step.get("body") or "")
            .replace("{{first_name}}", first_name)
            .replace("{{brand}}", brand)
            .replace("{{cart_total}}", f"${req.cart_total_usd:.2f}")
        )

        entry: dict[str, Any] = {
            "step_number": idx,
            "step_id": step.get("id", f"s_{idx}"),
            "type": stype,
            "label": step.get("label", stype),
            "channel": step_channel,
            "elapsed_minutes": elapsed_minutes,
            "status": "executed",
            "rendered_message": None,
            "segments": None,
            "payload": None,
        }

        if stype == "trigger":
            entry["detail"] = f"Triggered for {req.shopper_name} ({norm_phone}) — cart ${req.cart_total_usd:.2f}"
        elif stype == "wait":
            delay = int(step.get("delay_minutes", 0))
            elapsed_minutes += delay
            entry["elapsed_minutes"] = elapsed_minutes
            entry["detail"] = f"Simulated wait of {delay} minutes (cumulative +{elapsed_minutes}m)."
        elif stype == "condition":
            if req.check_quiet_hours_now and quiet_info["in_quiet_hours"]:
                entry["status"] = "deferred_quiet_hours"
                entry["detail"] = (
                    f"Quiet hours active in {quiet_info['timezone']} ({quiet_info['local_time']}). "
                    f"Step deferred until {quiet_info['next_allowed_utc']}."
                )
            else:
                entry["detail"] = f"Condition passed ({step.get('condition') or 'opted_in'}). Local time: {quiet_info['local_time']}."
        elif stype == "offer_discount":
            active_discount = step.get("discount_code") or "SAVE10"
            active_discount_pct = float(step.get("discount_pct") or 10.0)
            entry["detail"] = f"Attached discount code {active_discount} ({int(active_discount_pct)}% off)."
        elif stype in ("send_sms", "send_whatsapp", "text_to_buy"):
            if step.get("discount_code"):
                active_discount = step["discount_code"]
                active_discount_pct = float(step.get("discount_pct") or active_discount_pct or 10.0)
            adapter_name = "whatsapp_cloud" if step_channel == "whatsapp" else "twilio"
            seg = calculate_sms_segments(rendered)
            entry["rendered_message"] = rendered
            entry["segments"] = seg
            entry["payload"] = {
                "dry_run": True,
                "adapter": adapter_name,
                "to": norm_phone,
                "channel": step_channel,
                "body": rendered,
                "encoding": seg["encoding"],
                "segment_count": seg["segment_count"],
            }
            entry["detail"] = f"Dry-run {step_channel.upper()} dispatched via {adapter_name}."

            if stype == "text_to_buy" and req.simulate_yes_reply:
                link = generate_text_to_buy_checkout(
                    customer_name=req.shopper_name,
                    phone=norm_phone,
                    items=[{"title": f"{brand} Simulated Cart", "quantity": 1, "price": req.cart_total_usd}],
                    subtotal_usd=req.cart_total_usd,
                    discount_code=active_discount,
                    discount_pct=active_discount_pct,
                )
                entry["yes_reply_simulation"] = {
                    "shopper_reply": "YES",
                    "checkout_url": link["checkout_url"],
                    "is_demo_link": link["is_demo"],
                    "total_usd": link["total_usd"],
                    "provider": link["provider"],
                    "payload": link["payload"],
                }

        trace.append(entry)

    return {
        "flow_id": flow["id"],
        "flow_name": flow["name"],
        "is_demo_simulation": True,
        "shopper": {
            "name": req.shopper_name,
            "phone": norm_phone,
            "timezone": quiet_info["timezone"],
            "local_time": quiet_info["local_time"],
            "in_quiet_hours": quiet_info["in_quiet_hours"],
        },
        "steps_executed": len(trace),
        "trace": trace,
    }


# ── Broadcast Campaigns ─────────────────────────────────────────────────


@app.get("/api/campaigns")
def list_campaigns() -> dict[str, Any]:
    db = get_db()
    rows = db.list_campaigns()
    return {"campaigns": rows, "total": len(rows)}


@app.post("/api/campaigns/preview")
def preview_campaign(req: CampaignPreviewRequest) -> dict[str, Any]:
    db = get_db()
    audience = db.list_subscribers(segment=req.segment, limit=500)
    seg_info = calculate_sms_segments(req.body)
    quiet_deferred = 0
    for sub in audience:
        if check_quiet_hours(sub.get("timezone"))["in_quiet_hours"]:
            quiet_deferred += 1
    return {
        "segment": req.segment,
        "channel": req.channel,
        "audience_count": len(audience),
        "currently_in_quiet_hours": quiet_deferred,
        "sms_metrics": seg_info,
        "sample_recipients": [
            {"id": s["id"], "name": s["name"], "phone": s["phone"], "timezone": s["timezone"]}
            for s in audience[:5]
        ],
    }


@app.post("/api/campaigns", status_code=201)
def create_campaign(req: CampaignCreateRequest) -> dict[str, Any]:
    db = get_db()
    audience = db.list_subscribers(segment=req.segment, limit=500)
    cmp = db.create_campaign(
        {
            **req.model_dump(),
            "recipient_count": len(audience),
            "status": "draft",
            "is_demo": not has_any_live_keys(),
        }
    )
    return {"campaign": cmp}


@app.patch("/api/campaigns/{campaign_id}")
def update_campaign(campaign_id: str, req: CampaignUpdateRequest) -> dict[str, Any]:
    db = get_db()
    updates = req.model_dump(exclude_unset=True)
    if "segment" in updates:
        updates["recipient_count"] = len(db.list_subscribers(segment=updates["segment"], limit=500))
    updated = db.update_campaign(campaign_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"campaign": updated}


@app.delete("/api/campaigns/{campaign_id}")
def delete_campaign(campaign_id: str) -> dict[str, Any]:
    db = get_db()
    if not db.delete_campaign(campaign_id):
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {"status": "deleted", "campaign_id": campaign_id}


@app.post("/api/campaigns/{campaign_id}/send")
def send_campaign(campaign_id: str, req: CampaignSendRequest) -> dict[str, Any]:
    db = get_db()
    cmp = db.get_campaign(campaign_id)
    if not cmp:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    # Include opted-out subscribers in audit evaluation only if segment is all_opted_in? No: target segment opted_in,
    # and enforce quiet hours + rate limits server-side on every recipient.
    recipients = db.list_subscribers(segment=cmp["segment"], limit=500)
    sent_count = 0
    deferred_count = 0
    blocked_count = 0
    results: list[dict[str, Any]] = []

    for sub in recipients:
        personalized = (
            cmp["body"]
            .replace("{{first_name}}", sub["name"].split()[0])
            .replace("{{brand}}", get_brand_name())
        )
        out = _send_outbound_guarded(
            db,
            phone=sub["phone"],
            channel=cmp["channel"],
            body=personalized,
            sender_type="campaign",
            campaign_id=campaign_id,
            discount_code=cmp.get("discount_code"),
            preferred_adapter=req.preferred_adapter,
            ignore_quiet_hours=req.ignore_quiet_hours,
            metadata={"campaign_id": campaign_id, "campaign_name": cmp["name"]},
        )
        status = out["message"]["status"]
        if status in ("sent", "dry_run"):
            sent_count += 1
        elif status == "deferred_quiet_hours":
            deferred_count += 1
        else:
            blocked_count += 1
        results.append(
            {
                "subscriber_id": sub["id"],
                "phone": sub["phone"],
                "status": status,
                "compliance_note": out["message"].get("compliance_note"),
            }
        )

    final_status = "sent" if has_any_live_keys() else "dry_run_sent"
    updated = db.update_campaign(
        campaign_id,
        {
            "status": final_status,
            "recipient_count": len(recipients),
            "sent_count": sent_count,
            "deferred_count": deferred_count,
            "blocked_count": blocked_count,
            "sent_at": utc_now_iso(),
        },
    )
    return {
        "campaign": updated,
        "summary": {
            "total_targeted": len(recipients),
            "sent": sent_count,
            "deferred_quiet_hours": deferred_count,
            "blocked": blocked_count,
            "mode": "live" if has_any_live_keys() else "dry_run",
        },
        "results": results,
    }


# ── Subscribers, Consent Ledger & Compliance ────────────────────────────


@app.get("/api/subscribers")
def list_subscribers(
    status: str | None = Query(default=None),
    channel_pref: str | None = Query(default=None),
    segment: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    if status and status not in VALID_SUBSCRIBER_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status '{status}'.")
    if channel_pref and channel_pref not in VALID_CHANNELS:
        raise HTTPException(status_code=400, detail=f"Invalid channel_pref '{channel_pref}'.")
    if segment and segment not in VALID_SEGMENTS:
        raise HTTPException(status_code=400, detail=f"Invalid segment '{segment}'.")
    db = get_db()
    subs = db.list_subscribers(status=status, channel_pref=channel_pref, segment=segment, q=q, limit=limit)
    return {"subscribers": subs, "total": len(subs)}


@app.post("/api/subscribers", status_code=201)
def create_subscriber(req: SubscriberCreateRequest) -> dict[str, Any]:
    db = get_db()
    sub = db.create_subscriber({**req.model_dump(), "is_demo": not has_any_live_keys()})
    return {"subscriber": sub}


@app.patch("/api/subscribers/{sub_id}")
def update_subscriber(sub_id: str, req: SubscriberUpdateRequest) -> dict[str, Any]:
    db = get_db()
    updated = db.update_subscriber(sub_id, req.model_dump(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Subscriber not found.")
    return {"subscriber": updated}


@app.delete("/api/subscribers/{sub_id}")
def delete_subscriber(sub_id: str) -> dict[str, Any]:
    db = get_db()
    if not db.delete_subscriber(sub_id):
        raise HTTPException(status_code=404, detail="Subscriber not found.")
    return {"status": "deleted", "subscriber_id": sub_id}


@app.get("/api/compliance/ledger")
def compliance_ledger(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
    db = get_db()
    q_start, q_end = get_quiet_hours()
    subs = db.list_subscribers(limit=1000)
    return {
        "events": db.list_consent_events(limit=limit),
        "summary": {
            "opted_in": sum(1 for s in subs if s["status"] == "opted_in"),
            "opted_out": sum(1 for s in subs if s["status"] == "opted_out"),
            "quiet_hours": f"{q_start}-{q_end}",
            "default_timezone": get_default_timezone(),
            "rate_limit_per_number_per_hour": get_rate_limit_per_number_per_hour(),
            "rate_limit_global_per_minute": get_rate_limit_global_per_minute(),
        },
        "disclaimer": "Informational readiness tooling only; not legal advice. Consult qualified counsel for TCPA/CTIA/carrier compliance.",
    }


@app.post("/api/compliance/test-keyword")
def test_compliance_keyword(req: ComplianceKeywordTestRequest) -> dict[str, Any]:
    db = get_db()
    return _handle_inbound_message(
        db,
        phone=req.phone,
        body=req.body,
        channel=req.channel,
        adapter="whatsapp_cloud" if req.channel == "whatsapp" else "twilio",
        raw_payload={"compliance_simulator": True},
    )


@app.get("/api/compliance/checklist")
def get_compliance_checklist() -> dict[str, Any]:
    db = get_db()
    items = db.list_checklist()
    done = sum(1 for i in items if i["status"] == "done")
    return {
        "items": items,
        "progress": {"done": done, "total": len(items)},
        "disclaimer": "US 10DLC & TCPA operational checklist for informational guidance only — not legal advice.",
    }


@app.patch("/api/compliance/checklist/{item_id}")
def update_compliance_checklist(item_id: str, req: ChecklistUpdateRequest) -> dict[str, Any]:
    db = get_db()
    updated = db.update_checklist_status(item_id, req.status)
    if not updated:
        raise HTTPException(status_code=404, detail="Checklist item not found.")
    return {"item": updated}


# ── Outbox & Channel Inbound Webhooks ───────────────────────────────────


@app.get("/api/outbox")
def list_outbox(
    channel: str | None = Query(default=None),
    status: str | None = Query(default=None),
    direction: str | None = Query(default=None),
    adapter: str | None = Query(default=None),
    limit: int = Query(default=150, ge=1, le=500),
) -> dict[str, Any]:
    if channel and channel not in VALID_CHANNELS:
        raise HTTPException(status_code=400, detail=f"Invalid channel '{channel}'.")
    if direction and direction not in ("inbound", "outbound"):
        raise HTTPException(status_code=400, detail=f"Invalid direction '{direction}'.")
    db = get_db()
    msgs = db.list_messages(channel=channel, status=status, direction=direction, adapter=adapter, limit=limit)
    return {"messages": msgs, "total": len(msgs), "integrations": get_integrations_status()}


@app.post("/api/webhooks/twilio", status_code=201)
async def webhook_twilio_inbound(
    request: Request,
    x_webhook_secret: str | None = Header(default=None),
) -> dict[str, Any]:
    _verify_webhook_secret(x_webhook_secret)
    content_type = (request.headers.get("content-type") or "").lower()
    data: dict[str, Any]
    if "application/json" in content_type:
        try:
            data = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Invalid JSON payload.") from exc
    else:
        form = await request.form()
        data = dict(form)

    from_phone = str(data.get("From") or data.get("from") or data.get("from_phone") or "").strip()
    body = str(data.get("Body") or data.get("body") or "").strip()
    msg_sid = str(data.get("MessageSid") or data.get("message_sid") or "") or None
    if not from_phone or not body:
        raise HTTPException(status_code=400, detail="Twilio webhook requires 'From' and 'Body' fields.")

    db = get_db()
    return _handle_inbound_message(
        db,
        phone=from_phone,
        body=body,
        channel="sms",
        adapter="twilio",
        customer_name=str(data.get("ProfileName") or "").strip() or None,
        external_id=msg_sid,
        raw_payload=data,
    )


@app.get("/api/webhooks/whatsapp")
def webhook_whatsapp_verify(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    expected = get_env("WHATSAPP_VERIFY_TOKEN", "").strip()
    if hub_mode != "subscribe" or not hub_challenge:
        raise HTTPException(status_code=400, detail="Missing hub.mode=subscribe or hub.challenge.")
    if expected and (not hub_verify_token or not hmac.compare_digest(hub_verify_token, expected)):
        raise HTTPException(status_code=403, detail="WhatsApp webhook verify token mismatch.")
    return PlainTextResponse(hub_challenge)


@app.post("/api/webhooks/whatsapp", status_code=201)
async def webhook_whatsapp_inbound(
    request: Request,
    x_webhook_secret: str | None = Header(default=None),
) -> dict[str, Any]:
    _verify_webhook_secret(x_webhook_secret)
    try:
        data = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON payload.") from exc

    # Support Meta WhatsApp Cloud nested format, Evolution API format, and simplified JSON
    from_phone = ""
    body = ""
    profile_name = None
    ext_id = None

    if isinstance(data, dict) and "entry" in data:
        try:
            change = data["entry"][0]["changes"][0]["value"]
            msg_obj = change["messages"][0]
            from_phone = str(msg_obj.get("from", ""))
            body = str((msg_obj.get("text") or {}).get("body", ""))
            ext_id = msg_obj.get("id")
            contacts = change.get("contacts") or []
            if contacts:
                profile_name = (contacts[0].get("profile") or {}).get("name")
        except (KeyError, IndexError, TypeError) as exc:
            raise HTTPException(status_code=400, detail="Malformed Meta WhatsApp webhook structure.") from exc
    elif isinstance(data, dict) and "data" in data and isinstance(data["data"], dict) and "key" in data["data"]:
        # Evolution API webhook format
        ev_data = data["data"]
        remote_jid = str((ev_data.get("key") or {}).get("remoteJid", ""))
        from_phone = remote_jid.split("@")[0]
        msg_content = ev_data.get("message") or {}
        body = str(msg_content.get("conversation") or (msg_content.get("extendedTextMessage") or {}).get("text") or "")
        profile_name = ev_data.get("pushName")
        ext_id = (ev_data.get("key") or {}).get("id")
    elif isinstance(data, dict):
        from_phone = str(data.get("from_phone") or data.get("from") or "").strip()
        body = str(data.get("body") or data.get("text") or "").strip()
        profile_name = data.get("profile_name") or data.get("sender_name")
        ext_id = data.get("message_id")

    if not from_phone or not body:
        raise HTTPException(status_code=400, detail="WhatsApp webhook requires sender phone and message body.")

    db = get_db()
    return _handle_inbound_message(
        db,
        phone=from_phone,
        body=body,
        channel="whatsapp",
        adapter="whatsapp_cloud",
        customer_name=profile_name,
        external_id=ext_id,
        raw_payload=data,
    )


@app.post("/api/webhooks/sms-gateway", status_code=201)
def webhook_generic_gateway(
    payload: GenericGatewayWebhookPayload,
    x_webhook_secret: str | None = Header(default=None),
) -> dict[str, Any]:
    _verify_webhook_secret(x_webhook_secret)
    db = get_db()
    return _handle_inbound_message(
        db,
        phone=payload.from_phone,
        body=payload.body,
        channel=payload.channel,
        adapter="generic_webhook",
        customer_name=payload.sender_name,
        external_id=payload.message_id,
        raw_payload=payload.model_dump(),
    )


# ── CSV Exports ─────────────────────────────────────────────────────────


@app.get("/api/exports/subscribers.csv")
def export_subscribers_csv() -> StreamingResponse:
    db = get_db()
    rows = db.list_subscribers(limit=2000)
    return _rows_to_csv_response(
        rows,
        "open-sms-commerce-subscribers.csv",
        ["id", "phone", "name", "email", "timezone", "channel_pref", "status", "opt_in_source", "opted_in_at", "opted_out_at", "ltv_usd", "orders_count"],
    )


@app.get("/api/exports/messages.csv")
def export_messages_csv() -> StreamingResponse:
    db = get_db()
    rows = db.list_messages(limit=2000)
    slim = [
        {
            "id": r["id"],
            "created_at": r["created_at"],
            "phone": r["phone"],
            "channel": r["channel"],
            "adapter": r["adapter"],
            "direction": r["direction"],
            "sender_type": r["sender_type"],
            "status": r["status"],
            "body": r["body"],
            "discount_code": r.get("discount_code") or "",
            "checkout_url": r.get("checkout_url") or "",
            "compliance_note": r.get("compliance_note") or "",
            "attributed_revenue_usd": r.get("attributed_revenue_usd", 0.0),
        }
        for r in rows
    ]
    return _rows_to_csv_response(
        slim,
        "open-sms-commerce-messages.csv",
        ["id", "created_at", "phone", "channel", "adapter", "direction", "sender_type", "status", "body", "discount_code", "checkout_url", "compliance_note", "attributed_revenue_usd"],
    )


@app.get("/api/exports/flows.csv")
def export_flows_csv() -> StreamingResponse:
    db = get_db()
    analytics_data = db.get_analytics(is_demo=not has_any_live_keys())
    return _rows_to_csv_response(
        analytics_data["per_flow_roi"],
        "open-sms-commerce-flows-performance.csv",
        ["id", "name", "channel", "trigger_type", "status", "enrolled_count", "sent_count", "reply_rate_pct", "click_rate_pct", "opt_out_rate_pct", "attributed_revenue_usd", "est_carrier_cost_usd", "roi_multiple"],
    )


# ── Settings (.env safe masked management) ──────────────────────────────


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    return {
        "settings": get_masked_settings(),
        "integrations": get_integrations_status(),
        "is_demo_data": not has_any_live_keys(),
    }


@app.put("/api/settings")
def update_settings(req: SettingsUpdateRequest) -> dict[str, Any]:
    result = save_env_settings(req.values)
    return {
        "status": "saved",
        **result,
        "settings": get_masked_settings(),
        "integrations": get_integrations_status(),
        "is_demo_data": not has_any_live_keys(),
    }


# ── SPA Static Frontend ─────────────────────────────────────────────────

if (WEB_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(WEB_DIST / "assets")), name="assets")


@app.get("/{full_path:path}", include_in_schema=False, response_model=None)
def serve_spa(full_path: str) -> FileResponse | JSONResponse:
    if full_path.startswith("api/") or full_path == "api":
        return JSONResponse(status_code=404, content={"detail": f"API route '/{full_path}' not found."})
    if WEB_DIST.exists():
        candidate = (WEB_DIST / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(WEB_DIST.resolve())):
            return FileResponse(candidate)
        index_html = WEB_DIST / "index.html"
        if index_html.exists():
            return FileResponse(index_html)
    return JSONResponse(
        status_code=503,
        content={"detail": "Frontend bundle not built yet. Run: cd web && npm install && npm run build"},
    )
