from shop.models import Product

items = [
    ("Almond", "500 g", 450, 20),
    ("Cashew", "500 g", 500, 20),
    ("Kishmish", "500 g", 220, 30),
    ("Pistachio", "250 g", 350, 15),
    ("Walnut", "250 g", 300, 15),
]

for name, weight, price, stock in items:
    Product.objects.update_or_create(
        name=name, weight=weight,
        defaults={"price": price, "stock": stock},
    )

print("Products added")