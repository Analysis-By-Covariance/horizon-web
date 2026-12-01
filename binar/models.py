from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class GuruProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="guru_profile"
    )
    sekolah = models.CharField(max_length=150)

    def __str__(self):
        return f"{self.user} ({self.sekolah})"


class HubunganGuru(models.Model):
    guru = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="orang_tua_terhubung"
    )
    orang_tua = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="guru_terhubung"
    )

    class Meta:
        verbose_name_plural = "hubungan guru"
        constraints = [
            models.UniqueConstraint(fields=["guru", "orang_tua"], name="binar_hubungan_guru_unik")
        ]

    def __str__(self):
        return f"{self.guru} - {self.orang_tua}"


class SandiAwal(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sandi_awal"
    )
    guru = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sandi_awal_dibuat"
    )

    class Meta:
        verbose_name_plural = "sandi awal"

    def __str__(self):
        return str(self.user)


class Murid(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="murid"
    )
    guru = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="murid_guru"
    )
    orang_tua = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="murid_orang_tua"
    )
    nama = models.CharField(max_length=150)
    tanggal_lahir = models.DateField()
    kelas = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(6)]
    )
    disetujui_guru = models.DateTimeField(null=True, blank=True)
    disetujui_orang_tua = models.DateTimeField(null=True, blank=True)
    izin_kamera = models.BooleanField(default=False)
    dibuat = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nama", "pk"]
        verbose_name_plural = "murid"

    def __str__(self):
        return self.nama

    @property
    def usia(self):
        today = timezone.localdate()
        born = self.tanggal_lahir
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))

    @property
    def login(self):
        email = self.user.email
        return self.user.username if email.endswith(".invalid") else email

    @property
    def disetujui(self):
        return bool(self.disetujui_guru and self.disetujui_orang_tua)

    @property
    def skrining_terakhir(self):
        return next(iter(self.skrining.all()), None)

    @property
    def rekomendasi_terakhir(self):
        return getattr(self.skrining_terakhir, "rekomendasi", None)

    @property
    def ada_hasil(self):
        return self.disetujui and self.skrining_terakhir is not None


class Skrining(models.Model):
    murid = models.ForeignKey(Murid, on_delete=models.CASCADE, related_name="skrining")
    kode = models.UUIDField(unique=True)
    selesai = models.DateTimeField(auto_now_add=True)
    saran = models.JSONField(default=dict, blank=True)
    saran_sumber = models.CharField(max_length=10, default="baku")
    saran_model = models.CharField(max_length=100, blank=True)
    versi = models.CharField(max_length=20)

    class Meta:
        ordering = ["-selesai", "-pk"]
        verbose_name_plural = "skrining"

    def __str__(self):
        return f"{self.murid} ({timezone.localtime(self.selesai):%d-%m-%Y})"


class HasilAspek(models.Model):
    class Aspek(models.TextChoices):
        PERHATIAN = "perhatian", "Perhatian"
        IMPULS = "impuls", "Kontrol impuls"
        MEMORI = "memori", "Memori"
        GERAK = "gerak", "Gerak tubuh"
        FLEKSIBEL = "fleksibel", "Fleksibilitas kognitif"

    class Status(models.TextChoices):
        SESUAI = "sesuai", "Sesuai usia"
        PERLU = "perlu", "Perlu perhatian"
        TIDAK_DINILAI = "tidak_dinilai", "Tidak dinilai"

    skrining = models.ForeignKey(Skrining, on_delete=models.CASCADE, related_name="hasil")
    aspek = models.CharField(max_length=10, choices=Aspek)
    status = models.CharField(max_length=15, choices=Status)
    penjelasan = models.TextField()
    tepat = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    durasi = models.PositiveIntegerField(default=0)
    bantuan = models.PositiveIntegerField(default=0)
    metrik = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["pk"]
        verbose_name_plural = "hasil aspek"
        constraints = [
            models.UniqueConstraint(fields=["skrining", "aspek"], name="binar_hasil_aspek_unik")
        ]

    def __str__(self):
        return f"{self.get_aspek_display()}: {self.get_status_display()}"


class Rekomendasi(models.Model):
    class Langkah(models.TextChoices):
        DAMPINGI = "dampingi", "Lanjutkan pendampingan di rumah dan sekolah"
        ULANG = "ulang", "Ulangi skrining"
        BERTEMU = "bertemu", "Bertemu guru di sekolah"
        AHLI = "ahli", "Konsultasi dengan psikolog atau dokter"

    skrining = models.OneToOneField(
        Skrining, on_delete=models.CASCADE, related_name="rekomendasi"
    )
    guru = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="rekomendasi"
    )
    langkah = models.CharField(max_length=10, choices=Langkah)
    tanggal = models.DateField(null=True, blank=True)
    saran = models.JSONField(default=dict, blank=True)
    catatan = models.TextField(blank=True, max_length=1000)
    dibuat = models.DateTimeField(auto_now_add=True)
    dikirim = models.DateTimeField(null=True, blank=True)
    dibaca = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "rekomendasi"

    def __str__(self):
        return f"Rekomendasi {self.skrining}"

    @property
    def status(self):
        if not self.dikirim:
            return "draf"
        return "dibaca" if self.dibaca else "terkirim"


class Latihan(models.Model):
    class Game(models.TextChoices):
        PERHATIAN = "perhatian", "Cari bintang"
        FLEKSIBEL = "fleksibel", "Sortir kartu"
        MEMORI = "memori", "Urutan kotak"

    rekomendasi = models.ForeignKey(
        Rekomendasi, on_delete=models.CASCADE, related_name="latihan"
    )
    game = models.CharField(max_length=10, choices=Game)
    target = models.PositiveSmallIntegerField(default=3)
    aktif = models.BooleanField(default=True)

    class Meta:
        ordering = ["pk"]
        verbose_name_plural = "latihan"
        constraints = [
            models.UniqueConstraint(fields=["rekomendasi", "game"], name="binar_latihan_unik")
        ]

    def __str__(self):
        return self.get_game_display()

    @property
    def selesai(self):
        return len(self.sesi.all())

    @property
    def terakhir(self):
        return next(iter(self.sesi.all()), None)

    @property
    def tuntas(self):
        return self.selesai >= self.target


class SesiLatihan(models.Model):
    latihan = models.ForeignKey(Latihan, on_delete=models.CASCADE, related_name="sesi")
    kode = models.UUIDField(unique=True)
    tepat = models.PositiveIntegerField()
    total = models.PositiveIntegerField()
    durasi = models.PositiveIntegerField(default=0)
    selesai = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-selesai", "-pk"]
        verbose_name_plural = "sesi latihan"

    def __str__(self):
        return f"{self.latihan} ({self.tepat}/{self.total})"
