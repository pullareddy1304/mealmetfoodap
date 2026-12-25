"""
Razorpay Test Mode helper using Python standard library (zero extra dependencies).

- When RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET are set in environment variables,
  this calls the real Razorpay Orders REST API and verifies signatures with HMAC-SHA256.
- When keys are not configured and DEBUG=True, it runs in safe interactive Test Mode Simulation
  so beginners can test the entire online payment flow end-to-end immediately.
- Never stores card numbers, CVVs, or payment credentials.
"""

import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.request
import uuid
from decimal import Decimal

from django.conf import settings


def is_razorpay_configured() -> bool:
    key_id = getattr(settings, 'RAZORPAY_KEY_ID', '').strip()
    key_secret = getattr(settings, 'RAZORPAY_KEY_SECRET', '').strip()
    return bool(key_id and key_secret and not key_id.startswith('rzp_test_placeholder'))


def create_razorpay_order(amount_inr: Decimal, receipt: str):
    """
    Creates a Razorpay order in paise.
    Returns dict: {'id': ..., 'amount': paise, 'currency': 'INR', 'is_simulated': bool, 'key_id': ...}
    """
    amount_paise = int((Decimal(amount_inr) * Decimal('100')).quantize(Decimal('1')))
    currency = getattr(settings, 'RAZORPAY_CURRENCY', 'INR')

    if not is_razorpay_configured():
        return {
            'id': f'order_test_{uuid.uuid4().hex[:14]}',
            'amount': amount_paise,
            'currency': currency,
            'is_simulated': True,
            'key_id': 'rzp_test_mealmet_demo',
        }

    key_id = settings.RAZORPAY_KEY_ID.strip()
    key_secret = settings.RAZORPAY_KEY_SECRET.strip()
    auth_bytes = f'{key_id}:{key_secret}'.encode('utf-8')
    auth_header = base64.b64encode(auth_bytes).decode('ascii')

    payload = json.dumps({
        'amount': amount_paise,
        'currency': currency,
        'receipt': receipt[:40],
        'payment_capture': 1,
    }).encode('utf-8')

    req = urllib.request.Request(
        url='https://api.razorpay.com/v1/orders',
        data=payload,
        method='POST',
        headers={
            'Authorization': f'Basic {auth_header}',
            'Content-Type': 'application/json',
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            return {
                'id': data['id'],
                'amount': data['amount'],
                'currency': data.get('currency', currency),
                'is_simulated': False,
                'key_id': key_id,
            }
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, json.JSONDecodeError) as exc:
        raise RuntimeError(f'Could not create Razorpay test order: {exc}') from exc


def verify_razorpay_signature(razorpay_order_id: str, razorpay_payment_id: str, razorpay_signature: str) -> bool:
    """
    Strictly verifies Razorpay payment signature using HMAC-SHA256 and constant-time compare.
    """
    if not (razorpay_order_id and razorpay_payment_id and razorpay_signature):
        return False

    secret = getattr(settings, 'RAZORPAY_KEY_SECRET', '').strip()
    if not secret:
        return False

    message = f'{razorpay_order_id}|{razorpay_payment_id}'.encode('utf-8')
    expected_signature = hmac.new(
        secret.encode('utf-8'),
        message,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(expected_signature, razorpay_signature)
