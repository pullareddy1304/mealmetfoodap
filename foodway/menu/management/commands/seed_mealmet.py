"""
Idempotent database seeding script for MealMet.
Run with: python manage.py seed_mealmet
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import DeliveryAddress, Profile
from menu.models import FoodCategory, FoodItem, Restaurant
from orders.models import Coupon


class Command(BaseCommand):
    help = 'Seeds initial MealMet categories, restaurants, food items, coupons, and demo admin user.'

    def handle(self, *args, **options):
        self.stdout.write('Seeding MealMet data...')

        # 1. Admin user & optional demo customer
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@mealmet.in',
                'first_name': 'MealMet',
                'last_name': 'Admin',
                'is_staff': True,
                'is_superuser': True,
            },
        )
        if created:
            admin_user.set_password('Admin@12345')
            admin_user.save()
            self.stdout.write(self.style.SUCCESS('Created admin user: admin / Admin@12345'))
        profile, _ = Profile.objects.get_or_create(user=admin_user)
        if not profile.phone:
            profile.phone = '9876543210'
            profile.save()

        demo_user, d_created = User.objects.get_or_create(
            username='foodie',
            defaults={
                'email': 'foodie@mealmet.in',
                'first_name': 'Aarav',
                'last_name': 'Sharma',
            },
        )
        if d_created:
            demo_user.set_password('Foodie@12345')
            demo_user.save()
            DeliveryAddress.objects.create(
                user=demo_user,
                label='Home',
                recipient_name='Aarav Sharma',
                phone='9845012345',
                address_line='42, 12th Main Road, Indiranagar',
                landmark='Near Metro Station',
                city='Bengaluru',
                state='Karnataka',
                pincode='560038',
                is_default=True,
            )
            self.stdout.write(self.style.SUCCESS('Created demo customer: foodie / Foodie@12345'))
        d_profile, _ = Profile.objects.get_or_create(user=demo_user)
        if not d_profile.phone:
            d_profile.phone = '9845012345'
            d_profile.save()

        # 2. Food Categories (exact 8 required)
        categories_data = [
            ('Biryani', 'biryani', 'Fragrant slow-cooked basmati rice layered with aromatic spices.', 'bi-fire', 'images/biryani.jpg', 1),
            ('Pizza', 'pizza', 'Stone-baked crusts topped with bubbling cheese & bold flavours.', 'bi-pie-chart-fill', 'images/pizza.jpg', 2),
            ('Burgers', 'burgers', 'Juicy smashed patties, brioche buns, crisp lettuce & sauces.', 'bi-layers-fill', 'images/burger.jpg', 3),
            ('South Indian', 'south-indian', 'Golden dosas, fluffy idlis, filter coffee & fresh chutneys.', 'bi-sun-fill', 'images/south_indian.jpg', 4),
            ('North Indian', 'north-indian', 'Rich creamy curries, smoky tandoors & warm garlic naan.', 'bi-cup-hot-fill', 'images/north_indian.jpg', 5),
            ('Chinese', 'chinese', 'Fiery wok-tossed noodles, fried rice & crispy starters.', 'bi-stars', 'images/chinese.jpg', 6),
            ('Desserts', 'desserts', 'Decadent Indian sweets, warm cakes & chilled indulgence.', 'bi-heart-fill', 'images/desserts.jpg', 7),
            ('Beverages', 'beverages', 'Thick mango lassi, cold coffees & sparkling refreshers.', 'bi-cup-straw', 'images/beverages.jpg', 8),
        ]
        cat_map = {}
        for name, slug, desc, icon, img, order in categories_data:
            cat, _ = FoodCategory.objects.update_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'description': desc,
                    'icon_class': icon,
                    'static_image': img,
                    'display_order': order,
                    'is_active': True,
                },
            )
            cat_map[slug] = cat

        # 3. Best-Selling Restaurants
        restaurants_data = [
            ('Nizam’s Dum House', 'nizams-dum-house', 'Royal slow-cooked biryanis since 1998', 'Biryani, Mughlai, North Indian', 'Koramangala', Decimal('4.7'), 28, 550, 'images/biryani.jpg', '₹100 OFF above ₹499'),
            ('OvenCraft Pizzeria', 'ovencraft-pizzeria', 'Wood-fired sourdough pizzas & dips', 'Pizza, Italian, Desserts', 'Indiranagar', Decimal('4.6'), 24, 600, 'images/pizza.jpg', '20% OFF up to ₹250'),
            ('BurgerYard Co.', 'burgeryard-co', 'Crispy craft burgers & loaded fries', 'Burgers, Fries, Beverages', 'HSR Layout', Decimal('4.5'), 22, 400, 'images/burger.jpg', 'FREE Delivery above ₹499'),
            ('Tiffin Express', 'tiffin-express', 'Authentic crispy dosas & coastal classics', 'South Indian, Beverages', 'Jayanagar', Decimal('4.8'), 20, 300, 'images/south_indian.jpg', '10% OFF above ₹200'),
            ('Spice Route Kitchen', 'spice-route-kitchen', 'Rich tandoor curries & butter naans', 'North Indian, Biryani', 'MG Road', Decimal('4.6'), 32, 650, 'images/north_indian.jpg', '30% OFF First Order'),
            ('Wok & Flame', 'wok-and-flame', 'High-heat Indo-Chinese street favourites', 'Chinese, Desserts, Beverages', 'Whitefield', Decimal('4.4'), 26, 450, 'images/chinese.jpg', '₹50 OFF above ₹199'),
        ]
        rest_map = {}
        for name, slug, tagline, cuisines, area, rating, mins, pft, img, badge in restaurants_data:
            rest, _ = Restaurant.objects.update_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'tagline': tagline,
                    'cuisines': cuisines,
                    'area': area,
                    'rating': rating,
                    'delivery_time_mins': mins,
                    'price_for_two': pft,
                    'static_image': img,
                    'offer_badge': badge,
                    'is_bestseller': True,
                    'is_active': True,
                },
            )
            rest_map[slug] = rest

        # 4. Rich Food Menu (28 dishes across all 8 categories)
        foods_data = [
            # Biryani
            ('biryani', 'nizams-dum-house', 'Hyderabadi Chicken Dum Biryani', 'hyderabadi-chicken-dum-biryani', 'Fragrant aged basmati rice layered with spiced tender chicken, saffron, fried onions & fresh mint. Served with mirchi ka salan and cool raita.', '289', '349', '4.8', 642, 28, 'images/biryani.jpg', False, True, True),
            ('biryani', 'nizams-dum-house', 'Subz Paneer Dum Biryani', 'subz-paneer-dum-biryani', 'Charred malai paneer cubes and garden vegetables slow-cooked under dough seal with aromatic whole spices.', '249', '299', '4.6', 318, 25, 'images/biryani.jpg', True, True, True),
            ('biryani', 'spice-route-kitchen', 'Royal Mutton Zafrani Biryani', 'royal-mutton-zafrani-biryani', 'Succulent bone-in mutton simmered in saffron milk, kewra essence, and caramelized shallots.', '399', '469', '4.9', 284, 35, 'images/biryani.jpg', False, True, False),
            ('biryani', 'nizams-dum-house', 'Egg Masala Biryani', 'egg-masala-biryani', 'Two golden roasted masala eggs nestled in fluffy Hyderabadi spiced biryani rice with raita.', '219', None, '4.4', 190, 22, 'images/biryani.jpg', False, False, False),

            # Pizza
            ('pizza', 'ovencraft-pizzeria', 'Tandoori Paneer Tikka Pizza', 'tandoori-paneer-tikka-pizza', 'Smoky clay-oven paneer, roasted bell peppers, pickled onions, mozzarella & mint mayo swirl on hand-stretched dough.', '329', '399', '4.7', 521, 22, 'images/pizza.jpg', True, True, True),
            ('pizza', 'ovencraft-pizzeria', 'Classic Wood-Fired Margherita', 'classic-wood-fired-margherita', 'San Marzano tomato sauce, fresh buffalo mozzarella, extra virgin olive oil & sweet basil leaves.', '269', None, '4.6', 410, 18, 'images/pizza.jpg', True, False, False),
            ('pizza', 'ovencraft-pizzeria', 'Smoked BBQ Chicken Pizza', 'smoked-bbq-chicken-pizza', 'Pulled hickory BBQ chicken, caramelized red onions, jalapeños & double melted cheddar-mozzarella blend.', '379', '449', '4.7', 356, 24, 'images/pizza.jpg', False, True, True),
            ('pizza', 'ovencraft-pizzeria', 'Farmhouse Harvest Feast', 'farmhouse-harvest-feast', 'Loaded with mushrooms, sweet corn, olives, capsicum, onions and Italian herb seasoning.', '299', '349', '4.5', 228, 20, 'images/pizza.jpg', True, False, False),

            # Burgers
            ('burgers', 'burgeryard-co', 'Double Smash Cheddar Burger', 'double-smash-cheddar-burger', 'Two juicy seared patties, double aged cheddar, crisp lettuce, pickles & smoky house sauce in a toasted brioche bun with fries.', '259', '319', '4.8', 489, 18, 'images/burger.jpg', False, True, True),
            ('burgers', 'burgeryard-co', 'Crispy Fiery Paneer Burger', 'crispy-fiery-paneer-burger', 'Golden spiced paneer fillet topped with sriracha slaw, melted cheese, tomatoes & tangy chipotle mayo.', '219', '259', '4.6', 312, 16, 'images/burger.jpg', True, True, True),
            ('burgers', 'burgeryard-co', 'Classic Herb Aloo Crunch', 'classic-herb-aloo-crunch', 'Crisp herb-crusted potato & pea patty with creamy garlic aioli, red onion rings and iceberg lettuce.', '149', None, '4.3', 275, 14, 'images/burger.jpg', True, False, False),
            ('burgers', 'burgeryard-co', 'Peri-Peri Chicken Crunch', 'peri-peri-chicken-crunch', 'Buttermilk fried chicken glazed in fiery African peri-peri sauce with slaw and salted crinkle fries.', '239', '289', '4.7', 340, 18, 'images/burger.jpg', False, False, False),

            # South Indian
            ('south-indian', 'tiffin-express', 'Ghee Roast Masala Dosa', 'ghee-roast-masala-dosa', 'Paper-thin golden crepe roasted in pure desi ghee, filled with spiced potato masala. Served with sambar & 2 chutneys.', '159', '189', '4.9', 824, 15, 'images/south_indian.jpg', True, True, True),
            ('south-indian', 'tiffin-express', 'Podi Idli Sambar Dip (3 Pcs)', 'podi-idli-sambar-dip', 'Pillowy steamed idlis tossed in spicy roasted lentil podi and warm ghee with steaming vegetable sambar.', '129', None, '4.7', 412, 12, 'images/south_indian.jpg', True, False, False),
            ('south-indian', 'tiffin-express', 'Mysore Butter Masala Dosa', 'mysore-butter-masala-dosa', 'Crisp dosa smeared with fiery Mysore garlic chutney, generous white butter, and potato palya.', '179', '219', '4.8', 367, 16, 'images/south_indian.jpg', True, True, False),
            ('south-indian', 'tiffin-express', 'Crispy Medu Vada Combo (2 Pcs)', 'crispy-medu-vada-combo', 'Golden lentil fritters crisp outside and fluffy inside, paired with thick coconut chutney and aromatic sambar.', '119', None, '4.5', 260, 12, 'images/south_indian.jpg', True, False, False),

            # North Indian
            ('north-indian', 'spice-route-kitchen', 'Paneer Butter Masala + 2 Garlic Naan', 'paneer-butter-masala-combo', 'Soft cottage cheese simmered in velvety tomato-cashew butter gravy, paired with 2 charred buttery garlic naans.', '299', '369', '4.8', 598, 24, 'images/north_indian.jpg', True, True, True),
            ('north-indian', 'spice-route-kitchen', 'Classic Old Delhi Butter Chicken', 'classic-old-delhi-butter-chicken', 'Chargrilled tandoori chicken finished in silky spiced makhani sauce with cream and kasuri methi.', '349', '419', '4.9', 710, 26, 'images/north_indian.jpg', False, True, True),
            ('north-indian', 'spice-route-kitchen', 'Dal Makhani & Jeera Rice Bowl', 'dal-makhani-jeera-rice-bowl', '24-hour slow-simmered black lentils enriched with butter and cream, served beside fragrant cumin rice.', '249', None, '4.7', 340, 20, 'images/north_indian.jpg', True, False, False),
            ('north-indian', 'spice-route-kitchen', 'Amritsari Chole Kulche', 'amritsari-chole-kulche', 'Tangy Punjabi chickpea curry served with two flaky stuffed butter kulchas, pickled onions & mint chutney.', '219', '259', '4.6', 295, 18, 'images/north_indian.jpg', True, False, False),

            # Chinese
            ('chinese', 'wok-and-flame', 'Schezwan Veg Hakka Noodles', 'schezwan-veg-hakka-noodles', 'Smoky wok-tossed noodles with julienned bell peppers, cabbage, spring onions & house Schezwan chili oil.', '219', '259', '4.6', 418, 18, 'images/chinese.jpg', True, True, True),
            ('chinese', 'wok-and-flame', 'Crispy Chilli Paneer (Dry)', 'crispy-chilli-paneer-dry', 'Golden batter-fried paneer tossed in garlic-soy glaze, green chillies, diced peppers and toasted sesame.', '259', '299', '4.7', 385, 20, 'images/chinese.jpg', True, True, False),
            ('chinese', 'wok-and-flame', 'Chicken Manchurian Fried Rice', 'chicken-manchurian-fried-rice', 'Aromatic burnt-garlic fried rice combo served alongside juicy chicken Manchurian balls in savory gravy.', '289', '339', '4.5', 274, 22, 'images/chinese.jpg', False, False, False),

            # Desserts
            ('desserts', 'ovencraft-pizzeria', 'Warm Molten Choco Lava Cake', 'warm-molten-choco-lava-cake', 'Rich Belgian dark chocolate sponge with an irresistible gooey warm chocolate center.', '159', '199', '4.8', 512, 12, 'images/desserts.jpg', True, True, True),
            ('desserts', 'spice-route-kitchen', 'Saffron Gulab Jamun (3 Pcs)', 'saffron-gulab-jamun', 'Soft khoya dumplings soaked in warm cardamom-rose saffron syrup and topped with slivered pistachios.', '129', None, '4.7', 460, 10, 'images/desserts.jpg', True, False, False),
            ('desserts', 'wok-and-flame', 'Royal Rasmalai Cup', 'royal-rasmalai-cup', 'Delicate cottage cheese medallions steeped in chilled saffron-almond milk.', '149', '179', '4.8', 290, 8, 'images/desserts.jpg', True, False, False),

            # Beverages
            ('beverages', 'tiffin-express', 'Alphonso Mango Lassi', 'alphonso-mango-lassi', 'Thick hand-churned creamy yogurt blended with ripe Ratnagiri Alphonso mango pulp and saffron.', '129', '159', '4.8', 392, 6, 'images/beverages.jpg', True, True, True),
            ('beverages', 'burgeryard-co', 'Classic Cold Coffee Frappe', 'classic-cold-coffee-frappe', 'Bold espresso chilled and whisked with creamy milk, vanilla ice cream swirl and cocoa dusting.', '139', None, '4.7', 330, 6, 'images/beverages.jpg', True, False, False),
            ('beverages', 'wok-and-flame', 'Mint Lime Sparkling Mojito', 'mint-lime-sparkling-mojito', 'Crushed garden mint, fresh lime wedges, organic cane syrup and chilled sparkling fizz.', '109', None, '4.5', 210, 5, 'images/beverages.jpg', True, False, False),
        ]

        for cat_slug, rest_slug, name, slug, desc, price, orig_price, rating, reviews, prep, img, is_veg, is_best, is_trend in foods_data:
            FoodItem.objects.update_or_create(
                slug=slug,
                defaults={
                    'category': cat_map[cat_slug],
                    'restaurant': rest_map[rest_slug],
                    'name': name,
                    'description': desc,
                    'price': Decimal(price),
                    'original_price': Decimal(orig_price) if orig_price else None,
                    'rating': Decimal(rating),
                    'review_count': reviews,
                    'prep_time_mins': prep,
                    'static_image': img,
                    'is_veg': is_veg,
                    'is_bestseller': is_best,
                    'is_trending': is_trend,
                    'is_available': True,
                },
            )

        # 5. Required Coupons (exact 5 specified)
        now = timezone.now()
        coupons_data = [
            {
                'code': 'WELCOME50',
                'title': 'Flat ₹50 OFF Your Meal',
                'description': 'Get a flat ₹50 instant discount on all orders above ₹199. One-time use per customer.',
                'discount_type': 'flat',
                'discount_value': Decimal('50.00'),
                'min_order_amount': Decimal('199.00'),
                'max_discount_amount': Decimal('50.00'),
                'valid_from': now - timedelta(days=1),
                'valid_until': now + timedelta(days=180),
                'per_user_limit': 1,
                'is_first_order_only': False,
                'is_featured_offer': True,
                'is_active': True,
            },
            {
                'code': 'FOOD10',
                'title': '10% OFF Foodie Special',
                'description': 'Enjoy 10% off up to ₹150 on orders above ₹200 across all restaurants.',
                'discount_type': 'percent',
                'discount_value': Decimal('10.00'),
                'min_order_amount': Decimal('200.00'),
                'max_discount_amount': Decimal('150.00'),
                'valid_from': now - timedelta(days=1),
                'valid_until': now + timedelta(days=180),
                'per_user_limit': 1,
                'is_first_order_only': False,
                'is_featured_offer': False,
                'is_active': True,
            },
            {
                'code': 'MEAL20',
                'title': 'Mega Feast 20% OFF',
                'description': 'Save 20% up to ₹250 on family feasts and group orders above ₹500.',
                'discount_type': 'percent',
                'discount_value': Decimal('20.00'),
                'min_order_amount': Decimal('500.00'),
                'max_discount_amount': Decimal('250.00'),
                'valid_from': now - timedelta(days=1),
                'valid_until': now + timedelta(days=180),
                'per_user_limit': 1,
                'is_first_order_only': False,
                'is_featured_offer': True,
                'is_active': True,
            },
            {
                'code': 'FIRSTORDER',
                'title': '30% OFF First Order',
                'description': 'New to MealMet? Enjoy 30% off up to ₹200 on your very first order above ₹300!',
                'discount_type': 'percent',
                'discount_value': Decimal('30.00'),
                'min_order_amount': Decimal('300.00'),
                'max_discount_amount': Decimal('200.00'),
                'valid_from': now - timedelta(days=1),
                'valid_until': now + timedelta(days=365),
                'per_user_limit': 1,
                'is_first_order_only': True,
                'is_featured_offer': True,
                'is_active': True,
            },
            {
                'code': 'SAVE100',
                'title': 'Flat ₹100 Super Saver',
                'description': 'Unlock a massive flat ₹100 discount on every qualifying order above ₹499.',
                'discount_type': 'flat',
                'discount_value': Decimal('100.00'),
                'min_order_amount': Decimal('499.00'),
                'max_discount_amount': Decimal('100.00'),
                'valid_from': now - timedelta(days=1),
                'valid_until': now + timedelta(days=180),
                'per_user_limit': 1,
                'is_first_order_only': False,
                'is_featured_offer': True,
                'is_active': True,
            },
        ]
        for data in coupons_data:
            code = data.pop('code')
            Coupon.objects.update_or_create(code=code, defaults=data)

        self.stdout.write(self.style.SUCCESS('MealMet seed complete: 8 categories, 6 restaurants, 28+ dishes, 5 coupons!'))
