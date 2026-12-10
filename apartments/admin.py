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


class ComplainsAdmin(admin.ModelAdmin):
    list_display = ("apartament", "user", "status", "received_at")
    list_filter = ("apartament", "status")


admin.site.register(Complains, ComplainsAdmin)
admin.site.register(Package)
