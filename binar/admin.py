from django.contrib import admin

from .models import (
    GuruProfile,
    HasilAspek,
    HubunganGuru,
    Latihan,
    Murid,
    Rekomendasi,
    SandiAwal,
    Skrining,
)


@admin.register(GuruProfile)
class GuruProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "sekolah")
    search_fields = ("user__username", "user__email", "sekolah")


@admin.register(Murid)
class MuridAdmin(admin.ModelAdmin):
    list_display = ("nama", "kelas", "guru", "orang_tua", "disetujui_guru", "disetujui_orang_tua")
    search_fields = ("nama", "user__username", "guru__email", "orang_tua__email")
    autocomplete_fields = ("user", "guru", "orang_tua")


class HasilAspekInline(admin.TabularInline):
    model = HasilAspek
    extra = 0
    can_delete = False
    readonly_fields = ("aspek", "status", "penjelasan", "tepat", "total", "durasi", "bantuan", "metrik")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Skrining)
class SkriningAdmin(admin.ModelAdmin):
    list_display = ("murid", "selesai", "saran_sumber", "versi")
    readonly_fields = ("murid", "kode", "selesai", "saran", "saran_sumber", "saran_model", "versi")
    inlines = (HasilAspekInline,)

    def has_add_permission(self, request):
        return False


@admin.register(SandiAwal)
class SandiAwalAdmin(admin.ModelAdmin):
    list_display = ("user", "guru")
    readonly_fields = ("user", "guru")

    def has_add_permission(self, request):
        return False


@admin.register(HubunganGuru)
class HubunganGuruAdmin(admin.ModelAdmin):
    list_display = ("guru", "orang_tua")
    autocomplete_fields = ("guru", "orang_tua")


class LatihanInline(admin.TabularInline):
    model = Latihan
    extra = 0


@admin.register(Rekomendasi)
class RekomendasiAdmin(admin.ModelAdmin):
    list_display = ("skrining", "guru", "langkah", "dikirim", "dibaca")
    readonly_fields = ("skrining", "guru", "saran", "dikirim", "dibaca")
    inlines = (LatihanInline,)

    def has_add_permission(self, request):
        return False
