"""Server-side SMS/WhatsApp compliance guardrails, GSM-7/UCS-2 counting, quiet hours, and keyword interception."""

from __future__ import annotations

import math
import re
from datetime import datetime, time, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.config import (
    get_brand_name,
    get_brand_store_url,
    get_default_timezone,
    get_quiet_hours,
    get_rate_limit_global_per_minute,
    get_rate_limit_per_number_per_hour,
)

# Standard GSM-7 basic character set (3GPP TS 23.038)
_GSM7_BASIC = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ !\"#¤%&'()*+,-./"
    "0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿"
    "abcdefghijklmnopqrstuvwxyzäöñüà"
)
# GSM-7 extension table characters (count as 2 septets each)
_GSM7_EXTENDED = set("|^{}[]~\\€\f")

OPT_OUT_KEYWORDS = {"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT"}
HELP_KEYWORDS = {"HELP", "INFO"}
RESUBSCRIBE_KEYWORDS = {"START", "UNSTOP"}

_PHONE_CLEAN_RE = re.compile(r"[^\d+]")


def normalize_phone(phone: str) -> str:
    cleaned = _PHONE_CLEAN_RE.sub("", (phone or "").strip())
    if not cleaned:
        return ""
    if not cleaned.startswith("+"):
        if len(cleaned) == 10:
            cleaned = f"+1{cleaned}"
        else:
            cleaned = f"+{cleaned}"
    return cleaned


def calculate_sms_segments(text: str) -> dict[str, Any]:
    """Compute GSM-7 vs UCS-2 encoding, character/septet count, and SMS segment count."""
    body = text or ""
    if not body:
        return {
            "encoding": "GSM-7",
            "char_count": 0,
            "septet_count": 0,
            "segment_count": 0,
            "max_single_segment": 160,
            "max_concat_segment": 153,
            "remaining_in_segment": 160,
            "non_gsm_chars": [],
        }

    non_gsm: list[str] = []
    septets = 0
    for ch in body:
        if ch in _GSM7_BASIC:
            septets += 1
        elif ch in _GSM7_EXTENDED:
            septets += 2
        else:
            non_gsm.append(ch)

    if not non_gsm:
        single_limit = 160
        concat_limit = 153
        if septets <= single_limit:
            segments = 1
            remaining = single_limit - septets
        else:
            segments = math.ceil(septets / concat_limit)
            remaining = segments * concat_limit - septets
        return {
            "encoding": "GSM-7",
            "char_count": len(body),
            "septet_count": septets,
            "segment_count": segments,
            "max_single_segment": single_limit,
            "max_concat_segment": concat_limit,
            "remaining_in_segment": remaining,
            "non_gsm_chars": [],
        }

    # UCS-2 (UTF-16 code units; surrogate pairs like emoji count as 2)
    ucs2_units = len(body.encode("utf-16-be")) // 2
    single_limit = 70
    concat_limit = 67
    if ucs2_units <= single_limit:
        segments = 1
        remaining = single_limit - ucs2_units
    else:
        segments = math.ceil(ucs2_units / concat_limit)
        remaining = segments * concat_limit - ucs2_units

    unique_non_gsm = list(dict.fromkeys(non_gsm))[:12]
    return {
        "encoding": "UCS-2",
        "char_count": ucs2_units,
        "septet_count": ucs2_units,
        "segment_count": segments,
        "max_single_segment": single_limit,
        "max_concat_segment": concat_limit,
        "remaining_in_segment": remaining,
        "non_gsm_chars": unique_non_gsm,
    }


def detect_compliance_keyword(body: str) -> dict[str, Any] | None:
    """Detect STOP/STOPALL/UNSUBSCRIBE/CANCEL/END/QUIT, HELP/INFO, and START/UNSTOP."""
    normalized = (body or "").strip().upper()
    # Strip trailing punctuation like "STOP!" or "HELP."
    token = re.sub(r"[.!?,;:]+$", "", normalized).strip()
    brand = get_brand_name()
    store_url = get_brand_store_url()

    if token in OPT_OUT_KEYWORDS:
        return {
            "action": "opt_out",
            "keyword": token,
            "reply": (
                f"You have been unsubscribed from {brand} messages and will receive no further texts. "
                "Reply START to resubscribe."
            ),
        }
    if token in HELP_KEYWORDS:
        return {
            "action": "help",
            "keyword": token,
            "reply": (
                f"{brand} SMS Support: Visit {store_url} or reply with your question for an agent. "
                "Msg & data rates may apply. Reply STOP to opt out."
            ),
        }
    if token in RESUBSCRIBE_KEYWORDS:
        return {
            "action": "resubscribe",
            "keyword": token,
            "reply": (
                f"Welcome back to {brand}! You are opted back in to SMS & WhatsApp alerts. "
                "Reply HELP for help or STOP to opt out anytime."
            ),
        }
    return None


