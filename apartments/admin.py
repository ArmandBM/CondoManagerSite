from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apartments.models import Apartment, User, Complains, Package

# Register your models here.
admin.site.register(Apartment)

class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Apartment", {"fields": ("apartament",)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Apartment", {"fields": ("apartament",)}),
    )
        
admin.site.register(User, CustomUserAdmin)
@admin.register(Complains)
class ComplainsAdmin(admin.ModelAdmin):
    list_display = ("apartment", "user", "status", "received_at")
    list_filter = ("apartment", "status")
admin.site.register(Package)
