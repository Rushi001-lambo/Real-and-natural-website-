import hashlib
import hmac
import json

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Order, OrderItem, Product


@override_settings(RAZORPAY_WEBHOOK_SECRET="webhook-test-secret")
class RazorpayWebhookTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="buyer")
        self.product = Product.objects.create(
            name="Almonds", weight="500 g", price="10.00", stock=5
        )
        self.order = Order.objects.create(
            user=user,
            full_name="Test Buyer",
            phone="9876543210",
            address="1 Test Street",
            pincode="123456",
            total="20.00",
            razorpay_order_id="order_test_123",
        )
        OrderItem.objects.create(
            order=self.order, product=self.product, price="10.00", quantity=2
        )
        self.payload = {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_test_123",
                        "order_id": self.order.razorpay_order_id,
                        "amount": 2000,
                        "currency": "INR",
                        "status": "captured",
                    }
                }
            },
        }

    def post_webhook(self, payload=None, signature=None):
        body = json.dumps(payload or self.payload).encode("utf-8")
        signature = signature or hmac.new(
            b"webhook-test-secret", body, hashlib.sha256
        ).hexdigest()
        return self.client.post(
            reverse("razorpay_webhook"),
            body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=signature,
        )

    def test_valid_capture_marks_order_paid_and_decrements_stock_once(self):
        response = self.post_webhook()
        self.assertEqual(response.status_code, 200)
        self.order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertTrue(self.order.paid)
        self.assertEqual(self.order.razorpay_payment_id, "pay_test_123")
        self.assertEqual(self.product.stock, 3)

        duplicate_response = self.post_webhook()
        self.assertEqual(duplicate_response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)

    def test_invalid_signature_does_not_update_order_or_stock(self):
        response = self.post_webhook(signature="invalid")
        self.assertEqual(response.status_code, 400)
        self.order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertFalse(self.order.paid)
        self.assertEqual(self.product.stock, 5)

    def test_amount_mismatch_does_not_update_order_or_stock(self):
        payload = json.loads(json.dumps(self.payload))
        payload["payload"]["payment"]["entity"]["amount"] = 1900

        response = self.post_webhook(payload=payload)

        self.assertEqual(response.status_code, 400)
        self.order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertFalse(self.order.paid)
        self.assertEqual(self.product.stock, 5)
