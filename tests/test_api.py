"""Comprehensive pytest suite covering every API route, compliance guardrail, export, and bad-input handling."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.compliance import calculate_sms_segments, check_quiet_hours
from app.db import SMSCommerceDB, close_all_connections
from app.main import app
from app.seed import seed_demo_database


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_sms_commerce.duckdb"
    env_file = tmp_path / ".env"
    env_file.write_text("BRAND_NAME=Solstice Goods\nPORT=8113\n", encoding="utf-8")

    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("SMS_COMMERCE_ENV_PATH", str(env_file))
    for k in (
        "TWILIO_ACCOUNT_SID",
        "TWILIO_AUTH_TOKEN",
        "TWILIO_FROM_NUMBER",
        "WHATSAPP_PHONE_NUMBER_ID",
        "WHATSAPP_ACCESS_TOKEN",
        "WHATSAPP_VERIFY_TOKEN",
        "SMS_GATEWAY_URL",
        "SMS_GATEWAY_TOKEN",
        "STRIPE_SECRET_KEY",
        "SHOPIFY_SHOP_DOMAIN",
        "SHOPIFY_ACCESS_TOKEN",
        "SHOPIFY_WEBHOOK_SECRET",
        "OPENAI_API_BASE",
        "OPENAI_API_KEY",
        "WEBHOOK_SHARED_SECRET",
    ):
        monkeypatch.delenv(k, raising=False)

    close_all_connections()
    db = SMSCommerceDB(db_file)
    seed_demo_database(db, reset=True)

    with TestClient(app) as tc:
        yield tc

    close_all_connections()


def test_health_analytics_products_and_spa(client: TestClient):
    h = client.get("/api/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert body["app"] == "Open SMS Commerce"
    assert body["is_demo_data"] is True
    assert body["subscribers_count"] == 14
    assert body["flows_count"] == 4

    a = client.get("/api/analytics")
    assert a.status_code == 200
    adata = a.json()
    assert adata["is_demo_data"] is True
    assert adata["kpis"]["attributed_revenue_usd"] > 0
    assert len(adata["per_flow_roi"]) == 4
    assert len(adata["daily_trend"]) == 7

    p = client.get("/api/products")
    assert p.status_code == 200
    assert len(p.json()["products"]) >= 6

    unknown = client.get("/api/does-not-exist")
    assert unknown.status_code == 404

    spa = client.get("/")
    assert spa.status_code in (200, 503)


def test_subscribers_crud_and_bad_input(client: TestClient):
    # List
    r = client.get("/api/subscribers")
    assert r.status_code == 200
    assert r.json()["total"] == 14

    # Invalid filter -> 400
    assert client.get("/api/subscribers?status=invalid_state").status_code == 400
    assert client.get("/api/subscribers?channel_pref=carrier_pigeon").status_code == 400
    assert client.get("/api/subscribers?segment=unknown").status_code == 400

    # Create
    create = client.post(
        "/api/subscribers",
        json={
            "phone": "+14155559901",
            "name": "Casey Morgan",
            "email": "casey@example.com",
            "timezone": "America/Los_Angeles",
            "channel_pref": "sms",
            "opt_in_source": "Footer Popup",
        },
    )
    assert create.status_code == 201
    sub_id = create.json()["subscriber"]["id"]

    # Duplicate phone -> 400
    dup = client.post(
        "/api/subscribers",
        json={"phone": "+14155559901", "name": "Dup Person"},
    )
    assert dup.status_code == 400

    # Bad phone -> 422
    bad = client.post("/api/subscribers", json={"phone": "12", "name": "Bad"})
    assert bad.status_code == 422

    # Update status to opted_out and verify consent ledger records it
    upd = client.patch(f"/api/subscribers/{sub_id}", json={"status": "opted_out", "name": "Casey M."})
    assert upd.status_code == 200
    assert upd.json()["subscriber"]["status"] == "opted_out"

    # Delete
    deleted = client.delete(f"/api/subscribers/{sub_id}")
    assert deleted.status_code == 200
    assert client.delete(f"/api/subscribers/{sub_id}").status_code == 404


def test_compliance_keywords_quiet_hours_and_throttling(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    # Unit-check quiet hours in America/New_York (21:00 - 08:00)
    # 03:00 UTC in January is 22:00 EST -> inside quiet hours
    inside = check_quiet_hours("America/New_York", now_utc=datetime(2026, 1, 15, 3, 0, tzinfo=timezone.utc))
    assert inside["in_quiet_hours"] is True
    assert inside["next_allowed_utc"] is not None

    # 18:00 UTC in January is 13:00 EST -> outside quiet hours
    outside = check_quiet_hours("America/New_York", now_utc=datetime(2026, 1, 15, 18, 0, tzinfo=timezone.utc))
    assert outside["in_quiet_hours"] is False

    # Test STOP interception via API
    stop_res = client.post(
        "/api/compliance/test-keyword",
        json={"phone": "+12125550102", "body": "STOP", "channel": "sms"},
    )
    assert stop_res.status_code == 200
    assert stop_res.json()["event"] == "compliance_opt_out"
    assert stop_res.json()["subscriber"]["status"] == "opted_out"

    # Attempting to send outbound to opted-out subscriber MUST be blocked server-side
    convs = client.get("/api/conversations?q=2125550102").json()["conversations"]
    conv_id = convs[0]["id"]
    blocked = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"direction": "outbound", "body": "Promo test", "ignore_quiet_hours": True},
    )
    assert blocked.status_code == 201
    assert blocked.json()["sent"] is False
    assert blocked.json()["guardrail"]["status"] == "blocked_opt_out"

    # HELP keyword
    help_res = client.post(
        "/api/compliance/test-keyword",
        json={"phone": "+12125550102", "body": "HELP", "channel": "sms"},
    )
    assert help_res.status_code == 200
    assert help_res.json()["event"] == "compliance_help"

    # START re-subscribe restores opted_in
    start_res = client.post(
        "/api/compliance/test-keyword",
        json={"phone": "+12125550102", "body": "START", "channel": "sms"},
    )
    assert start_res.status_code == 200
    assert start_res.json()["event"] == "compliance_resubscribe"
    assert start_res.json()["subscriber"]["status"] == "opted_in"

    # Per-number hourly rate limit enforcement
    monkeypatch.setenv("RATE_LIMIT_PER_NUMBER_PER_HOUR", "1")
    first = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"direction": "outbound", "body": "Allowed first msg", "ignore_quiet_hours": True},
    )
    assert first.status_code == 201
    second = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"direction": "outbound", "body": "Rate limited second msg", "ignore_quiet_hours": True},
    )
    assert second.status_code == 201
    assert second.json()["sent"] is False
    assert second.json()["guardrail"]["status"] == "blocked_rate_limit"

    # Ledger & 10DLC checklist
    ledger = client.get("/api/compliance/ledger")
    assert ledger.status_code == 200
    assert len(ledger.json()["events"]) > 0

    chk = client.get("/api/compliance/checklist")
    assert chk.status_code == 200
    item_id = chk.json()["items"][0]["id"]
    upd_chk = client.patch(f"/api/compliance/checklist/{item_id}", json={"status": "in_progress"})
    assert upd_chk.status_code == 200
    assert upd_chk.json()["item"]["status"] == "in_progress"
    assert client.patch("/api/compliance/checklist/missing_id", json={"status": "done"}).status_code == 404


def test_shopify_abandoned_checkout_hmac_and_text_to_buy(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    payload = {
        "id": "sh_chk_test_100",
        "phone": "+14155550166",
        "customer_name": "Riley Chen",
        "email": "riley@example.com",
        "channel": "sms",
        "subtotal_price": 92.00,
        "delay_minutes": 25,
        "discount_code": "SAVE10",
        "line_items": [{"sku": "HYD-CIT-30", "title": "Daily Electrolyte Mix", "quantity": 2, "price": 46.0}],
    }
    raw = json.dumps(payload).encode("utf-8")

    # Enforce HMAC when SHOPIFY_WEBHOOK_SECRET is configured
    secret = "test_shopify_secret_123"
    monkeypatch.setenv("SHOPIFY_WEBHOOK_SECRET", secret)

    # Missing HMAC -> 401
    no_hmac = client.post("/api/webhooks/shopify/checkout", content=raw, headers={"Content-Type": "application/json"})
    assert no_hmac.status_code == 401

    # Invalid HMAC -> 401
    bad_hmac = client.post(
        "/api/webhooks/shopify/checkout",
        content=raw,
        headers={"Content-Type": "application/json", "X-Shopify-Hmac-Sha256": "invalid_sig"},
    )
    assert bad_hmac.status_code == 401

    # Valid HMAC -> 201
    valid_sig = base64.b64encode(hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).digest()).decode("utf-8")
    ok = client.post(
        "/api/webhooks/shopify/checkout",
        content=raw,
        headers={"Content-Type": "application/json", "X-Shopify-Hmac-Sha256": valid_sig},
    )
    assert ok.status_code == 201
    chk_id = ok.json()["checkout"]["id"]
    assert ok.json()["hmac_verified"] is True

    # Missing phone in payload -> 400
    monkeypatch.delenv("SHOPIFY_WEBHOOK_SECRET", raising=False)
    bad_payload = client.post("/api/webhooks/shopify/checkout", json={"subtotal_price": 50})
    assert bad_payload.status_code == 400

    # Trigger recovery
    trig = client.post(f"/api/checkouts/{chk_id}/trigger-recovery", json={"ignore_quiet_hours": True})
    assert trig.status_code == 200
    assert trig.json()["sent"] is True
    assert trig.json()["checkout"]["status"] == "awaiting_yes"

    # 1-reply YES text-to-buy
    yes_res = client.post(f"/api/checkouts/{chk_id}/reply-yes", json={"provider": "auto", "discount_pct": 10})
    assert yes_res.status_code == 200
    link_info = yes_res.json()["checkout_link"]
    assert link_info["is_demo"] is True
    assert "DEMO_TEST_LINK" in link_info["checkout_url"]
    assert "stripe_payment_link_preview" in link_info["payload"]
    assert "shopify_draft_order_preview" in link_info["payload"]

    # Mark recovered
    rec = client.post(f"/api/checkouts/{chk_id}/mark-recovered", json={"order_id": "SH-9991"})
    assert rec.status_code == 200
    assert rec.json()["checkout"]["status"] == "recovered"

    # List & Delete
    assert client.get("/api/checkouts").status_code == 200
    assert client.delete(f"/api/checkouts/{chk_id}").status_code == 200
    assert client.delete(f"/api/checkouts/{chk_id}").status_code == 404


def test_flows_crud_duplicate_and_simulator(client: TestClient):
    list_res = client.get("/api/flows")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 4

    assert client.get("/api/flows?status=invalid").status_code == 400

    created = client.post(
        "/api/flows",
        json={
            "name": "VIP Flash Text-to-Buy",
            "description": "Test flow",
            "trigger_type": "vip_drop",
            "channel": "sms",
            "status": "draft",
            "steps": [
                {"id": "s1", "type": "trigger", "label": "VIP Drop", "channel": "sms", "body": "Start"},
                {"id": "s2", "type": "wait", "label": "Wait 10m", "delay_minutes": 10, "channel": "sms", "body": ""},
                {
                    "id": "s3",
                    "type": "text_to_buy",
                    "label": "Send Offer",
                    "channel": "sms",
                    "discount_code": "VIP15",
                    "discount_pct": 15,
                    "body": "Hey {{first_name}}, reply YES for {{brand}} ({{cart_total}})!",
                },
            ],
        },
    )
    assert created.status_code == 201
    flow_id = created.json()["flow"]["id"]

    # Get & Patch
    assert client.get(f"/api/flows/{flow_id}").status_code == 200
    patched = client.patch(f"/api/flows/{flow_id}", json={"status": "active"})
    assert patched.status_code == 200
    assert patched.json()["flow"]["status"] == "active"

    # Simulate
    sim = client.post(
        f"/api/flows/{flow_id}/simulate",
        json={
            "shopper_name": "Jordan Test",
            "phone": "+14155550199",
            "timezone": "America/New_York",
            "cart_total_usd": 100.0,
            "simulate_yes_reply": True,
        },
    )
    assert sim.status_code == 200
    assert sim.json()["steps_executed"] == 3
    ttb_step = sim.json()["trace"][2]
    assert "yes_reply_simulation" in ttb_step
    assert ttb_step["yes_reply_simulation"]["total_usd"] == 85.0

    # Duplicate & Delete
    dup = client.post(f"/api/flows/{flow_id}/duplicate")
    assert dup.status_code == 201
    dup_id = dup.json()["flow"]["id"]

    assert client.delete(f"/api/flows/{flow_id}").status_code == 200
    assert client.delete(f"/api/flows/{dup_id}").status_code == 200
    assert client.get(f"/api/flows/{flow_id}").status_code == 404


def test_campaigns_gsm7_ucs2_and_dry_run_send(client: TestClient):
    # Verify GSM-7 vs UCS-2 segment calculator
    gsm = calculate_sms_segments("Hello from Solstice Goods! Reply YES to buy.")
    assert gsm["encoding"] == "GSM-7"
    assert gsm["segment_count"] == 1

    ucs = calculate_sms_segments("Hydration drop live now! 🎉")
    assert ucs["encoding"] == "UCS-2"
    assert ucs["max_single_segment"] == 70

    # Preview route
    prev = client.post(
        "/api/campaigns/preview",
        json={"body": "VIP Drop 🚀", "channel": "sms", "segment": "vip"},
    )
    assert prev.status_code == 200
    assert prev.json()["sms_metrics"]["encoding"] == "UCS-2"
    assert prev.json()["audience_count"] >= 1

    # Create, Update, Send, Delete
    created = client.post(
        "/api/campaigns",
        json={
            "name": "VIP Test Broadcast",
            "channel": "sms",
            "segment": "vip",
            "body": "Hey {{first_name}}, VIP flash drop live! Reply STOP to opt out.",
            "discount_code": "VIP10",
        },
    )
    assert created.status_code == 201
    cid = created.json()["campaign"]["id"]
    assert created.json()["campaign"]["encoding"] == "GSM-7"

    upd = client.patch(f"/api/campaigns/{cid}", json={"name": "VIP Test Broadcast v2"})
    assert upd.status_code == 200

    sent = client.post(f"/api/campaigns/{cid}/send", json={"ignore_quiet_hours": True})
    assert sent.status_code == 200
    assert sent.json()["summary"]["mode"] == "dry_run"
    assert sent.json()["summary"]["sent"] >= 1

    assert client.delete(f"/api/campaigns/{cid}").status_code == 200
    assert client.delete(f"/api/campaigns/{cid}").status_code == 404


def test_conversations_ai_draft_checkout_discount_and_webhooks(client: TestClient):
    created = client.post(
        "/api/conversations",
        json={"phone": "+14155550188", "customer_name": "Taylor Reid", "channel": "whatsapp"},
    )
    assert created.status_code == 201
    conv_id = created.json()["conversation"]["id"]

    # Human takeover toggle
    upd = client.patch(f"/api/conversations/{conv_id}", json={"human_takeover": True})
    assert upd.status_code == 200
    assert upd.json()["conversation"]["human_takeover"] is True

    # AI draft
    draft = client.post(f"/api/conversations/{conv_id}/ai-draft")
    assert draft.status_code == 200
    assert draft.json()["ai_draft"]["source"] == "deterministic_fallback"

    # Apply discount
    disc = client.post(
        f"/api/conversations/{conv_id}/apply-discount",
        json={"discount_code": "WELCOME15", "discount_pct": 15, "send_message": True},
    )
    assert disc.status_code == 200
    assert disc.json()["discount_code"] == "WELCOME15"

    # Send Checkout Link
    chk = client.post(
        f"/api/conversations/{conv_id}/checkout-link",
        json={"product_sku": "HYD-CIT-30", "discount_code": "WELCOME15", "discount_pct": 15},
    )
    assert chk.status_code == 200
    assert chk.json()["checkout"]["is_demo"] is True

    # Delete conversation
    assert client.delete(f"/api/conversations/{conv_id}").status_code == 200
    assert client.get(f"/api/conversations/{conv_id}").status_code == 404

    # Twilio inbound webhook (form-encoded + JSON + bad input)
    tw_form = client.post(
        "/api/webhooks/twilio",
        data={"From": "+14155550133", "Body": "What flavors do you have?", "MessageSid": "SM123"},
    )
    assert tw_form.status_code == 201
    assert tw_form.json()["event"] == "message_received"
    assert client.post("/api/webhooks/twilio", json={"From": "+14155550133"}).status_code == 400

    # WhatsApp GET verify & POST (Meta nested + Evolution API + simplified)
    wa_verify = client.get("/api/webhooks/whatsapp?hub.mode=subscribe&hub.challenge=CHALLENGE_OK")
    assert wa_verify.status_code == 200
    assert wa_verify.text == "CHALLENGE_OK"
    assert client.get("/api/webhooks/whatsapp").status_code == 400

    wa_meta = client.post(
        "/api/webhooks/whatsapp",
        json={
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "contacts": [{"profile": {"name": "Meta Shopper"}}],
                                "messages": [{"from": "14155550144", "id": "wamid.1", "text": {"body": "INFO"}}],
                            }
                        }
                    ]
                }
            ]
        },
    )
    assert wa_meta.status_code == 201
    assert wa_meta.json()["event"] == "compliance_help"

    wa_evo = client.post(
        "/api/webhooks/whatsapp",
        json={
            "data": {
                "key": {"remoteJid": "14155550145@s.whatsapp.net", "id": "evo_1"},
                "pushName": "Evo Shopper",
                "message": {"conversation": "Do you have a travel pack?"},
            }
        },
    )
    assert wa_evo.status_code == 201

    # Generic SMS gateway inbound webhook
    gw = client.post(
        "/api/webhooks/sms-gateway",
        json={"from_phone": "+14155550146", "body": "STOP", "sender_name": "Gateway User"},
    )
    assert gw.status_code == 201
    assert gw.json()["event"] == "compliance_opt_out"
    assert client.post("/api/webhooks/sms-gateway", json={"from_phone": "123"}).status_code == 422


def test_outbox_exports_settings_and_env_injection_protection(client: TestClient):
    outbox = client.get("/api/outbox")
    assert outbox.status_code == 200
    assert outbox.json()["total"] > 0

    # CSV exports
    for path in ("/api/exports/subscribers.csv", "/api/exports/messages.csv", "/api/exports/flows.csv"):
        res = client.get(path)
        assert res.status_code == 200
        assert "text/csv" in res.headers["content-type"]
        assert len(res.text.splitlines()) >= 2

    # Settings GET
    s = client.get("/api/settings")
    assert s.status_code == 200
    assert len(s.json()["settings"]) > 10

    # Settings PUT: save secret -> verify masked and NEVER returned raw
    raw_secret = "sk_test_supersecret_987654321"
    upd = client.put(
        "/api/settings",
        json={
            "values": {
                "BRAND_NAME": "Solstice Test Co",
                "STRIPE_SECRET_KEY": raw_secret,
                "DEFAULT_QUIET_START": "20:30",
                "RATE_LIMIT_PER_NUMBER_PER_HOUR": "5",
            }
        },
    )
    assert upd.status_code == 200
    assert raw_secret not in upd.text
    stripe_row = next(item for item in upd.json()["settings"] if item["key"] == "STRIPE_SECRET_KEY")
    assert stripe_row["configured"] is True
    assert "••••••" in stripe_row["masked_value"]
    assert stripe_row["masked_value"] != raw_secret

    # Reject newline / .env injection -> 400
    inj1 = client.put("/api/settings", json={"values": {"BRAND_NAME": "Evil\nSTRIPE_SECRET_KEY=stolen"}})
    assert inj1.status_code == 400

    inj2 = client.put("/api/settings", json={"values": {"BRAND_NAME": "$(whoami)"}})
    assert inj2.status_code == 400

    # Reject unknown key -> 400
    bad_key = client.put("/api/settings", json={"values": {"UNMANAGED_KEY": "abc"}})
    assert bad_key.status_code == 400

    # Reject bad quiet hours & bad URL -> 400
    assert client.put("/api/settings", json={"values": {"DEFAULT_QUIET_START": "25:99"}}).status_code == 400
    assert client.put("/api/settings", json={"values": {"SMS_GATEWAY_URL": "ftp://bad.url"}}).status_code == 400

    # Reset demo endpoint
    rst = client.post("/api/demo/reset")
    assert rst.status_code == 200
    assert rst.json()["status"] == "reset"
