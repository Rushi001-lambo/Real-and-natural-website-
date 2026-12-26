import razorpay
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F

from .models import Product


def is_configured():
    return bool(settings.RAZORPAY_KEY_ID.strip() and settings.RAZORPAY_KEY_SECRET.strip())


def client():
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def create_order(amount, receipt):
    return client().order.create({
        "amount": amount,
        "currency": "INR",
        "receipt": str(receipt),
    })


def verify_payment_signature(data):
    return client().utility.verify_payment_signature(data)


def mark_paid(order, payment_id):
    if order.paid:
        return True

    order.paid = True
    order.razorpay_payment_id = payment_id
    order.save(update_fields=["paid", "razorpay_payment_id"])

    in_stock = True
    for item in order.items.all():
        updated = Product.objects.filter(
            pk=item.product_id, stock__gte=item.quantity
        ).update(stock=F("stock") - item.quantity)
        if not updated:
            in_stock = False

    if order.email:
        transaction.on_commit(
            lambda: send_mail(
                f"Real & Natural: order {order.pk} received",
                f"Thank you, {order.full_name}. We received your payment of ₹{order.total}.",
                None,
                [order.email],
            ),
            robust=True,
        )

    return in_stock
