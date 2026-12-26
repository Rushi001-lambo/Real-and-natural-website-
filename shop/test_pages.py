from django.test import TestCase
from django.urls import reverse


class InformationPagesTests(TestCase):
    def test_information_pages_render_and_are_linked_in_footer(self):
        page_names = ("privacy", "refund", "shipping", "contact")
        response = self.client.get(reverse("privacy"))

        self.assertEqual(response.status_code, 200)
        for page_name in page_names:
            with self.subTest(page=page_name):
                self.assertContains(response, reverse(page_name))

        for page_name in page_names:
            with self.subTest(page=page_name):
                page_response = self.client.get(reverse(page_name))
                self.assertEqual(page_response.status_code, 200)

    def test_shipping_page_uses_configured_shipping_values(self):
        response = self.client.get(reverse("shipping"))

        self.assertContains(response, "₹60")
        self.assertContains(response, "₹999")
