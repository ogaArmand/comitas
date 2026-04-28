from django.contrib import admin
from .models import Product, ProductCategory


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display   = ['name', 'category', 'price', 'is_active', 'order']
    list_filter    = ['is_active', 'category']
    list_editable  = ['is_active', 'order']
    search_fields  = ['name', 'description']
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields= ['created_at']
