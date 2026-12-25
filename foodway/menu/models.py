from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.templatetags.static import static
from django.utils.text import slugify


class FoodCategory(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    description = models.CharField(max_length=220, blank=True)
    icon_class = models.CharField(
        max_length=60,
        default='bi-egg-fried',
        help_text='Bootstrap Icons class name (e.g., bi-fire, bi-cup-straw).',
    )
    image = models.FileField(upload_to='categories/', blank=True, null=True)
    static_image = models.CharField(
        max_length=200,
        blank=True,
        help_text='Relative path under static/ (e.g., images/biryani.png).',
    )
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name_plural = 'Food Categories'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_image_url(self):
        if self.image:
            return self.image.url
        if self.static_image:
            return static(self.static_image)
        return static('images/biryani.png')


class Restaurant(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=130, unique=True, blank=True)
    tagline = models.CharField(max_length=160, blank=True)
    cuisines = models.CharField(max_length=200, help_text='Comma-separated cuisines, e.g. Biryani, North Indian')
    area = models.CharField(max_length=100, default='Indiranagar')
    rating = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        default=4.3,
        validators=[MinValueValidator(1.0), MaxValueValidator(5.0)],
    )
    delivery_time_mins = models.PositiveIntegerField(default=30)
    price_for_two = models.PositiveIntegerField(default=450)
    image = models.FileField(upload_to='restaurants/', blank=True, null=True)
    static_image = models.CharField(max_length=200, blank=True)
    offer_badge = models.CharField(max_length=60, blank=True, help_text='e.g. 20% OFF up to ₹150')
    is_bestseller = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_bestseller', '-rating', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_image_url(self):
        if self.image:
            return self.image.url
        if self.static_image:
            return static(self.static_image)
        return static('images/north_indian.png')


class FoodItem(models.Model):
    category = models.ForeignKey(FoodCategory, on_delete=models.CASCADE, related_name='food_items')
    restaurant = models.ForeignKey(
        Restaurant,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='food_items',
    )
    name = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    description = models.TextField(max_length=500)
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(1)],
    )
    original_price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        help_text='Optional higher MRP to show a crossed-out discount.',
    )
    rating = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        default=4.5,
        validators=[MinValueValidator(1.0), MaxValueValidator(5.0)],
    )
    review_count = models.PositiveIntegerField(default=48)
    prep_time_mins = models.PositiveIntegerField(default=25)
    image = models.FileField(upload_to='foods/', blank=True, null=True)
    static_image = models.CharField(max_length=200, blank=True)
    is_veg = models.BooleanField(default=True)
    is_bestseller = models.BooleanField(default=False)
    is_trending = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-is_trending', '-is_bestseller', '-rating', 'name']

    def __str__(self):
        return f"{self.name} (₹{self.price})"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)
            slug = base
            counter = 1
            while FoodItem.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_image_url(self):
        if self.image:
            return self.image.url
        if self.static_image:
            return static(self.static_image)
        return self.category.get_image_url()

    @property
    def discount_percent(self):
        if self.original_price and self.original_price > self.price:
            return int(round(((self.original_price - self.price) / self.original_price) * 100))
        return 0


class ContactMessage(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    subject = models.CharField(max_length=150)
    message = models.TextField(max_length=1500)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.subject} — {self.name}"
