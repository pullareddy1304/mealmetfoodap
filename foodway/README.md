# MealMet — Full-Stack Food Delivery Web Application

A modern, responsive food delivery application built with **Django**, **HTML5/CSS3**, **JavaScript**, **Bootstrap 5**, and **SQLite** (MySQL-compatible).

## Key Features
- **Modern Storefront**: Hero search, 8 food categories, trending dishes, discount banners, today's special offers, and best-selling restaurants.
- **User Authentication**: Registration, login, logout, password validation, profile updates, and saved delivery addresses.
- **Shopping Cart**: Add/remove items, increase/decrease quantity, instant AJAX add-to-cart, free-delivery threshold meter (`₹499`), server-side subtotal & final total calculations.
- **Coupon & Discount Engine**:
  - `WELCOME50` — Flat ₹50 OFF above ₹199
  - `FOOD10` — 10% OFF above ₹200 (up to ₹150)
  - `MEAL20` — 20% OFF above ₹500 (up to ₹250)
  - `FIRSTORDER` — 30% OFF first order above ₹300 (up to ₹200)
  - `SAVE100` — Flat ₹100 OFF above ₹499
  - Enforces minimum order, maximum cap, expiry date, active status, global cap, one-time per-user limit, and first-order-only check **strictly on the Django backend**.
- **Checkout & Payment**: Cash on Delivery (COD) + **Razorpay Test Mode** (works immediately with a built-in Demo Test Simulator when keys are empty, or real Razorpay Test Mode Checkout + HMAC-SHA256 verification when keys are configured). No card details are ever stored.
- **Order Tracking**: Unique `MM-YYYYMMDD-XXXXX` order ID, 5-step progress tracker (`Order Placed → Confirmed → Preparing → Out for Delivery → Delivered`), order history, and safe cancellation.
- **Custom Admin Dashboard (`/dashboard/`)**: KPIs, 7-day sales chart, user management, category/food/restaurant CRUD with image uploads, order status updates, coupon management, sales reports with CSV export, and contact messages inbox.

## Demo Credentials
| Role | Username | Password |
|------|----------|----------|
| **Admin** | `admin` | `Admin@12345` |
| **Customer** | `foodie` | `Foodie@12345` |

## VS Code Terminal Commands (Windows PowerShell)

```powershell
# 1. Activate the virtual environment
.\myenv\Scripts\Activate.ps1

# 2. Move into the Django project folder
cd foodway

# 3. Apply database migrations
python manage.py makemigrations
python manage.py migrate

# 4. Seed categories, restaurants, dishes, coupons & demo users
python manage.py seed_mealmet

# 5. Run the development server
python manage.py runserver
```

Then open **http://127.0.0.1:8000/** in your browser!
- Storefront: `http://127.0.0.1:8000/`
- Custom Admin Dashboard: `http://127.0.0.1:8000/dashboard/`
- Django Built-in Admin: `http://127.0.0.1:8000/django-admin/`

## Switching to MySQL
1. Install PyMySQL inside `myenv`: `pip install pymysql`
2. Create a MySQL database named `mealmet_db` (`utf8mb4`).
3. Set environment variables before running Django:
   ```powershell
   $env:DB_ENGINE="mysql"
   $env:DB_NAME="mealmet_db"
   $env:DB_USER="root"
   $env:DB_PASSWORD="your_password"
   python manage.py migrate
   python manage.py seed_mealmet
   ```

## Enabling Real Razorpay Test Mode
1. Create a free Razorpay account and switch to **Test Mode**.
2. Generate Test API Keys (`rzp_test_...`).
3. Set environment variables before starting the server:
   ```powershell
   $env:RAZORPAY_KEY_ID="rzp_test_your_key"
   $env:RAZORPAY_KEY_SECRET="your_test_secret"
   python manage.py runserver
   ```

## Pushing to GitHub
```powershell
git init
git add .
git commit -m "Build MealMet food delivery app"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/mealmet.git
git push -u origin main
```
