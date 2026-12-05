from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class AllocationUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (('Allocation access', {'fields': ('is_student',)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (('Allocation access', {'fields': ('is_student',)}),)
