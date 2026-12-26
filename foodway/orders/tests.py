from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import DeliveryAddress
from menu.models import ContactMessage, FoodCategory, FoodItem
from orders.models import Cart, CartItem, Coupon, CouponUsage, Order, Payment
from orders.razorpay_service import verify_razorpay_signature
from orders.services import validate_coupon_for_user


class MealMetFullFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_mealmet', stdout=open('NUL', 'w'))
        cls.admin = User.objects.get(username='admin')
        cls.customer = User.objects.get(username='foodie')
        cls.other_user = User.objects.create_user(
            username='otheruser', email='other@mealmet.in', password='Password@123'
        )
        cls.biryani = FoodItem.objects.get(slug='hyderabadi-chicken-dum-biryani')  # ₹289
        cls.pizza = FoodItem.objects.get(slug='tandoori-paneer-tikka-pizza')       # ₹329
        cls.dosa = FoodItem.objects.get(slug='ghee-roast-masala-dosa')             # ₹159

    def test_public_pages_load_200(self):
        client = Client()
        for url in [
            reverse('menu:home'),
            reverse('menu:menu'),
            reverse('menu:menu') + '?category=biryani&q=dum&diet=nonveg&sort=rating',
            reverse('menu:food_detail', args=[self.biryani.slug]),
            reverse('menu:about'),
            reverse('menu:contact'),
            reverse('orders:offers'),
            reverse('accounts:login'),
            reverse('accounts:register'),
        ]:
            resp = client.get(url)
            self.assertEqual(resp.status_code, 200, f'Failed loading {url}')

    def test_contact_form_persists_message(self):
        resp = self.client.post(reverse('menu:contact'), {
            'name': 'Riya',
            'email': 'riya@example.com',
            'phone': '9876500001',
            'subject': 'Bulk Order Inquiry',
            'message': 'Need biryani trays for 25 guests.',
        }, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(ContactMessage.objects.filter(email='riya@example.com').exists())

    def test_registration_login_profile_and_address(self):
        client = Client()
        resp = client.post(reverse('accounts:register'), {
            'username': 'newuser1',
            'first_name': 'Meera',
            'last_name': 'Nair',
            'email': 'meera@example.com',
            'phone': '9876512345',
            'password1': 'StrongPass@99',
            'password2': 'StrongPass@99',
        }, follow=True)
        self.assertEqual(resp.status_code, 200)
        user = User.objects.get(username='newuser1')
        self.assertEqual(user.profile.phone, '9876512345')

        # Add address
        resp = client.post(reverse('accounts:add_address'), {
            'label': 'Home',
            'recipient_name': 'Meera Nair',
            'phone': '9876512345',
            'address_line': '10 MG Road',
            'landmark': 'Metro',
            'city': 'Bengaluru',
            'state': 'Karnataka',
            'pincode': '560001',
            'is_default': True,
        }, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(DeliveryAddress.objects.filter(user=user, pincode='560001').exists())

    def test_cart_isolation_and_ajax_add(self):
        c1 = Client()
        c1.force_login(self.customer)

        resp = c1.post(
            reverse('orders:add_to_cart', args=[self.biryani.id]),
            {'quantity': 1},
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['ok'])
        self.assertEqual(data['cart_item_count'], 1)

        # Other user cannot modify customer's cart item
        item = CartItem.objects.get(cart__user=self.customer)
        c2 = Client()
        c2.force_login(self.other_user)
        resp_hack = c2.post(reverse('orders:remove_cart_item', args=[item.id]))
        self.assertEqual(resp_hack.status_code, 404)

    def test_all_five_seeded_coupons_validation(self):
        # WELCOME50: flat 50 above 199
        c, d, err = validate_coupon_for_user('WELCOME50', self.customer, Decimal('150'))
        self.assertIsNone(c)
        self.assertIn('Minimum order', err)
        c, d, err = validate_coupon_for_user('WELCOME50', self.customer, Decimal('250'))
        self.assertEqual(d, Decimal('50.00'))

        # FOOD10: 10% above 200 capped at 150
        c, d, err = validate_coupon_for_user('FOOD10', self.customer, Decimal('300'))
        self.assertEqual(d, Decimal('30.00'))
        c, d, err = validate_coupon_for_user('FOOD10', self.customer, Decimal('2500'))
        self.assertEqual(d, Decimal('150.00'))  # Max cap respected

        # MEAL20: 20% above 500 capped at 250
        c, d, err = validate_coupon_for_user('MEAL20', self.customer, Decimal('450'))
        self.assertIsNone(c)
        c, d, err = validate_coupon_for_user('MEAL20', self.customer, Decimal('600'))
        self.assertEqual(d, Decimal('120.00'))
        c, d, err = validate_coupon_for_user('MEAL20', self.customer, Decimal('2000'))
        self.assertEqual(d, Decimal('250.00'))

        # FIRSTORDER: 30% above 300 capped at 200
        c, d, err = validate_coupon_for_user('FIRSTORDER', self.customer, Decimal('400'))
        self.assertEqual(d, Decimal('120.00'))

        # SAVE100: flat 100 above 499
        c, d, err = validate_coupon_for_user('SAVE100', self.customer, Decimal('499'))
        self.assertEqual(d, Decimal('100.00'))

        # Expired coupon rejected
        Coupon.objects.create(
            code='OLDEXP',
            title='Expired',
            discount_type='flat',
            discount_value=Decimal('50'),
            min_order_amount=Decimal('100'),
            valid_from=timezone.now() - timedelta(days=10),
            valid_until=timezone.now() - timedelta(days=1),
        )
        c, d, err = validate_coupon_for_user('OLDEXP', self.customer, Decimal('500'))
        self.assertIsNone(c)
        self.assertIn('expired', err.lower())

    def test_checkout_ignores_tampered_client_discount_and_enforces_one_time_and_first_order(self):
        client = Client()
        client.force_login(self.customer)

        # Add 2 biryanis (₹578 -> free delivery!)
        client.post(reverse('orders:add_to_cart', args=[self.biryani.id]), {'quantity': 2})
        # Apply FIRSTORDER (30% of 578 = 173.40)
        client.post(reverse('orders:apply_coupon'), {'coupon_code': 'FIRSTORDER'})

        # Attempt to tamper discount_amount and final_amount via POST
        resp = client.post(reverse('orders:checkout'), {
            'full_name': 'Aarav Sharma',
            'email': 'foodie@mealmet.in',
            'phone': '9845012345',
            'address_line': '42, Indiranagar',
            'landmark': 'Metro',
            'city': 'Bengaluru',
            'state': 'Karnataka',
            'pincode': '560038',
            'payment_method': 'cod',
            'discount_amount': '578.00',  # Attempted hack!
            'final_amount': '0.00',       # Attempted hack!
        }, follow=True)
        self.assertEqual(resp.status_code, 200)

        order = Order.objects.get(user=self.customer)
        self.assertEqual(order.subtotal, Decimal('578.00'))
        self.assertEqual(order.delivery_charge, Decimal('0.00'))
        self.assertEqual(order.discount_amount, Decimal('173.40'))
        self.assertEqual(order.final_amount, Decimal('404.60'))
        self.assertTrue(order.order_id.startswith('MM-'))
        self.assertTrue(CouponUsage.objects.filter(order=order, coupon__code='FIRSTORDER').exists())

        # First-order coupon now blocked for repeat order!
        c, d, err = validate_coupon_for_user('FIRSTORDER', self.customer, Decimal('600'))
        self.assertIsNone(c)
        self.assertIn('first order', err.lower())

        # Cancel permitted order
        resp_cancel = client.post(reverse('orders:cancel_order', args=[order.order_id]), follow=True)
        self.assertEqual(resp_cancel.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.order_status, 'cancelled')

    def test_razorpay_test_mode_simulation_and_signature_verify(self):
        client = Client()
        client.force_login(self.customer)
        client.post(reverse('orders:add_to_cart', args=[self.pizza.id]), {'quantity': 1})
        client.post(reverse('orders:apply_coupon'), {'coupon_code': 'WELCOME50'})

        with self.settings(DEBUG=True, RAZORPAY_KEY_ID='', RAZORPAY_KEY_SECRET=''):
            resp = client.post(reverse('orders:checkout'), {
                'full_name': 'Aarav Sharma',
                'email': 'foodie@mealmet.in',
                'phone': '9845012345',
                'address_line': '42, Indiranagar',
                'city': 'Bengaluru',
                'state': 'Karnataka',
                'pincode': '560038',
                'payment_method': 'razorpay',
            })
            self.assertEqual(resp.status_code, 302)
            order = Order.objects.get(user=self.customer)
            # ₹329 + ₹40 delivery - ₹50 WELCOME50 = ₹319.00
            self.assertEqual(order.final_amount, Decimal('319.00'))

            # Simulate success
            sim_resp = client.post(
                reverse('orders:razorpay_simulate', args=[order.order_id]),
                {'outcome': 'success'},
                follow=True,
            )
            self.assertEqual(sim_resp.status_code, 200)
            order.refresh_from_db()
            self.assertEqual(order.payment_status, 'paid')
            self.assertEqual(order.order_status, 'confirmed')
            payment = Payment.objects.get(order=order)
            self.assertEqual(payment.status, 'success')

        # Invalid signature rejected when real secret is set
        with self.settings(RAZORPAY_KEY_SECRET='test_secret_123'):
            self.assertFalse(verify_razorpay_signature('order_1', 'pay_1', 'forged_sig'))

    def test_admin_dashboard_permissions_and_crud(self):
        # Non-staff customer blocked
        c_user = Client()
        c_user.force_login(self.customer)
        resp = c_user.get(reverse('dashboard:overview'))
        self.assertEqual(resp.status_code, 302)

        # Staff admin allowed on all dashboard pages
        c_admin = Client()
        c_admin.force_login(self.admin)
        for url in [
            reverse('dashboard:overview'),
            reverse('dashboard:users_list'),
            reverse('dashboard:categories_list'),
            reverse('dashboard:foods_list'),
            reverse('dashboard:restaurants_list'),
            reverse('dashboard:orders_list'),
            reverse('dashboard:coupons_list'),
            reverse('dashboard:sales_report'),
            reverse('dashboard:sales_report') + '?export=csv',
            reverse('dashboard:messages_list'),
        ]:
            resp = c_admin.get(url)
            self.assertEqual(resp.status_code, 200, f'Admin page failed: {url}')

        # Admin creates coupon
        future = (timezone.now() + timedelta(days=30)).strftime('%Y-%m-%dT%H:%M')
        now_str = timezone.now().strftime('%Y-%m-%dT%H:%M')
        resp_c = c_admin.post(reverse('dashboard:coupon_create'), {
            'code': 'FESTIVE75',
            'title': 'Festive ₹75 OFF',
            'description': 'Limited time offer',
            'discount_type': 'flat',
            'discount_value': '75.00',
            'min_order_amount': '299.00',
            'max_discount_amount': '75.00',
            'valid_from': now_str,
            'valid_until': future,
            'per_user_limit': 1,
            'is_active': True,
        }, follow=True)
        self.assertEqual(resp_c.status_code, 200)
        self.assertTrue(Coupon.objects.filter(code='FESTIVE75').exists())

    def test_auth_ux_fixes_email_login_spaces_and_no_duplicate_errors(self):
        client = Client()
        # Username with space rejected cleanly
        resp_space = client.post(reverse('accounts:register'), {
            'username': 'pulla reddy1304',
            'first_name': 'Pulla',
            'last_name': 'Reddy',
            'email': 'pullareddy@example.com',
            'phone': '8688006519',
            'password1': 'Meal#2026!Safe',
            'password2': 'Meal#2026!Safe',
        })
        self.assertEqual(resp_space.status_code, 200)
        self.assertContains(resp_space, 'cannot contain spaces')

        # Valid registration succeeds
        resp_ok = client.post(reverse('accounts:register'), {
            'username': 'pullareddy1304',
            'first_name': 'Pulla',
            'last_name': 'Reddy',
            'email': 'pullareddy@example.com',
            'phone': '8688006519',
            'password1': 'Meal#2026!Safe',
            'password2': 'Meal#2026!Safe',
        }, follow=True)
        self.assertEqual(resp_ok.status_code, 200)
        self.assertTrue(User.objects.filter(username='pullareddy1304').exists())
        client.post(reverse('accounts:logout'))

        # Login with EMAIL (uppercase + surrounding spaces) works!
        resp_email = client.post(reverse('accounts:login'), {
            'username': '  PULLAREDDY@EXAMPLE.COM  ',
            'password': 'Meal#2026!Safe',
        })
        self.assertEqual(resp_email.status_code, 302)
        client.post(reverse('accounts:logout'))

        # Login with case-insensitive username works!
        resp_ci = client.post(reverse('accounts:login'), {
            'username': '  PullaReddy1304 ',
            'password': 'Meal#2026!Safe',
        })
        self.assertEqual(resp_ci.status_code, 302)
        client.post(reverse('accounts:logout'))

        # Invalid login shows single inline error (no duplicate top flash banner)
        resp_bad = client.post(reverse('accounts:login'), {
            'username': 'pullareddy1304',
            'password': 'WrongPassword1!',
        })
        self.assertEqual(resp_bad.status_code, 200)
        self.assertContains(resp_bad, 'Invalid username/email or password.')
        flash_errors = [str(m) for m in resp_bad.context['messages'] if m.level_tag == 'error']
        self.assertEqual(flash_errors, [])

