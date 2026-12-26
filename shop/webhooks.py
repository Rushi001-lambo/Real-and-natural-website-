import hashlib
import hmac
import json
import logging

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import payments
from .models import Order

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def razorpay_webhook(request):
    secret = settings.RAZORPAY_WEBHOOK_SECRET
    if not secret:
        logger.error("Razorpay webhook received but RAZORPAY_WEBHOOK_SECRET is not configured.")
        return HttpResponse(status=503)

    signature = request.headers.get("X-Razorpay-Signature", "")
    expected_signature = hmac.new(
        secret.encode("utf-8"), request.body, hashlib.sha256
    ).hexdigest()
    if not signature or not hmac.compare_digest(expected_signature, signature):
        return HttpResponseBadRequest("Invalid Razorpay signature.")

    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return HttpResponseBadRequest("Invalid JSON payload.")

    if not isinstance(payload, dict):
        return HttpResponseBadRequest("Invalid webhook payload.")
    if payload.get("event") != "payment.captured":
        return HttpResponse(status=200)

    try:
        payment = payload["payload"]["payment"]["entity"]
        order_id = payment["order_id"]
        payment_id = payment["id"]
        amount = payment["amount"]
        currency = payment["currency"]
        status = payment["status"]
    except (KeyError, TypeError):
        return HttpResponseBadRequest("Invalid payment payload.")

    if (
        not isinstance(order_id, str)
        or not isinstance(payment_id, str)
        or type(amount) is not int
        or currency != "INR"
        or status != "captured"
    ):
        return HttpResponseBadRequest("Invalid captured payment.")

    try:
        with transaction.atomic():
            order = Order.objects.select_for_update().get(razorpay_order_id=order_id)
            if amount != int(order.total * 100):
                return HttpResponseBadRequest("Payment amount does not match the order.")
            if order.paid:
                return HttpResponse(status=200)

            if not payments.mark_paid(order, payment_id):
                logger.warning(
                    "Captured payment for order %s but some products have insufficient stock.",
                    order.pk,
                )
    except Order.DoesNotExist:
        return HttpResponse(status=404)

    return HttpResponse(status=200)
