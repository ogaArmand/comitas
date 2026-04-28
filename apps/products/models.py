from django.db import models
import uuid


class ProductCategory(models.Model):
    id   = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)

    class Meta:
        verbose_name = 'Catégorie produit'
        verbose_name_plural = 'Catégories produits'
        ordering = ['name']

    def __str__(self):
        return self.name


class Product(models.Model):
    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    category    = models.ForeignKey(
        ProductCategory, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='products'
    )
    name        = models.CharField(max_length=200)
    slug        = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    features    = models.TextField(blank=True, help_text='Caractéristiques techniques')
    image       = models.ImageField(upload_to='products/', blank=True, null=True)
    price       = models.DecimalField(
        max_digits=12, decimal_places=2,
        null=True, blank=True, help_text='Prix en FCFA (optionnel)'
    )
    is_active   = models.BooleanField(default=True)
    order       = models.PositiveIntegerField(default=0)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Produit'
        verbose_name_plural = 'Produits'
        ordering = ['order', 'name']

    def __str__(self):
        return self.name
