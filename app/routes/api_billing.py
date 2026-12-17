"""Paddle billing: signed webhook, public checkout config, status and customer portal."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlmodel import Session

from app.auth.deps import get_current_user
from app.billing.events import aware, process_event
from app.billing.provider import BillingError
from app.db.models import BillingAccount, User
from app.db.session import get_session
from app.observability import log_event
from app.settings import get_settings

router = APIRouter(prefix="/api/billing", tags=["billing"])
log = logging.getLogger("app.billing")


@router.post("/webhook", include_in_schema=False)
async def webhook(request: Request, session: Session = Depends(get_session)) -> dict:
    raw = await request.body()
    provider = request.app.state.billing
    if not provider.verify_webhook(raw, request.headers.get("paddle-signature")):
        raise HTTPException(status_code=400, detail="Invalid signature")
    try:
        event = json.loads(raw)
        outcome = process_event(session, get_settings(), event)
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail="Malformed event") from None
    # Only the event type and outcome are logged: no ids, emails or amounts.
    log_event(log, "billing_event", event_type=str(event.get("event_type")), outcome=outcome)
    return {"status": outcome}


@router.get("/config")
def config() -> dict:
    """Public values Paddle.js needs. The price ids are not secrets."""
    s = get_settings()
    return {
        "environment": s.paddle_env,
        "client_token": s.paddle_client_token,
        "prices": {
            "monthly": s.paddle_price_monthly,
            "yearly": s.paddle_price_yearly,
            "pass": s.paddle_price_pass,
        },
    }


@router.get("/status")
def status(user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    account = session.get(BillingAccount, user.id)
    paid_until = aware(account.paid_until) if account else None
    return {
        "user_id": str(user.id),  # goes into Paddle checkout custom data so the webhook finds us
        "plan": user.plan,
        "kind": account.kind if account else None,
        "status": account.status if account else None,
        "paid_until": paid_until.isoformat() if paid_until else None,
        "can_manage": bool(account and account.paddle_customer_id),
    }


@router.post("/portal")
def portal(
    request: Request,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict:
    """A temporary link to Paddle's hosted portal, only ever for the caller's own customer."""
    account = session.get(BillingAccount, user.id)
    if account is None or not account.paddle_customer_id:
        raise HTTPException(status_code=404, detail="No purchase found for this account")
    subs = [account.paddle_subscription_id] if account.paddle_subscription_id else []
    try:
        url = request.app.state.billing.create_portal_session(account.paddle_customer_id, subs)
    except BillingError:
        raise HTTPException(status_code=502, detail="Billing portal unavailable") from None
    return {"url": url}
