import logging

import razorpay
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from .models import Category, Order, OrderItem, Product
from . import payments

logger = logging.getLogger(__name__)


class CheckoutForm(forms.ModelForm):
    email = forms.EmailField()
    phone = forms.RegexField(r"^[6-9]\d{9}$", label="Mobile number")
    pincode = forms.RegexField(r"^[1-9]\d{5}$", label="PIN code")

    class Meta:
        model = Order
        fields = ["full_name", "email", "phone", "address", "pincode"]

def cart_lines(request):
    cart = request.session.get("cart", {})
    lines = [(p, min(cart[str(p.pk)], p.stock))
             for p in Product.objects.filter(pk__in=cart, active=True)]
    lines = [(p, q, p.price * q) for p, q in lines if q > 0]
    return lines, sum(line[2] for line in lines)

def home(request):
    q = request.GET.get("q", "")
    selected = request.GET.get("category", "")
    products = Product.objects.filter(active=True, name__icontains=q).order_by("name")
    if selected:
        products = products.filter(category__slug=selected)
    return render(request, "shop/home.html", {
        "products": products, "q": q,
        "categories": Category.objects.order_by("name"),
    })

@require_POST
def cart_set(request, pk):
    product = get_object_or_404(Product, pk=pk, active=True)
    try:
        qty = max(0, min(int(request.POST.get("quantity", 1)), product.stock))
    except ValueError:
        qty = 0
    cart = request.session.get("cart", {})
    if qty:
        cart[str(pk)] = qty
    else:
        cart.pop(str(pk), None)
    request.session["cart"] = cart
    return redirect("cart")

def cart(request):
    lines, total = cart_lines(request)
    return render(request, "shop/cart.html", {"lines": lines, "total": total})

@login_required
def checkout(request):
    lines, subtotal = cart_lines(request)
    shipping = 0 if subtotal >= settings.FREE_SHIPPING_ABOVE else settings.SHIPPING_FEE
    total = subtotal + shipping
    if not lines:
        return redirect("cart")
    form = CheckoutForm(request.POST or None)
    context = {
        "form": form,
        "subtotal": subtotal,
        "shipping": shipping,
        "total": total,
    }
    if request.method == "POST" and form.is_valid():
        if not payments.is_configured():
            messages.error(request, "Payment is not configured. Set RAZORPAY_KEY_ID and "
                                   "RAZORPAY_KEY_SECRET, then restart the server.")
            return render(request, "shop/checkout.html", context, status=503)
        try:
            with transaction.atomic():
                order = form.save(commit=False)
                order.user, order.total = request.user, total
                order.save()
                for p, q, _ in lines:
                    OrderItem.objects.create(order=order, product=p, price=p.price, quantity=q)
                rp = payments.create_order(int(total * 100), order.pk)
                order.razorpay_order_id = rp["id"]
                order.save()
        except razorpay.errors.BadRequestError:
            logger.exception("Razorpay rejected order creation; verify the API credentials and request.")
            messages.error(request, "Payment could not be started. Check the Razorpay API credentials "
                                   "and try again.")
            return render(request, "shop/checkout.html", context, status=503)
        return render(request, "shop/pay.html", {"order": order,
            "key": settings.RAZORPAY_KEY_ID, "amount": int(total * 100)})
    return render(request, "shop/checkout.html", context)

@login_required
@require_POST
def verify(request):
    data = {k: request.POST.get(k, "") for k in
            ("razorpay_order_id", "razorpay_payment_id", "razorpay_signature")}
    try:
        payments.verify_payment_signature(data)
    except razorpay.errors.SignatureVerificationError:
        messages.error(request, "Payment could not be verified. Contact us if money was debited.")
        return redirect("orders")
    with transaction.atomic():
        order = get_object_or_404(Order.objects.select_for_update(),
            razorpay_order_id=data["razorpay_order_id"], user=request.user)
        if not order.paid:
            if not payments.mark_paid(order, data["razorpay_payment_id"]):
                messages.warning(request, "An item just sold out. We will contact you.")
    request.session.pop("cart", None)
    messages.success(request, "Payment received. Thank you!")
    return redirect("orders")

@login_required
def orders(request):
    items = Order.objects.filter(user=request.user).order_by("-created")
    return render(request, "shop/orders.html", {"orders": items})

def register(request):
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("home")
    return render(request, "registration/register.html", {"form": form})
