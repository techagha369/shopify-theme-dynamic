from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
User = settings.AUTH_USER_MODEL

class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: abstract = True

class Store(TimeStamped):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='stores')
    name = models.CharField(max_length=160)
    domain = models.CharField(max_length=160, unique=True)
    currency = models.CharField(max_length=8, default='PKR')
    class Meta: indexes = [models.Index(fields=['owner','name'])]
    def __str__(self): return self.name

class Collection(TimeStamped):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='collections')
    title = models.CharField(max_length=160); slug = models.SlugField(max_length=160)
    description = models.TextField(blank=True); published = models.BooleanField(default=True, db_index=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['store','slug'], name='uniq_collection_slug')]
        indexes = [models.Index(fields=['store','published'])]
    def __str__(self): return self.title

class Product(TimeStamped):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='products')
    collection = models.ForeignKey(Collection, on_delete=models.SET_NULL, null=True, blank=True, related_name='products')
    title = models.CharField(max_length=200); slug = models.SlugField(max_length=200)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    image = models.ImageField(upload_to='products/', null=True, blank=True)
    published = models.BooleanField(default=True, db_index=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['store','slug'], name='uniq_product_slug'),
                       models.CheckConstraint(condition=models.Q(price__gte=0), name='product_price_nonneg')]
        indexes = [models.Index(fields=['store','published','title'])]
    def __str__(self): return self.title

class Variant(TimeStamped):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
    title = models.CharField(max_length=120); sku = models.CharField(max_length=80)
    price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    stock = models.PositiveIntegerField(default=0)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['product','sku'], name='uniq_variant_sku')]
        indexes = [models.Index(fields=['product','sku'])]
    def __str__(self): return f'{self.product} - {self.title}'

class Cart(TimeStamped):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='carts')
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='carts')
    class Meta: constraints = [models.UniqueConstraint(fields=['user','store'], name='uniq_cart_user_store')]
    @property
    def total(self):
        return sum((i.variant.price * i.quantity for i in self.items.select_related('variant')), start=0)

class CartItem(TimeStamped):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    variant = models.ForeignKey(Variant, on_delete=models.CASCADE, related_name='cart_items')
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    class Meta:
        constraints = [models.UniqueConstraint(fields=['cart','variant'], name='uniq_cart_item'),
                       models.CheckConstraint(condition=models.Q(quantity__gte=1), name='cart_qty_min1')]

class Section(TimeStamped):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='sections')
    type = models.CharField(max_length=80); title = models.CharField(max_length=200, blank=True)
    position = models.PositiveIntegerField(default=0, db_index=True)
    settings = models.JSONField(default=dict, blank=True); published = models.BooleanField(default=True)
    class Meta: ordering = ['position','id']

class Block(TimeStamped):
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='blocks')
    type = models.CharField(max_length=80); text = models.TextField(blank=True)
    position = models.PositiveIntegerField(default=0, db_index=True)
    settings = models.JSONField(default=dict, blank=True)
    class Meta: ordering = ['position','id']

class Menu(TimeStamped):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='menus')
    title = models.CharField(max_length=120); handle = models.SlugField(max_length=120)
    class Meta: constraints = [models.UniqueConstraint(fields=['store','handle'], name='uniq_menu_handle')]

class MenuItem(TimeStamped):
    menu = models.ForeignKey(Menu, on_delete=models.CASCADE, related_name='items')
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='children')
    title = models.CharField(max_length=120); url = models.CharField(max_length=300)
    position = models.PositiveIntegerField(default=0)
    class Meta: ordering = ['position','id']

class ThemeSetting(TimeStamped):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='theme_settings')
    key = models.CharField(max_length=120); value = models.JSONField(default=dict, blank=True)
    class Meta: constraints = [models.UniqueConstraint(fields=['store','key'], name='uniq_theme_key')]

class Page(TimeStamped):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='pages')
    title = models.CharField(max_length=200); slug = models.SlugField(max_length=200)
    body = models.TextField(blank=True); published = models.BooleanField(default=True, db_index=True)
    class Meta: constraints = [models.UniqueConstraint(fields=['store','slug'], name='uniq_page_slug')]

class BlogPost(TimeStamped):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='blog_posts')
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='blog_posts')
    title = models.CharField(max_length=220); slug = models.SlugField(max_length=220)
    body = models.TextField(blank=True); published = models.BooleanField(default=True, db_index=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['store','slug'], name='uniq_post_slug')]
        ordering = ['-created_at']

class Review(TimeStamped):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField(blank=True); approved = models.BooleanField(default=False, db_index=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['product','customer'], name='uniq_review_per_customer'),
                       models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name='review_rating_1_5')]

class ContactMessage(TimeStamped):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='contact_messages')
    name = models.CharField(max_length=120); email = models.EmailField()
    message = models.TextField(); is_read = models.BooleanField(default=False, db_index=True)
    class Meta: ordering = ['-created_at']
