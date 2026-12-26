from shop.models import Product

base = "https://images.pexels.com/photos/{0}/pexels-photo-{0}.jpeg?auto=compress&w=600"

for name, photo_id in {"Kishmish": "31508567", "Pistachio": "27532710"}.items():
    count = Product.objects.filter(name__iexact=name).update(
        image_url=base.format(photo_id))
    print(name, "updated:", count)
