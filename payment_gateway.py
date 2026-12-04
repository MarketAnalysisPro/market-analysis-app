"""
Cashfree Payment Gateway integration for Market Analysis App.

Uses Cashfree PG REST API (2023-08-01).
Keys are read from environment variables or Streamlit secrets (never hard-coded):
  - CASHFREE_ENV / CASHFREE_MODE: 'SANDBOX' (or 'TEST') | 'PRODUCTION' (or 'PROD' / 'LIVE')
  - CASHFREE_APP_ID / CASHFREE_SECRET_KEY (or CASHFREE_TEST_APP_ID / CASHFREE_TEST_SECRET_KEY,
    CASHFREE_LIVE_APP_ID / CASHFREE_LIVE_SECRET_KEY)

A VIP subscription is activated only after server-side verification with Cashfree
confirms order_status == 'PAID' and a SUCCESS payment matching the plan amount.
"""

import logging
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import requests
from dotenv import load_dotenv

import auth
from database import get_connection, initialize_database, log_activity, log_security_event


logger = logging.getLogger("marketapp.payments")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

CASHFREE_API_VERSION = "2023-08-01"
CASHFREE_SANDBOX_URL = "https://sandbox.cashfree.com/pg"
CASHFREE_PROD_URL = "https://api.cashfree.com/pg"
DEFAULT_RETURN_BASE = "https://market-analysis-app-nyxvj6aduetktpbppjdjg5.streamlit.app/"

PLAN_NAME = "1 Week VIP Pass"
PLAN_PRICE_RUPEES = 2
PLAN_PRICE_PAISE = 200
PLAN_DURATION_DAYS = 7
CURRENCY = "INR"
DEFAULT_PLAN_ID = "week_1"

SUBSCRIPTION_PLANS = {
    "week_1": {
        "id": "week_1",
        "name": "1 Week VIP Pass",
        "amount": 2,
        "amount_paise": 200,
        "duration_days": 7,
        "original_price": 49,
        "currency": "INR",
    },
    "week_2": {
        "id": "week_2",
        "name": "2 Weeks VIP Pass",
        "amount": 10,
        "amount_paise": 1000,
        "duration_days": 14,
        "original_price": 99,
        "currency": "INR",
    },
    "month_1": {
        "id": "month_1",
        "name": "1 Month VIP Pass",
        "amount": 50,
        "amount_paise": 5000,
        "duration_days": 30,
        "original_price": 199,
        "currency": "INR",
    },
    "year_1": {
        "id": "year_1",
        "name": "1 Year VIP Pass",
        "amount": 500,
        "amount_paise": 50000,
        "duration_days": 365,
        "original_price": 1999,
        "currency": "INR",
    },
}


def get_all_plans():
    return list(SUBSCRIPTION_PLANS.values())


def _read_setting(key):
    """Read a secret from the environment first, then Streamlit secrets."""
    value = (os.getenv(key) or "").strip()
    if value:
        return value
    try:
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        return ""
    return ""


def get_gateway_config():
    """Resolve the effective Cashfree mode and credentials without exposing secrets."""
    raw_env = (
        _read_setting("CASHFREE_ENV")
        or _read_setting("CASHFREE_MODE")
        or "sandbox"
    ).strip().lower()
    is_prod = raw_env in {"prod", "production", "live"}

    generic_app_id = _read_setting("CASHFREE_APP_ID")
    generic_secret = _read_setting("CASHFREE_SECRET_KEY")

    if is_prod:
        app_id = _read_setting("CASHFREE_LIVE_APP_ID") or generic_app_id
        secret_key = _read_setting("CASHFREE_LIVE_SECRET_KEY") or generic_secret
        return {
            "mode": "live",
            "cf_mode": "production",
            "base_url": CASHFREE_PROD_URL,
            "live_blocked": False,
            "app_id": app_id,
            "secret_key": secret_key,
            "configured": bool(app_id and secret_key),
        }

    app_id = _read_setting("CASHFREE_TEST_APP_ID") or generic_app_id
    secret_key = _read_setting("CASHFREE_TEST_SECRET_KEY") or generic_secret
    return {
        "mode": "test",
        "cf_mode": "sandbox",
        "base_url": CASHFREE_SANDBOX_URL,
        "live_blocked": False,
        "app_id": app_id,
        "secret_key": secret_key,
        "configured": bool(app_id and secret_key),
    }


