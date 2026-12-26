from django.contrib import admin
from django.contrib.auth import views as auth
from django.conf import settings
from django.urls import path, re_path
from django.views.generic import TemplateView
from django.views.static import serve
from shop import views
from shop.webhooks import razorpay_webhook
from django.conf.urls.static import static

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.home, name="home"),
    path("cart/", views.cart, name="cart"),
    path("cart/<int:pk>/", views.cart_set, name="cart_set"),
    path("checkout/", views.checkout, name="checkout"),
    path("payment/verify/", views.verify, name="verify"),
    path("payment/webhook/", razorpay_webhook, name="razorpay_webhook"),
    path("orders/", views.orders, name="orders"),
    path("register/", views.register, name="register"),
    path("login/", auth.LoginView.as_view(), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    *[
        path(f"{page}/", TemplateView.as_view(template_name=f"pages/{page}.html"), name=page)
        for page in ("privacy", "refund", "shipping", "contact")
    ],
]
if not settings.DEBUG:
    urlpatterns += [
        re_path(
            r"^media/(?P<path>.*)$",
            serve,
            {"document_root": settings.MEDIA_ROOT},
        ),
    ]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)