import os
from datetime import date, timedelta
from getpass import getpass

from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import ProtectedError
from django.utils import timezone

from binar import layanan
from binar.models import GuruProfile, HubunganGuru, Murid, SesiLatihan, Skrining
from binar.roles import GURU, ORANG_TUA
from binar.skrining import contoh, saran

User = get_user_model()


def email(nama):
    return f"{nama}.contoh@example.com"


class Command(BaseCommand):
    help = "Mengisi data contoh: satu guru, dua orang tua, dan empat murid."

    def add_arguments(self, parser):
        parser.add_argument("--hapus", action="store_true", help="hapus data contoh")

    def handle(self, *args, **options):
        ada = User.objects.filter(email__endswith=".contoh@example.com")
        if options["hapus"]:
            try:
                with transaction.atomic():
                    ada.filter(murid__isnull=False).delete()
                    ada.all().delete()
            except ProtectedError:
                raise CommandError("Hapus dulu murid lain yang ditambahkan ke akun contoh.") from None
            self.stdout.write("Data contoh dihapus.")
            return
        if ada.exists():
            raise CommandError("Data contoh sudah ada. Pakai --hapus untuk menghapusnya dulu.")
        sandi = os.environ.get("SANDI_CONTOH") or getpass("Kata sandi semua akun contoh: ")
        try:
            password_validation.validate_password(sandi)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from None
        with transaction.atomic():
            self.isi(sandi)
        for nama in ("guru", "adi", "sinta", "bima"):
            self.stdout.write(email(nama))

    def isi(self, sandi):
        guru = layanan.buat_akun(email("guru"), "Bu Rina", sandi, GURU)
        GuruProfile.objects.create(user=guru, sekolah="SD Contoh 1")
        adi = layanan.buat_akun(email("adi"), "Pak Adi", sandi, ORANG_TUA)
        sinta = layanan.buat_akun(email("sinta"), "Bu Sinta", sandi, ORANG_TUA)
        HubunganGuru.objects.bulk_create(
            HubunganGuru(guru=guru, orang_tua=o) for o in (adi, sinta)
        )
        tahun = timezone.localdate().year
        murid = {}
        for nama, kelas, orang_tua in [
            ("Bima", 2, adi), ("Sari", 1, adi), ("Doni", 3, sinta), ("Naya", 2, sinta),
        ]:
            murid[nama] = layanan.tambah_murid(guru, {
                "nama": nama,
                "kelas": kelas,
                "email": email(nama.lower()),
                "sandi": sandi,
                "orang_tua": orang_tua,
                "tanggal_lahir": date(tahun - 6 - kelas, 3, 1),
            })
        Murid.objects.filter(guru=guru).exclude(nama="Naya").update(
            disetujui_orang_tua=timezone.now()
        )
        Murid.objects.filter(pk=murid["Bima"].pk).update(izin_kamera=True)
        murid["Bima"].izin_kamera = True

        lama = layanan.simpan_skrining(
            murid["Bima"],
            contoh.permainan(terlewat=16, salah=8, kartu_salah=5, rentang=2, kamera=contoh.KAMERA),
        )
        Skrining.objects.filter(pk=lama.pk).update(selesai=timezone.now() - timedelta(days=60))
        baru = layanan.simpan_skrining(
            murid["Bima"],
            contoh.permainan(terlewat=14, salah=3, kartu_salah=1, rentang=2, kamera=contoh.KAMERA),
        )
        layanan.simpan_skrining(murid["Sari"], contoh.permainan(terlewat=3, salah=7))
        rekomendasi = layanan.simpan_rekomendasi(baru, guru, {
            "langkah": "bertemu",
            "tanggal": timezone.localdate() + timedelta(days=7),
            "catatan": "Bima lebih tenang setelah istirahat pendek. Di rumah, coba belajar 10 menit lalu istirahat.",
            "saran": saran.baku(["perhatian", "memori"]),
            "latihan": {"perhatian": 3, "fleksibel": 0, "memori": 3},
        }, kirim=True)
        for latihan, jumlah in zip(rekomendasi.latihan.all(), (2, 1), strict=True):
            for n in range(jumlah):
                SesiLatihan.objects.create(
                    latihan=latihan, kode=layanan.kode_baru(), tepat=13 + n, total=18, durasi=40
                )
