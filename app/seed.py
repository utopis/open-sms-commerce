"""Deterministic, clearly-labeled demo dataset for Open SMS Commerce."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.db import SMSCommerceDB


def _iso_ago(*, days: int = 0, hours: int = 0, minutes: int = 0) -> str:
    dt = datetime.now(timezone.utc) - timedelta(days=days, hours=hours, minutes=minutes)
    return dt.replace(microsecond=0).isoformat()


def seed_demo_database(db: SMSCommerceDB, reset: bool = False) -> dict[str, int]:
    """Populate deterministic demo commerce data for Solstice Goods."""
    if reset:
        db.clear_all()
    elif db.count_subscribers() > 0:
        return {
            "subscribers": db.count_subscribers(),
            "flows": db.count_flows(),
            "conversations": db.count_conversations(),
        }

    # 1. Catalog Products
    products = [
        {
            "id": "prod_hyd_citrus",
            "sku": "HYD-CIT-30",
            "title": "Daily Electrolyte Mix",
            "variant": "Meyer Lemon · 30 Stick Pack",
            "price_usd": 44.00,
            "inventory": 312,
            "shopify_variant_id": "4490101001",
            "category": "Hydration",
        },
        {
            "id": "prod_hyd_berry",
            "sku": "HYD-BRY-30",
            "title": "Daily Electrolyte Mix",
            "variant": "Wild Blackberry · 30 Stick Pack",
            "price_usd": 44.00,
            "inventory": 195,
            "shopify_variant_id": "4490101002",
            "category": "Hydration",
        },
        {
            "id": "prod_sleep_mag",
            "sku": "SLP-MAG-60",
            "title": "Evening Magnesium Complex",
            "variant": "60 Capsules · Unflavored",
            "price_usd": 38.00,
            "inventory": 240,
            "shopify_variant_id": "4490101003",
            "category": "Recovery",
        },
        {
            "id": "prod_starter_kit",
            "sku": "KIT-STR-01",
            "title": "Solstice Starter Ritual Kit",
            "variant": "Electrolytes + Frother + Glass Tumbler",
            "price_usd": 79.00,
            "inventory": 84,
            "shopify_variant_id": "4490101004",
            "category": "Bundles",
        },
        {
            "id": "prod_travel_pack",
            "sku": "TRV-MIX-12",
            "title": "Variety Travel Pack",
            "variant": "12 Assorted Sticks",
            "price_usd": 22.00,
            "inventory": 410,
            "shopify_variant_id": "4490101005",
            "category": "Hydration",
        },
        {
            "id": "prod_vip_bundle",
            "sku": "VIP-90D-01",
            "title": "90-Day Athlete Supply Bundle",
            "variant": "3x Electrolytes + Magnesium",
            "price_usd": 148.00,
            "inventory": 52,
            "shopify_variant_id": "4490101006",
            "category": "Bundles",
        },
    ]
    for p in products:
        db.upsert_product(p)

    # 2. Subscribers (with realistic opt-in sources, timezones, and 2 STOP opt-outs)
    subscribers_seed = [
        ("sub_01", "+14155550101", "Maya Linford", "maya@example.com", "America/Los_Angeles", "sms", "opted_in", "Checkout SMS Checkbox", ["vip", "repeat"], 342.0, 5, "4242"),
        ("sub_02", "+12125550102", "Jordan Brooks", "jordan.b@example.com", "America/New_York", "sms", "opted_in", "Two-Tap Mobile Popup", ["abandoned_cart"], 88.0, 1, "1881"),
        ("sub_03", "+13125550103", "Elena Ramirez", "elena.r@example.com", "America/Chicago", "whatsapp", "opted_in", "WhatsApp Click-to-Chat Ad", ["vip", "repeat"], 418.0, 6, "9012"),
        ("sub_04", "+15125550104", "Devon Carter", "devon.c@example.com", "America/Chicago", "sms", "opted_in", "Keyword JOIN (Packaging QR)", ["repeat"], 176.0, 3, "5510"),
        ("sub_05", "+16465550105", "Hannah Patel", "hannah.p@example.com", "America/New_York", "whatsapp", "opted_in", "Checkout WhatsApp Opt-In", ["abandoned_cart"], 79.0, 1, "3304"),
        ("sub_06", "+12065550106", "Lucas Bennett", "lucas.b@example.com", "America/Los_Angeles", "sms", "opted_in", "Two-Tap Mobile Popup", ["vip"], 264.0, 4, "7721"),
        ("sub_07", "+447700900107", "Chloe Thornton", "chloe.t@example.co.uk", "Europe/London", "whatsapp", "opted_in", "Instagram Story Link", ["repeat"], 194.0, 3, "6640"),
        ("sub_08", "+13055550108", "Mateo Alvarez", "mateo.a@example.com", "America/New_York", "sms", "opted_in", "Checkout SMS Checkbox", ["abandoned_cart"], 44.0, 1, "2098"),
        ("sub_09", "+14045550109", "Sienna Wright", "sienna.w@example.com", "America/New_York", "sms", "opted_in", "VIP Drop Early-Access Form", ["vip", "repeat"], 520.0, 7, "8844"),
        ("sub_10", "+13035550110", "Caleb Dawson", "caleb.d@example.com", "America/Denver", "sms", "opted_in", "Checkout SMS Checkbox", [], 44.0, 1, "1120"),
        ("sub_11", "+16175550111", "Nora Gallagher", "nora.g@example.com", "America/New_York", "whatsapp", "opted_in", "Post-Purchase QR Insert", ["repeat"], 162.0, 2, "4499"),
        ("sub_12", "+15035550112", "Owen Mercer", "owen.m@example.com", "America/Los_Angeles", "sms", "opted_in", "Two-Tap Mobile Popup", ["abandoned_cart"], 0.0, 0, None),
        ("sub_13", "+17185550113", "Tessa Kowalski", "tessa.k@example.com", "America/New_York", "sms", "opted_out", "Two-Tap Mobile Popup", [], 44.0, 1, None),
        ("sub_14", "+14155550114", "Marcus Grant", "marcus.g@example.com", "America/Los_Angeles", "sms", "opted_out", "Checkout SMS Checkbox", [], 38.0, 1, None),
    ]
    for idx, row in enumerate(subscribers_seed):
        sid, phone, name, email, tz, ch, status, src, tags, ltv, orders, last4 = row
        db.create_subscriber(
            {
                "id": sid,
                "phone": phone,
                "name": name,
                "email": email,
                "timezone": tz,
                "channel_pref": ch,
                "status": status,
                "opt_in_source": src,
                "tags": tags,
                "ltv_usd": ltv,
                "orders_count": orders,
                "saved_card_last4": last4,
                "is_demo": True,
                "created_at": _iso_ago(days=28 - idx),
                "opted_in_at": _iso_ago(days=28 - idx),
                "opted_out_at": _iso_ago(days=2) if status == "opted_out" else None,
            },
            log_consent=True,
        )

    # Extra explicit STOP/HELP consent events for audit visibility
    db.add_consent_event(
        subscriber_id="sub_13",
        phone="+17185550113",
        event_type="opt_out",
        keyword="STOP",
        source="Inbound Twilio Webhook",
        channel="sms",
        note="Shopper replied STOP; auto-confirmed opt-out and added to suppression list.",
        created_at=_iso_ago(days=2, hours=4),
    )
    db.add_consent_event(
        subscriber_id="sub_04",
        phone="+15125550104",
        event_type="help_request",
        keyword="HELP",
        source="Inbound Twilio Webhook",
        channel="sms",
        note="Auto-dispatched brand support & opt-out instructions.",
        created_at=_iso_ago(days=1, hours=6),
    )

    # 3. Flows (4 shipped templates: Abandoned Cart Recovery, Post-Purchase Upsell, VIP Drop, Winback)
    flows_seed = [
        {
            "id": "flow_abandoned_cart",
            "name": "Abandoned Cart Text-to-Buy",
            "slug": "abandoned-cart-text-to-buy",
            "description": "Triggers 30 min after Shopify checkouts/update, checks consent & quiet hours, offers 10% off, and converts via 1-reply YES checkout link.",
            "trigger_type": "abandoned_checkout",
            "channel": "sms",
            "status": "active",
            "is_template": True,
            "enrolled_count": 412,
            "sent_count": 389,
            "reply_count": 114,
            "click_count": 146,
            "opt_out_count": 4,
            "attributed_revenue_usd": 14820.00,
            "steps": [
                {"id": "st_1", "type": "trigger", "label": "Shopify Abandoned Checkout Webhook", "delay_minutes": 0, "condition": "subtotal >= 35", "channel": "sms", "body": "Trigger on POST /api/webhooks/shopify/checkout"},
                {"id": "st_2", "type": "wait", "label": "Wait 30 minutes (cancel if paid)", "delay_minutes": 30, "condition": "order_not_paid", "channel": "sms", "body": "Pause 30 min before first nudge."},
                {"id": "st_3", "type": "condition", "label": "Check Opt-In & Quiet Hours", "delay_minutes": 0, "condition": "opted_in AND outside_quiet_hours", "channel": "sms", "body": "Defer automatically if shopper local time is 9 PM - 8 AM."},
                {"id": "st_4", "type": "offer_discount", "label": "Attach 10% Recovery Code (SAVE10)", "delay_minutes": 0, "condition": "", "channel": "sms", "discount_code": "SAVE10", "discount_pct": 10, "body": "Apply single-use 10% incentive to cart."},
                {"id": "st_5", "type": "text_to_buy", "label": "Send 1-Reply Text-to-Buy SMS", "delay_minutes": 0, "condition": "", "channel": "sms", "discount_code": "SAVE10", "discount_pct": 10, "body": "Hey {{first_name}}, your {{brand}} cart ({{cart_total}}) is reserved with 10% off (code SAVE10). Reply YES to buy in 1 tap with your instant checkout link! Reply STOP to opt out."},
            ],
            "created_at": _iso_ago(days=20),
        },
        {
            "id": "flow_post_purchase",
            "name": "Post-Purchase WhatsApp Upsell",
            "slug": "post-purchase-whatsapp-upsell",
            "description": "Engages first-time buyers on WhatsApp 2 hours after checkout with a complementary Evening Magnesium 1-tap add-on.",
            "trigger_type": "post_purchase",
            "channel": "whatsapp",
            "status": "active",
            "is_template": True,
            "enrolled_count": 295,
            "sent_count": 284,
            "reply_count": 98,
            "click_count": 112,
            "opt_out_count": 2,
            "attributed_revenue_usd": 8940.00,
            "steps": [
                {"id": "pp_1", "type": "trigger", "label": "Order Paid Event", "delay_minutes": 0, "condition": "orders_count >= 1", "channel": "whatsapp", "body": "Trigger after Shopify orders/paid"},
                {"id": "pp_2", "type": "wait", "label": "Wait 2 hours", "delay_minutes": 120, "condition": "", "channel": "whatsapp", "body": "Give buyer time to see confirmation email."},
                {"id": "pp_3", "type": "send_whatsapp", "label": "WhatsApp Add-On Pitch", "delay_minutes": 0, "condition": "", "channel": "whatsapp", "product_sku": "SLP-MAG-60", "body": "Thanks for your order, {{first_name}}! 64% of {{brand}} customers pair Electrolytes with our Evening Magnesium Complex ($38). Want to add it with free shipping?"},
                {"id": "pp_4", "type": "text_to_buy", "label": "Reply YES for Instant Add-On Link", "delay_minutes": 0, "condition": "", "channel": "whatsapp", "product_sku": "SLP-MAG-60", "discount_code": "PAIR15", "discount_pct": 15, "body": "Reply YES and I will send your 1-tap Stripe/Shopify checkout link with 15% off (PAIR15) right here."},
            ],
            "created_at": _iso_ago(days=18),
        },
        {
            "id": "flow_vip_drop",
            "name": "VIP Early-Access Product Drop",
            "slug": "vip-early-access-drop",
            "description": "Gives high-LTV subscribers 2-hour early access to seasonal limited drops with 1-reply Text-to-Buy reservation.",
            "trigger_type": "vip_drop",
            "channel": "sms",
            "status": "active",
            "is_template": True,
            "enrolled_count": 180,
            "sent_count": 174,
            "reply_count": 72,
            "click_count": 96,
            "opt_out_count": 1,
            "attributed_revenue_usd": 11240.00,
            "steps": [
                {"id": "vip_1", "type": "trigger", "label": "VIP Segment Drop Launch", "delay_minutes": 0, "condition": "ltv_usd >= 150", "channel": "sms", "body": "Target VIP subscribers"},
                {"id": "vip_2", "type": "condition", "label": "Confirm Active Consent & Quiet Hours", "delay_minutes": 0, "condition": "opted_in AND outside_quiet_hours", "channel": "sms", "body": "Server-side compliance check"},
                {"id": "vip_3", "type": "text_to_buy", "label": "Early Access Reserve Text", "delay_minutes": 0, "condition": "", "channel": "sms", "product_sku": "VIP-90D-01", "body": "VIP Early Access {{first_name}}: The 90-Day Athlete Supply Bundle ($148) is live 2 hours before public launch. Reply YES to claim yours via instant checkout link! STOP to opt out."},
            ],
            "created_at": _iso_ago(days=14),
        },
        {
            "id": "flow_winback",
            "name": "60-Day Replenishment Winback",
            "slug": "60-day-replenishment-winback",
            "description": "Re-engages lapsed 60-day customers across SMS and WhatsApp with a personalized flavor check-in and 15% off bundle offer.",
            "trigger_type": "winback",
            "channel": "omnichannel",
            "status": "paused",
            "is_template": True,
            "enrolled_count": 215,
            "sent_count": 201,
            "reply_count": 46,
            "click_count": 64,
            "opt_out_count": 3,
            "attributed_revenue_usd": 4890.00,
            "steps": [
                {"id": "wb_1", "type": "trigger", "label": "60 Days Since Last Order", "delay_minutes": 0, "condition": "days_since_order >= 60", "channel": "sms", "body": "Replenishment window reached"},
                {"id": "wb_2", "type": "offer_discount", "label": "Generate 15% Winback Code (BACK15)", "delay_minutes": 0, "condition": "", "channel": "sms", "discount_code": "BACK15", "discount_pct": 15, "body": "Attach BACK15"},
                {"id": "wb_3", "type": "send_sms", "label": "2-Way Restock Check-In", "delay_minutes": 0, "condition": "", "channel": "sms", "discount_code": "BACK15", "body": "Hey {{first_name}}, running low on {{brand}} Electrolytes? Use BACK15 for 15% off your refill, or reply YES and I'll text a 1-tap reorder link. Reply STOP to opt out."},
                {"id": "wb_4", "type": "wait", "label": "Wait 48 hours if no reply", "delay_minutes": 2880, "condition": "no_reply", "channel": "whatsapp", "body": "Follow up on WhatsApp if subscriber prefers WhatsApp"},
                {"id": "wb_5", "type": "send_whatsapp", "label": "WhatsApp Final Reminder", "delay_minutes": 0, "condition": "", "channel": "whatsapp", "discount_code": "BACK15", "body": "Last call {{first_name}} — your 15% refill code BACK15 expires tonight. Reply YES for your 1-tap checkout link!"},
            ],
            "created_at": _iso_ago(days=10),
        },
    ]
    for f in flows_seed:
        db.create_flow(f)

    # 4. Campaigns
    campaigns_seed = [
        {
            "id": "cmp_vip_spring",
            "name": "VIP Weekend Restock Flash",
            "channel": "sms",
            "segment": "vip",
            "body": "Solstice Goods VIP: Meyer Lemon 30-packs just restocked! Use VIP15 for 15% off today or reply YES for a 1-tap checkout link. Reply STOP to opt out.",
            "discount_code": "VIP15",
            "status": "dry_run_sent",
            "recipient_count": 4,
            "sent_count": 4,
            "deferred_count": 0,
            "blocked_count": 0,
            "click_count": 3,
            "reply_count": 2,
            "attributed_revenue_usd": 1960.00,
            "created_at": _iso_ago(days=5),
            "sent_at": _iso_ago(days=5),
        },
        {
            "id": "cmp_wa_bundle",
            "name": "WhatsApp Hydration + Magnesium Bundle",
            "channel": "whatsapp",
            "segment": "whatsapp_only",
            "body": "Hey from Solstice Goods! Our Evening Magnesium + Daily Electrolyte bundle is $12 off through Sunday. Reply YES and we'll send your instant checkout link.",
            "discount_code": "BUNDLE12",
            "status": "dry_run_sent",
            "recipient_count": 4,
            "sent_count": 3,
            "deferred_count": 1,
            "blocked_count": 0,
            "click_count": 2,
            "reply_count": 2,
            "attributed_revenue_usd": 1180.00,
            "created_at": _iso_ago(days=2),
            "sent_at": _iso_ago(days=2),
        },
        {
            "id": "cmp_draft_drop",
            "name": "New Blackberry Flavor Launch (Draft)",
            "channel": "sms",
            "segment": "all_opted_in",
            "body": "Wild Blackberry Electrolytes are here! Grab a 30-pack with free 2-day shipping when you order $50+. Reply YES for instant checkout. STOP to opt out.",
            "discount_code": "BERRY10",
            "status": "draft",
            "recipient_count": 12,
            "sent_count": 0,
            "deferred_count": 0,
            "blocked_count": 0,
            "click_count": 0,
            "reply_count": 0,
            "attributed_revenue_usd": 0.0,
            "created_at": _iso_ago(hours=8),
            "sent_at": None,
        },
    ]
    for c in campaigns_seed:
        db.create_campaign(c)

    # 5. Abandoned Checkouts
    checkouts_seed = [
        {
            "id": "chk_01",
            "external_checkout_id": "sh_chk_9901842",
            "subscriber_id": "sub_02",
            "phone": "+12125550102",
            "customer_name": "Jordan Brooks",
            "customer_email": "jordan.b@example.com",
            "channel": "sms",
            "cart_items": [
                {"sku": "KIT-STR-01", "title": "Solstice Starter Ritual Kit", "quantity": 1, "price": 79.00},
                {"sku": "TRV-MIX-12", "title": "Variety Travel Pack", "quantity": 1, "price": 22.00},
            ],
            "subtotal_usd": 101.00,
            "discount_code": "SAVE10",
            "delay_minutes": 30,
            "status": "awaiting_yes",
            "created_at": _iso_ago(hours=2),
        },
        {
            "id": "chk_02",
            "external_checkout_id": "sh_chk_9901875",
            "subscriber_id": "sub_05",
            "phone": "+16465550105",
            "customer_name": "Hannah Patel",
            "customer_email": "hannah.p@example.com",
            "channel": "whatsapp",
            "cart_items": [
                {"sku": "HYD-CIT-30", "title": "Daily Electrolyte Mix (Meyer Lemon)", "quantity": 2, "price": 44.00},
            ],
            "subtotal_usd": 88.00,
            "discount_code": "SAVE10",
            "delay_minutes": 30,
            "status": "scheduled",
            "created_at": _iso_ago(minutes=25),
        },
        {
            "id": "chk_03",
            "external_checkout_id": "sh_chk_9901710",
            "subscriber_id": "sub_01",
            "phone": "+14155550101",
            "customer_name": "Maya Linford",
            "customer_email": "maya@example.com",
            "channel": "sms",
            "cart_items": [
                {"sku": "VIP-90D-01", "title": "90-Day Athlete Supply Bundle", "quantity": 1, "price": 148.00},
            ],
            "subtotal_usd": 148.00,
            "discount_code": "VIP15",
            "checkout_url": "https://solsticegoods.example/demo-test-checkout/a8f12c0911b4?mode=DEMO_TEST_LINK&total=125.80&discount=VIP15",
            "delay_minutes": 30,
            "status": "recovered",
            "recovered_order_id": "SH-48219",
            "recovered_revenue_usd": 125.80,
            "created_at": _iso_ago(days=1, hours=3),
        },
        {
            "id": "chk_04",
            "external_checkout_id": "sh_chk_9901788",
            "subscriber_id": "sub_08",
            "phone": "+13055550108",
            "customer_name": "Mateo Alvarez",
            "customer_email": "mateo.a@example.com",
            "channel": "sms",
            "cart_items": [
                {"sku": "SLP-MAG-60", "title": "Evening Magnesium Complex", "quantity": 1, "price": 38.00},
                {"sku": "HYD-BRY-30", "title": "Daily Electrolyte Mix (Wild Blackberry)", "quantity": 1, "price": 44.00},
            ],
            "subtotal_usd": 82.00,
            "discount_code": "SAVE10",
            "delay_minutes": 30,
            "status": "messaged",
            "created_at": _iso_ago(hours=5),
        },
        {
            "id": "chk_05",
            "external_checkout_id": "sh_chk_9901602",
            "subscriber_id": "sub_03",
            "phone": "+13125550103",
            "customer_name": "Elena Ramirez",
            "customer_email": "elena.r@example.com",
            "channel": "whatsapp",
            "cart_items": [
                {"sku": "KIT-STR-01", "title": "Solstice Starter Ritual Kit", "quantity": 1, "price": 79.00},
            ],
            "subtotal_usd": 79.00,
            "discount_code": "PAIR15",
            "checkout_url": "https://solsticegoods.example/demo-test-checkout/c4410d7e892a?mode=DEMO_TEST_LINK&total=67.15&discount=PAIR15",
            "delay_minutes": 30,
            "status": "recovered",
            "recovered_order_id": "SH-48192",
            "recovered_revenue_usd": 67.15,
            "created_at": _iso_ago(days=2, hours=5),
        },
    ]
    for chk in checkouts_seed:
        db.create_checkout(chk)

    # 6. Threaded 2-Way Conversations & Messages (SMS + WhatsApp)
    conv1 = db.get_or_create_conversation(
        phone="+12125550102", customer_name="Jordan Brooks", channel="sms", pending_checkout_id="chk_01"
    )
    db.update_conversation(
        conv1["id"],
        {
            "status": "awaiting_yes",
            "active_discount_code": "SAVE10",
            "pending_product_sku": "KIT-STR-01",
            "ai_draft": "Hey Jordan! Yes, the Solstice Starter Ritual Kit ($79) comes with the rechargeable frother and glass tumbler, and SAVE10 takes 10% off your $101 cart. Reply YES and I'll send your 1-tap checkout link!",
            "unread_count": 1,
        },
    )
    db.add_message(
        conversation_id=conv1["id"],
        subscriber_id="sub_02",
        phone="+12125550102",
        channel="sms",
        adapter="twilio",
        direction="outbound",
        sender_type="flow",
        flow_id="flow_abandoned_cart",
        body="Hey Jordan, your Solstice Goods cart ($101.00) is reserved with 10% off (code SAVE10). Reply YES to buy in 1 tap with your instant checkout link! Reply STOP to opt out.",
        status="dry_run",
        discount_code="SAVE10",
        payload={"dry_run": True, "endpoint": "https://api.twilio.com/2010-04-01/Accounts/AC_DEMO_ACCOUNT_SID/Messages.json", "form": {"To": "+12125550102", "From": "+15550100100"}},
        external_id="SM_DEMO_CHK01A",
        created_at=_iso_ago(hours=1, minutes=30),
    )
    db.add_message(
        conversation_id=conv1["id"],
        subscriber_id="sub_02",
        phone="+12125550102",
        channel="sms",
        adapter="twilio",
        direction="inbound",
        sender_type="shopper",
        body="Does the Starter Ritual Kit include the glass tumbler and frother? And does SAVE10 work on the travel pack too?",
        status="received",
        external_id="SM_IN_9012",
        created_at=_iso_ago(minutes=42),
    )

    conv2 = db.get_or_create_conversation(
        phone="+13125550103", customer_name="Elena Ramirez", channel="whatsapp", pending_checkout_id="chk_05"
    )
    db.update_conversation(
        conv2["id"],
        {
            "status": "converted",
            "active_discount_code": "PAIR15",
            "pending_product_sku": "SLP-MAG-60",
            "ai_draft": "Awesome Elena! Your order is confirmed for 2-day priority dispatch. Text us anytime if you want to swap flavors on your next refill.",
            "unread_count": 0,
        },
    )
    db.add_message(
        conversation_id=conv2["id"],
        subscriber_id="sub_03",
        phone="+13125550103",
        channel="whatsapp",
        adapter="whatsapp_cloud",
        direction="outbound",
        sender_type="flow",
        flow_id="flow_post_purchase",
        body="Thanks for your order, Elena! Want to add our Evening Magnesium Complex ($38) with 15% off (PAIR15) and free shipping? Reply YES for your 1-tap checkout link.",
        status="dry_run",
        discount_code="PAIR15",
        payload={"dry_run": True, "endpoint": "https://graph.facebook.com/v21.0/DEMO_WA_PHONE_ID/messages", "flavor": "meta_cloud_api"},
        external_id="wamid.DEMO_PP01",
        created_at=_iso_ago(hours=6),
    )
    db.add_message(
        conversation_id=conv2["id"],
        subscriber_id="sub_03",
        phone="+13125550103",
        channel="whatsapp",
        adapter="whatsapp_cloud",
        direction="inbound",
        sender_type="shopper",
        body="YES please!",
        status="received",
        external_id="wamid.IN_3301",
        created_at=_iso_ago(hours=5, minutes=45),
    )
    db.add_message(
        conversation_id=conv2["id"],
        subscriber_id="sub_03",
        phone="+13125550103",
        channel="whatsapp",
        adapter="whatsapp_cloud",
        direction="outbound",
        sender_type="ai",
        flow_id="flow_post_purchase",
        body="Done! Tap your 1-tap checkout link (code PAIR15 applied, $32.30 total): https://solsticegoods.example/demo-test-checkout/c4410d7e892a?mode=DEMO_TEST_LINK&total=32.30&discount=PAIR15",
        status="dry_run",
        checkout_url="https://solsticegoods.example/demo-test-checkout/c4410d7e892a?mode=DEMO_TEST_LINK&total=32.30&discount=PAIR15",
        discount_code="PAIR15",
        clicked=True,
        attributed_revenue_usd=32.30,
        payload={"dry_run": True, "provider": "demo_checkout_simulator"},
        external_id="wamid.DEMO_PP02",
        created_at=_iso_ago(hours=5, minutes=44),
    )

    conv3 = db.get_or_create_conversation(
        phone="+16465550105", customer_name="Hannah Patel", channel="whatsapp", pending_checkout_id="chk_02"
    )
    db.update_conversation(
        conv3["id"],
        {
            "status": "open",
            "human_takeover": False,
            "pending_product_sku": "HYD-CIT-30",
            "ai_draft": "Hey Hannah! Meyer Lemon is crisp and lightly tart with zero sugar, while Wild Blackberry is smoother and fruit-forward. Most first-timers grab 1 of each ($88 total, free 2-day shipping). Reply YES and I'll send a 1-tap link!",
            "unread_count": 1,
        },
    )
    db.add_message(
        conversation_id=conv3["id"],
        subscriber_id="sub_05",
        phone="+16465550105",
        channel="whatsapp",
        adapter="whatsapp_cloud",
        direction="inbound",
        sender_type="shopper",
        body="Hey! Trying to decide between Meyer Lemon and Wild Blackberry electrolytes — which flavor is less sweet?",
        status="received",
        external_id="wamid.IN_4410",
        created_at=_iso_ago(minutes=18),
    )

    conv4 = db.get_or_create_conversation(
        phone="+14155550101", customer_name="Maya Linford", channel="sms", pending_checkout_id="chk_03"
    )
    db.update_conversation(
        conv4["id"],
        {
            "status": "converted",
            "human_takeover": True,
            "active_discount_code": "VIP15",
            "ai_draft": "Your 90-Day Athlete Supply Bundle is packed and shipping via Priority Express today, Maya!",
            "unread_count": 0,
        },
    )
    db.add_message(
        conversation_id=conv4["id"],
        subscriber_id="sub_01",
        phone="+14155550101",
        channel="sms",
        adapter="twilio",
        direction="inbound",
        sender_type="shopper",
        body="YES lock in the 90-day VIP bundle for me!",
        status="received",
        external_id="SM_IN_8820",
        created_at=_iso_ago(days=1, hours=2),
    )
    db.add_message(
        conversation_id=conv4["id"],
        subscriber_id="sub_01",
        phone="+14155550101",
        channel="sms",
        adapter="twilio",
        direction="outbound",
        sender_type="agent",
        flow_id="flow_vip_drop",
        body="Reserved! Tap your 1-tap VIP checkout link (VIP15 applied — $125.80): https://solsticegoods.example/demo-test-checkout/a8f12c0911b4?mode=DEMO_TEST_LINK&total=125.80&discount=VIP15",
        status="dry_run",
        checkout_url="https://solsticegoods.example/demo-test-checkout/a8f12c0911b4?mode=DEMO_TEST_LINK&total=125.80&discount=VIP15",
        discount_code="VIP15",
        clicked=True,
        attributed_revenue_usd=125.80,
        payload={"dry_run": True, "endpoint": "https://api.twilio.com/2010-04-01/Accounts/AC_DEMO_ACCOUNT_SID/Messages.json"},
        external_id="SM_DEMO_VIP01",
        created_at=_iso_ago(days=1, hours=1, minutes=59),
    )

    conv5 = db.get_or_create_conversation(
        phone="+447700900107", customer_name="Chloe Thornton", channel="whatsapp"
    )
    db.update_conversation(
        conv5["id"],
        {
            "status": "open",
            "ai_draft": "Hi Chloe! We ship to the UK in 3-5 business days with duties prepaid. Want a 1-tap link for the Variety Travel Pack ($22) or 30-Stick Electrolyte Mix ($44)?",
            "unread_count": 1,
        },
    )
    db.add_message(
        conversation_id=conv5["id"],
        subscriber_id="sub_07",
        phone="+447700900107",
        channel="whatsapp",
        adapter="whatsapp_cloud",
        direction="inbound",
        sender_type="shopper",
        body="Do you ship to London and how fast does it arrive?",
        status="received",
        external_id="wamid.IN_UK01",
        created_at=_iso_ago(hours=3),
    )

    # Compliance guardrail examples in Outbox (1 deferred quiet hours + 1 blocked opt-out)
    db.add_message(
        conversation_id=conv5["id"],
        subscriber_id="sub_07",
        phone="+447700900107",
        channel="whatsapp",
        adapter="whatsapp_cloud",
        direction="outbound",
        sender_type="campaign",
        campaign_id="cmp_wa_bundle",
        body="Hey from Solstice Goods! Our Evening Magnesium + Daily Electrolyte bundle is $12 off through Sunday.",
        status="deferred_quiet_hours",
        compliance_note="Deferred: shopper local time (Europe/London) was 22:15 GMT inside quiet hours (21:00-08:00). Held until 08:00 local.",
        payload={"deferred": True, "timezone": "Europe/London", "quiet_window": "21:00-08:00"},
        created_at=_iso_ago(days=2),
    )
    db.add_message(
        conversation_id=None,
        subscriber_id="sub_13",
        phone="+17185550113",
        channel="sms",
        adapter="twilio",
        direction="outbound",
        sender_type="flow",
        flow_id="flow_winback",
        body="Hey Tessa, running low on Solstice Goods Electrolytes?",
        status="blocked_opt_out",
        compliance_note="Recipient +17185550113 is opted out (STOP recorded). Outbound strictly blocked server-side.",
        payload={"blocked": True, "reason": "opted_out"},
        created_at=_iso_ago(days=1, hours=12),
    )

    # 7. US 10DLC / TCPA Readiness Checklist (informational, not legal advice)
    checklist_items = [
        ("chk_10dlc_brand", "US A2P 10DLC", "Register Business Brand (EIN / Legal Entity)", "Submit legal business name, EIN, website, and vertical with your carrier or The Campaign Registry (TCR) before sending US commercial SMS.", "done"),
        ("chk_10dlc_campaign", "US A2P 10DLC", "Register 10DLC Use-Case Campaign (Marketing + Customer Care)", "Register your mixed/marketing campaign with sample opt-in flow, sample abandoned-cart copy, and HELP/STOP responses.", "in_progress"),
        ("chk_10dlc_number", "US A2P 10DLC", "Link Sender Phone Number(s) to Approved Campaign", "Bind your Twilio or carrier 10-digit long code (or verified toll-free number) to the approved 10DLC campaign to prevent carrier filtering.", "pending"),
        ("chk_tcpa_pewc", "TCPA Consent", "Capture Prior Express Written Consent (PEWC)", "Store explicit opt-in disclosure text, source (checkout checkbox / mobile popup / keyword), and UTC timestamp for every subscriber.", "done"),
        ("chk_tcpa_stop", "TCPA Consent", "Enforce Automatic STOP / HELP / START Keywords", "Process STOP, STOPALL, UNSUBSCRIBE, CANCEL, END, QUIT immediately with confirmation reply and permanent outbound suppression.", "done"),
        ("chk_tcpa_quiet", "Quiet Hours", "Enforce Recipient-Timezone Quiet Hours (9 PM - 8 AM)", "Defer promotional sends outside 8:00 AM - 9:00 PM in the shopper's local timezone (note stricter state windows such as FL/OK/WA).", "done"),
        ("chk_tcpa_cart", "Abandoned Cart", "Abandoned-Cart Disclosure & Cap (1 Text Within 48h)", "Include cart-reminder disclosure in checkout privacy/SMS terms and cap automated cart reminders to avoid repetitive messaging.", "in_progress"),
        ("chk_wa_templates", "WhatsApp Cloud", "Approve Meta Utility & Marketing Message Templates", "Business-initiated WhatsApp messages outside the 24-hour customer service window require pre-approved Meta templates.", "pending"),
        ("chk_link_domain", "Deliverability", "Use Branded Domain for Checkout Links (No Public Shorteners)", "Carriers frequently filter bit.ly / tinyurl links. Use your own storefront domain or Stripe/Shopify checkout URLs.", "done"),
        ("chk_throttle", "Deliverability", "Configure Per-Number & Global Send Rate Caps", "Keep per-recipient hourly caps and global throughput aligned with your carrier's 10DLC trust score.", "done"),
    ]
    for cid, cat, title, desc, st in checklist_items:
        db.upsert_checklist_item(
            {"id": cid, "category": cat, "title": title, "description": desc, "status": st}
        )

    return {
        "subscribers": db.count_subscribers(),
        "flows": db.count_flows(),
        "conversations": db.count_conversations(),
    }


if __name__ == "__main__":
    database = SMSCommerceDB()
    summary = seed_demo_database(database, reset=True)
    print(f"Seeded Open SMS Commerce demo database: {summary}")