def get_single_plan(plan_id=DEFAULT_PLAN_ID):
    return dict(SUBSCRIPTION_PLANS.get(plan_id, SUBSCRIPTION_PLANS[DEFAULT_PLAN_ID]))


def is_live_mode() -> bool:
    return get_gateway_config()["mode"] == "live"


def _cf_headers(config):
    if not config["configured"]:
        raise RuntimeError(
            "Cashfree credentials are missing. Set CASHFREE_APP_ID and "
            "CASHFREE_SECRET_KEY in Streamlit Secrets."
        )
    return {
        "accept": "application/json",
        "content-type": "application/json",
        "x-api-version": CASHFREE_API_VERSION,
        "x-client-id": config["app_id"],
        "x-client-secret": config["secret_key"],
    }


def _safe_log_activity(username, action, details):
    try:
        log_activity(username, action, details)
    except Exception:
        pass


def _safe_log_security_event(username, event_type, details):
    try:
        log_security_event(username, event_type, details)
    except Exception:
        pass


def ensure_user_in_database(connection, username: str) -> dict:
    """Validate an existing active account and return its details."""
    clean_username = str(username or "").strip()
    if not clean_username:
        raise ValueError("Please sign in before starting checkout.")
    user_row = connection.execute(
        """
        SELECT username, email, mobile, active
        FROM users
        WHERE LOWER(TRIM(username)) = LOWER(TRIM(?))
        """,
        (clean_username,),
    ).fetchone()
    if not user_row:
        raise ValueError("Account not found. Please register or sign in again.")
    if int(user_row["active"] or 0) != 1:
        raise ValueError("This account is disabled. Contact the administrator.")
    return {
        "username": user_row["username"],
        "email": (user_row["email"] or "").strip() or f"{user_row['username']}@marketapp.local",
        "mobile": (user_row["mobile"] or "").strip(),
    }


def _sanitize_phone(mobile: str) -> str:
    digits = re.sub(r"\D", "", str(mobile or ""))
    if len(digits) >= 10:
        return digits[-10:]
    return "9999999999"


