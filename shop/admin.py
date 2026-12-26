from django.contrib import admin
from .models import Order, OrderItem, Product

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "weight", "price", "stock", "active")
    list_editable = ("price", "stock", "active")
    search_fields = ("name",)

class ItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "full_name", "phone", "total", "paid", "created")
    list_filter = ("paid", "created")
    inlines = [ItemInline]
from .models import Category

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("name",)}