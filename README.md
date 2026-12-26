# Real & Natural (Django)
Needs Python 3.10 or later.

    python -m venv .venv
    .venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
    pip install -r requirements.txt
    # PowerShell: set these to the test credentials from your Razorpay dashboard
    $env:RAZORPAY_KEY_ID = "rzp_test_xxx"
    $env:RAZORPAY_KEY_SECRET = "your_test_secret"
    $env:RAZORPAY_WEBHOOK_SECRET = "your_webhook_signing_secret"
    # Command Prompt:
    set RAZORPAY_KEY_ID=rzp_test_xxx
    set RAZORPAY_KEY_SECRET=your_test_secret
    python manage.py makemigrations shop
    python manage.py migrate
    python manage.py createsuperuser
    python manage.py runserver

Restart the server after changing the Razorpay environment variables. Checkout reports a configuration error if either key is missing, and does not create an order when Razorpay rejects the credentials.
Shipping is ₹60 below ₹999 and free at or above ₹999. Order receipt emails use Django's console backend and appear in the server terminal.

Add products at /admin/, then open http://127.0.0.1:8000/

## Before going live
- On Render, use a PostgreSQL database and set `DATABASE_URL`, `DEBUG=0`, `SECRET_KEY`, `ALLOWED_HOSTS`, and `MEDIA_ROOT` as environment variables. Mount a persistent disk at `MEDIA_ROOT` so uploaded product photos survive redeploys.
- Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
- Start command: `gunicorn config.wsgi:application`
- Configure a Razorpay webhook at `/payment/webhook/` for the `payment.captured` event, and set its signing secret as `RAZORPAY_WEBHOOK_SECRET`. This records payments if the buyer closes the browser.
- Replace the bracketed text on the privacy, refunds, shipping and contact pages with your actual business policies and contact details before launch.
- Configure a production email provider before launch; the current console backend only prints messages to the server log.