def _sanitize_customer_id(username: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", str(username or "user")).strip("_")
    return (cleaned or "user")[:48]


def _public_error(error):
    if isinstance(error, (ValueError, RuntimeError)):
        return str(error)
    logger.exception("Payment gateway error")
    return f"Payment error ({type(error).__name__}): {str(error)[:160]}"


def create_checkout_order(username: str, plan_id: str = DEFAULT_PLAN_ID, amount_rupees=None, extend: bool = False) -> dict:
    """Create a Cashfree order. The server chooses the amount from the saved plan."""
    connection = None
    try:
        plan = get_single_plan(plan_id)
        if amount_rupees is not None:
            supplied = Decimal(str(amount_rupees)).quantize(Decimal("0.01"))
            if supplied != Decimal(str(plan["amount"])).quantize(Decimal("0.01")):
                raise ValueError("The requested amount does not match the plan price.")

        config = get_gateway_config()
        headers = _cf_headers(config)
        connection = get_connection()
        user_info = ensure_user_in_database(connection, username)
        active_username = user_info["username"]

        connection.execute(
            """
            UPDATE payments
            SET payment_status = 'cancelled',
                failure_reason = 'Replaced by a newer checkout order',
                provider_status = 'cancelled'
            WHERE LOWER(TRIM(username)) = LOWER(TRIM(?))
              AND payment_status = 'pending'
            """,
            (active_username,),
        )

        order_id = f"cf_{config['mode']}_{uuid.uuid4().hex[:18]}"
        return_base = _read_setting("APP_BASE_URL") or DEFAULT_RETURN_BASE
        sep = "&" if "?" in return_base else "?"
        extend_flag = "&cf_extend=1" if extend else ""
        return_url = f"{return_base}{sep}cf_order_id={{order_id}}{extend_flag}"

        payload = {
            "order_id": order_id,
            "order_amount": float(plan["amount"]),
            "order_currency": plan["currency"],
            "customer_details": {
                "customer_id": _sanitize_customer_id(active_username),
                "customer_email": user_info["email"],
                "customer_phone": _sanitize_phone(user_info["mobile"]),
            },
            "order_meta": {
                "return_url": return_url,
            },
            "order_note": f"{plan['name']} ({plan['id']})",
        }

        resp = requests.post(
            f"{config['base_url']}/orders",
            json=payload,
            headers=headers,
            timeout=15,
        )
        data = resp.json() if resp.content else {}
        if not resp.ok:
            msg = data.get("message") or resp.text or f"HTTP {resp.status_code}"
            raise RuntimeError(f"Cashfree order creation failed: {msg}")

        payment_session_id = str(data.get("payment_session_id") or "").strip()
        cf_order_id = str(data.get("order_id") or order_id).strip()
        if not payment_session_id:
            raise RuntimeError("Cashfree did not return a valid payment_session_id.")

        cursor = connection.execute(
            """
            INSERT INTO payments (
                username, payment_status, amount, cashfree_order_id,
                plan_name, plan_id, currency, live_mode, provider_status
            ) VALUES (?, 'pending', ?, ?, ?, ?, ?, ?, 'ACTIVE')
            """,
            (
                active_username,
                str(plan["amount"]),
                cf_order_id,
                plan["name"],
                plan["id"],
                plan["currency"],
                1 if config["mode"] == "live" else 0,
            ),
        )
        payment_record_id = cursor.lastrowid
        connection.commit()

        _safe_log_activity(
            active_username,
            "PAYMENT_ORDER_CREATED",
            f"Cashfree {config['mode']} order {cf_order_id} created for {plan['name']}.",
        )
        return {
            "success": True,
            "order_id": cf_order_id,
            "payment_session_id": payment_session_id,
            "amount": int(plan["amount_paise"]),
            "amount_rupees": str(plan["amount"]),
            "currency": plan["currency"],
            "plan_name": plan["name"],
            "plan_id": plan["id"],
            "duration_days": plan["duration_days"],
            "payment_record_id": payment_record_id,
            "mode": config["mode"],
            "cf_mode": config["cf_mode"],
            "live_blocked": False,
        }
    except Exception as error:
        if connection:
            connection.rollback()
        logger.warning("create_checkout_order failed: %s", type(error).__name__)
        return {"success": False, "message": _public_error(error)}
    finally:
        if connection:
            connection.close()


def verify_checkout_payment(
    username: str,
    order_id: str,
    payment_id: str = "",
    signature: str = "",
    plan_id: str = DEFAULT_PLAN_ID,
    extend: bool = False,
) -> dict:
    """Verify payment server-side via Cashfree PG Orders API. VIP starts only after PAID."""
    connection = None
    try:
        clean_username = str(username or "").strip()
        clean_order_id = str(order_id or "").strip()
        if not clean_username or not clean_order_id:
            raise ValueError("Username and order ID are required for verification.")

        initialize_database()
        connection = get_connection()
        user_info = ensure_user_in_database(connection, clean_username)
        canonical = user_info["username"]

        payment_record = connection.execute(
            """
            SELECT * FROM payments
            WHERE LOWER(TRIM(username)) = LOWER(TRIM(?))
              AND cashfree_order_id = ?
            ORDER BY id DESC LIMIT 1
            """,
            (canonical, clean_order_id),
        ).fetchone()
        if not payment_record:
            raise ValueError("Payment order record not found for this account.")

        if payment_record["payment_status"] == "success":
            return {"success": True, "message": "This payment is already verified and active."}

        resolved_plan_id = payment_record["plan_id"] or plan_id or DEFAULT_PLAN_ID
        plan = get_single_plan(resolved_plan_id)

        config = get_gateway_config()
        headers = _cf_headers(config)

        order_resp = requests.get(
            f"{config['base_url']}/orders/{clean_order_id}",
            headers=headers,
            timeout=15,
        )
        order_data = order_resp.json() if order_resp.content else {}
        if not order_resp.ok:
            msg = order_data.get("message") or f"HTTP {order_resp.status_code}"
            raise RuntimeError(f"Unable to fetch order status from Cashfree: {msg}")

        order_status = str(order_data.get("order_status") or "").upper()
        order_amount = Decimal(str(order_data.get("order_amount") or "0")).quantize(Decimal("0.01"))
        expected_amount = Decimal(str(plan["amount"])).quantize(Decimal("0.01"))
        order_currency = str(order_data.get("order_currency") or "").upper()

        if order_amount != expected_amount or order_currency != "INR":
            raise ValueError("Order amount or currency does not match the plan price.")

        if order_status == "ACTIVE":
            return {
                "success": False,
                "pending": True,
                "message": "Payment is not completed yet. Complete the Cashfree payment and click Verify.",
            }

        if order_status != "PAID":
            mark_checkout_payment_failed(
                canonical,
                clean_order_id,
                reason=f"Cashfree order status: {order_status}",
            )
            return {
                "success": False,
                "message": f"Payment was not completed (Status: {order_status}).",
            }

        # Fetch payment details to record cf_payment_id
        cf_payment_id = str(payment_id or "").strip()
        try:
            pay_resp = requests.get(
                f"{config['base_url']}/orders/{clean_order_id}/payments",
                headers=headers,
                timeout=15,
            )
            if pay_resp.ok:
                pay_list = pay_resp.json() or []
                success_item = next(
                    (p for p in pay_list if str(p.get("payment_status") or "").upper() == "SUCCESS"),
                    None,
                )
                if success_item and success_item.get("cf_payment_id"):
                    cf_payment_id = str(success_item["cf_payment_id"])
        except Exception:
            pass

        if not cf_payment_id:
            cf_payment_id = clean_order_id

        now_utc = datetime.now(timezone.utc)
        start_time_iso = now_utc.strftime("%Y-%m-%d %H:%M:%S")
        duration_days = int(plan["duration_days"])
        plan_name = plan["name"]

        _base_time = now_utc
        if extend:
            try:
                _cur_exp_row = connection.execute(
                    "SELECT subscription_expires_at FROM users WHERE LOWER(TRIM(username)) = LOWER(TRIM(?))",
                    (canonical,),
                ).fetchone()
                if _cur_exp_row and _cur_exp_row["subscription_expires_at"]:
                    _cur_exp = datetime.strptime(
                        _cur_exp_row["subscription_expires_at"], "%Y-%m-%d %H:%M:%S"
                    ).replace(tzinfo=timezone.utc)
                    if _cur_exp > now_utc:
                        _base_time = _cur_exp
            except Exception:
                pass
        expiry_time_iso = (_base_time + timedelta(days=duration_days)).strftime("%Y-%m-%d %H:%M:%S")

        connection.execute(
            """
            INSERT OR IGNORE INTO payment_attempts (
                payment_id, cashfree_payment_id, status, updated_at
            ) VALUES (?, ?, 'captured', ?)
            """,
            (payment_record["id"], cf_payment_id, start_time_iso),
        )
        payment_update = connection.execute(
            """
            UPDATE payments
            SET payment_status = 'success',
                transaction_id = ?,
                cashfree_payment_id = ?,
                verified_at = ?,
                provider_status = 'PAID',
                failure_reason = NULL
            WHERE id = ? AND payment_status = 'pending'
            """,
            (cf_payment_id, cf_payment_id, start_time_iso, payment_record["id"]),
        )
        if payment_update.rowcount != 1:
            raise ValueError("Payment record could not be safely updated.")

        user_update = connection.execute(
            """
            UPDATE users
            SET subscription = 1,
                subscription_plan = ?,
                subscription_start = ?,
                subscription_expires_at = ?
            WHERE LOWER(TRIM(username)) = LOWER(TRIM(?))
              AND active = 1
            """,
            (plan_name, start_time_iso, expiry_time_iso, canonical),
        )
        if user_update.rowcount != 1:
            raise ValueError("Active account could not be updated.")
        connection.commit()

        if canonical in getattr(auth, "USER_DATA", {}):
            auth.USER_DATA[canonical]["subscription"] = True
            auth.USER_DATA[canonical]["subscription_plan"] = plan_name
            auth.USER_DATA[canonical]["subscription_start"] = start_time_iso
            auth.USER_DATA[canonical]["subscription_expires_at"] = expiry_time_iso

        _safe_log_activity(
            canonical,
            "SUBSCRIPTION_ACTIVATED",
            f"Verified Cashfree {config['mode']} payment ({cf_payment_id}). Access expires at {expiry_time_iso} UTC.",
        )
        _safe_log_security_event(
            canonical,
            "PAYMENT_VERIFIED_SUCCESS",
            f"Cashfree order {clean_order_id} verified as PAID.",
        )
        try:
            from finance import notify
            notify(
                canonical,
                "VIP access activated",
                f"{plan_name} is active until {expiry_time_iso} UTC after a verified Cashfree payment.",
                "payment",
            )
        except Exception:
            pass

        return {
            "success": True,
            "message": f"Payment verified! {plan_name} is active until {expiry_time_iso[:10]} UTC.",
            "start_time": start_time_iso,
            "expiry_time": expiry_time_iso,
        }
    except Exception as error:
        if connection:
            connection.rollback()
        return {"success": False, "message": _public_error(error)}
    finally:
        if connection:
            connection.close()


def _set_open_order_status(username, order_id, status, payment_id, reason):
    if status not in {"failed", "cancelled", "pending"}:
        raise ValueError("Unsupported payment status.")
    username = str(username or "").strip()
    order_id = str(order_id or "").strip()
    payment_id = str(payment_id or "").strip() or None
    if not username or not order_id:
        raise ValueError("Username and order ID are required.")
    initialize_database()
    connection = get_connection()
    try:
        record = connection.execute(
            """
            SELECT id, payment_status
            FROM payments
            WHERE LOWER(TRIM(username)) = LOWER(TRIM(?))
              AND cashfree_order_id = ?
            """,
            (username, order_id),
        ).fetchone()
        if not record:
            raise ValueError("Payment order not found.")
        if record["payment_status"] == "success":
            raise ValueError("A successful payment cannot change to this status.")
        if record["payment_status"] == status:
            return {"success": True, "message": f"Payment is already marked {status}."}
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        attempt_status = "failed" if status in {"failed", "cancelled"} else "pending"
        connection.execute(
            """
            INSERT OR IGNORE INTO payment_attempts (
                payment_id, cashfree_payment_id, status, failure_reason, updated_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (record["id"], payment_id, attempt_status, reason[:300], stamp),
        )
        cursor = connection.execute(
            """
            UPDATE payments
            SET payment_status = ?,
                cashfree_payment_id = COALESCE(?, cashfree_payment_id),
                failure_reason = ?,
                provider_status = ?
            WHERE id = ? AND payment_status = 'pending'
            """,
            (status, payment_id, reason[:300], status, record["id"]),
        )
        if cursor.rowcount != 1 and record["payment_status"] == "pending":
            raise ValueError("Payment status could not be updated.")
        connection.commit()
        _safe_log_activity(username, "PAYMENT_STATUS_UPDATED", f"Order {order_id} set to {status}.")
        return {"success": True, "message": f"Payment marked {status}. VIP access was not activated."}
    except Exception as error:
        connection.rollback()
        return {"success": False, "message": _public_error(error)}
    finally:
        connection.close()


def mark_checkout_payment_failed(username, order_id, payment_id="", reason="Checkout did not complete"):
    """Record a failed payment. This never activates VIP."""
    return _set_open_order_status(username, order_id, "failed", payment_id, reason or "Checkout failed")


def mark_checkout_payment_cancelled(username, order_id, payment_id="", reason="Checkout was cancelled"):
    """Record a cancelled checkout. This never activates VIP."""
    return _set_open_order_status(username, order_id, "cancelled", payment_id, reason or "Checkout cancelled")


def mark_checkout_payment_pending(username, order_id, payment_id="", reason="Payment is still pending"):
    """Keep an order pending when the provider has not captured it."""
    username = str(username or "").strip()
    order_id = str(order_id or "").strip()
    if not username or not order_id:
        return {"success": False, "message": "Username and order ID are required."}
    initialize_database()
    connection = get_connection()
    try:
        record = connection.execute(
            """
            SELECT payment_status FROM payments
            WHERE LOWER(TRIM(username)) = LOWER(TRIM(?)) AND cashfree_order_id = ?
            """,
            (username, order_id),
        ).fetchone()
        if not record:
            return {"success": False, "message": "Payment order not found."}
        if record["payment_status"] == "success":
            return {"success": True, "message": "This payment is already verified."}
        connection.execute(
            """
            UPDATE payments
            SET provider_status = 'pending', failure_reason = ?
            WHERE LOWER(TRIM(username)) = LOWER(TRIM(?))
              AND cashfree_order_id = ?
              AND payment_status = 'pending'
            """,
            (reason[:300], username, order_id),
        )
        connection.commit()
        return {"success": True, "message": "Payment is pending. VIP access stays inactive until verification."}
    finally:
        connection.close()
