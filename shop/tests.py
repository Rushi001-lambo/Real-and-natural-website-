from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.db import transaction
from django.test import TestCase, override_settings

import razorpay
from . import payments
from .models import Order, OrderItem, Product


class CheckoutPaymentConfigurationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="buyer", password="test-password")
        self.product = Product.objects.create(
            name="Almonds", weight="500 g", price="10.00", stock=2
        )
        self.client.force_login(self.user)
        session = self.client.session
        session["cart"] = {str(self.product.pk): 1}
        session.save()
        self.checkout_data = {
            "full_name": "Test Buyer",
            "email": "buyer@example.com",
            "phone": "9876543210",
            "address": "1 Test Street",
            "pincode": "123456",
        }

    @override_settings(SHIPPING_FEE=60, FREE_SHIPPING_ABOVE=999)
    def test_checkout_displays_subtotal_shipping_and_total(self):
        response = self.client.get("/checkout/")

        self.assertEqual(response.context["subtotal"], Decimal("10.00"))
        self.assertEqual(response.context["shipping"], 60)
        self.assertEqual(response.context["total"], Decimal("70.00"))

    @override_settings(SHIPPING_FEE=60, FREE_SHIPPING_ABOVE=10)
    def test_checkout_waives_shipping_at_free_shipping_threshold(self):
        response = self.client.get("/checkout/")

        self.assertEqual(response.context["shipping"], 0)
        self.assertEqual(response.context["total"], Decimal("10.00"))

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_mark_paid_sends_receipt_once_after_commit(self):
        order = Order.objects.create(
            user=self.user,
            full_name="Test Buyer",
            email="buyer@example.com",
            phone="9876543210",
            address="1 Test Street",
            pincode="123456",
            total="10.00",
            razorpay_order_id="order_email_test",
        )
        OrderItem.objects.create(
            order=order, product=self.product, price="10.00", quantity=1
        )

        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with transaction.atomic():
                locked_order = Order.objects.select_for_update().get(pk=order.pk)
                payments.mark_paid(locked_order, "pay_email_test")
                payments.mark_paid(locked_order, "pay_email_test")

        self.assertEqual(len(callbacks), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["buyer@example.com"])
        self.assertIn("payment of ₹10.00", mail.outbox[0].body)

    @override_settings(RAZORPAY_KEY_ID="", RAZORPAY_KEY_SECRET="")
    @patch("shop.payments.client")
    def test_missing_credentials_shows_setup_error_without_creating_order(self, razorpay_client):
        response = self.client.post("/checkout/", self.checkout_data)

        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "Payment is not configured", status_code=503)
        razorpay_client.assert_not_called()
        self.assertFalse(Order.objects.exists())

    @override_settings(RAZORPAY_KEY_ID="rzp_test_key", RAZORPAY_KEY_SECRET="test-secret")
    @patch("shop.payments.client")
    def test_provider_authentication_failure_shows_error_and_rolls_back_order(self, razorpay_client):
        razorpay_client.return_value.order.create.side_effect = razorpay.errors.BadRequestError(
            "Authentication failed"
        )

        response = self.client.post("/checkout/", self.checkout_data)

        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "Payment could not be started", status_code=503)
        self.assertFalse(Order.objects.exists())
