from django.contrib import admin

from .models import GuruProfile


@admin.register(GuruProfile)
class GuruProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "sekolah")
    search_fields = ("user__username", "user__email", "sekolah")