def _parse_hhmm(hhmm: str) -> time:
    parts = hhmm.split(":")
    return time(hour=int(parts[0]), minute=int(parts[1]))


def check_quiet_hours(
    shopper_timezone: str | None,
    *,
    now_utc: datetime | None = None,
    quiet_start: str | None = None,
    quiet_end: str | None = None,
) -> dict[str, Any]:
    """Check whether current time in shopper's timezone falls inside quiet hours."""
    q_start_str, q_end_str = get_quiet_hours()
    start_str = quiet_start or q_start_str
    end_str = quiet_end or q_end_str

    tz_name = (shopper_timezone or "").strip() or get_default_timezone()
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        tz_name = get_default_timezone()
        tz = ZoneInfo(tz_name)

    ref_utc = now_utc or datetime.now(timezone.utc)
    if ref_utc.tzinfo is None:
        ref_utc = ref_utc.replace(tzinfo=timezone.utc)
    local_dt = ref_utc.astimezone(tz)
    local_t = local_dt.time()

    start_t = _parse_hhmm(start_str)
    end_t = _parse_hhmm(end_str)

    if start_t == end_t:
        in_quiet = False
    elif start_t < end_t:
        in_quiet = start_t <= local_t < end_t
    else:
        # Overnight range, e.g., 21:00 -> 08:00
        in_quiet = local_t >= start_t or local_t < end_t

    next_allowed_iso: str | None = None
    if in_quiet:
        next_date = local_dt.date()
        if start_t > end_t and local_t >= start_t:
            next_date = next_date + timedelta(days=1)
        resume_local = datetime.combine(next_date, end_t, tzinfo=tz)
        next_allowed_iso = resume_local.astimezone(timezone.utc).replace(microsecond=0).isoformat()

    return {
        "in_quiet_hours": in_quiet,
        "timezone": tz_name,
        "local_time": local_dt.strftime("%Y-%m-%d %H:%M %Z"),
        "quiet_window": f"{start_str}-{end_str}",
        "next_allowed_utc": next_allowed_iso,
    }


def evaluate_outbound_guardrails(
    db: Any,
    *,
    phone: str,
    is_compliance_reply: bool = False,
    ignore_quiet_hours: bool = False,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Server-side compliance check executed before EVERY outbound message."""
    norm_phone = normalize_phone(phone)
    sub = db.get_subscriber_by_phone(norm_phone)

    if is_compliance_reply:
        return {
            "allowed": True,
            "status": "allowed",
            "reason": "Mandatory compliance confirmation reply (STOP/HELP/START).",
            "subscriber": sub,
            "quiet_check": None,
        }

    # 1. Opt-out / consent ledger enforcement
    if sub and sub.get("status") == "opted_out":
        return {
            "allowed": False,
            "status": "blocked_opt_out",
            "reason": f"Recipient {norm_phone} is opted out ({sub.get('opted_out_at') or 'STOP recorded'}). Outbound blocked.",
            "subscriber": sub,
            "quiet_check": None,
        }

    # 2. Quiet hours by shopper timezone
    shopper_tz = sub.get("timezone") if sub else get_default_timezone()
    quiet = check_quiet_hours(shopper_tz, now_utc=now_utc)
    if quiet["in_quiet_hours"] and not ignore_quiet_hours:
        return {
            "allowed": False,
            "status": "deferred_quiet_hours",
            "reason": (
                f"Deferred: shopper local time is {quiet['local_time']} inside quiet hours "
                f"({quiet['quiet_window']}). Queued until {quiet['next_allowed_utc']}."
            ),
            "subscriber": sub,
            "quiet_check": quiet,
        }

    # 3. Per-number hourly throttle & global per-minute throttle
    per_num_cap = get_rate_limit_per_number_per_hour()
    global_cap = get_rate_limit_global_per_minute()
    counts = db.get_recent_outbound_counts(norm_phone)
    if counts["per_number_last_hour"] >= per_num_cap:
        return {
            "allowed": False,
            "status": "blocked_rate_limit",
            "reason": (
                f"Rate limit exceeded for {norm_phone}: {counts['per_number_last_hour']}/{per_num_cap} "
                "outbound messages in the last hour."
            ),
            "subscriber": sub,
            "quiet_check": quiet,
        }
    if counts["global_last_minute"] >= global_cap:
        return {
            "allowed": False,
            "status": "blocked_rate_limit",
            "reason": (
                f"Global send throttle reached: {counts['global_last_minute']}/{global_cap} "
                "outbound messages in the last minute."
            ),
            "subscriber": sub,
            "quiet_check": quiet,
        }

    return {
        "allowed": True,
        "status": "allowed",
        "reason": "Passed opt-in, quiet-hours, and rate-throttle checks.",
        "subscriber": sub,
        "quiet_check": quiet,
    }
