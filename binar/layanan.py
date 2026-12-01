import secrets
import uuid

from allauth.utils import generate_unique_username
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import (
    HasilAspek,
    HubunganGuru,
    Latihan,
    Murid,
    Rekomendasi,
    SandiAwal,
    SesiLatihan,
    Skrining,
)
from .roles import MURID, ORANG_TUA
from .skrining import penilaian, saran

User = get_user_model()
KATA = [
    "apel", "awan", "bola", "buku", "bunga", "daun", "gajah", "hujan", "ikan", "jeruk",
    "kapal", "kelinci", "kucing", "kuda", "lampu", "mangga", "pelangi", "pensil", "pisang",
    "rumah", "rusa", "sepeda", "singa", "tas", "topi",
]


def sandi_acak():
    return f"{secrets.choice(KATA)}-{secrets.choice(KATA)}-{secrets.randbelow(9000) + 1000}"


def kode_baru():
    return uuid.uuid4()


def _grup(user, nama):
    user.groups.add(Group.objects.get_or_create(name=nama)[0])


def buat_akun(email, nama, sandi, grup):
    user = User.objects.create_user(
        generate_unique_username([email.split("@")[0], nama, "akun"]),
        email,
        sandi,
        display_name=nama,
    )
    _grup(user, grup)
    return user


def sandi_baru(user):
    sandi = sandi_acak()
    user.set_password(sandi)
    user.save(update_fields=["password"])
    return sandi


def belum_ganti(user):
    return SandiAwal.objects.filter(user=user).exists()


def boleh_buat_sandi(guru, orang_tua):
    return SandiAwal.objects.filter(user=orang_tua, guru=guru).exists()


def orang_tua_guru(guru):
    return (
        User.objects.filter(groups__name=ORANG_TUA)
        .filter(
            Q(pk__in=HubunganGuru.objects.filter(guru=guru).values("orang_tua"))
            | Q(pk__in=Murid.objects.filter(guru=guru).values("orang_tua"))
        )
        .order_by("display_name", "pk")
    )


def guru_orang_tua(orang_tua):
    return (
        User.objects.filter(
            Q(pk__in=HubunganGuru.objects.filter(orang_tua=orang_tua).values("guru"))
            | Q(pk__in=Murid.objects.filter(orang_tua=orang_tua).values("guru"))
        )
        .select_related("guru_profile")
        .order_by("display_name", "pk")
    )


@transaction.atomic
def tambah_orang_tua(guru, data, orang_tua=None):
    baru = orang_tua is None
    if baru:
        orang_tua = buat_akun(data["email"], data["nama"], data["sandi"], ORANG_TUA)
        SandiAwal.objects.create(user=orang_tua, guru=guru)
    HubunganGuru.objects.get_or_create(guru=guru, orang_tua=orang_tua)
    return orang_tua, baru


@transaction.atomic
def tambah_murid(guru, data):
    akun = buat_akun(data["email"], data["nama"], data["sandi"], MURID)
    return Murid.objects.create(
        user=akun,
        guru=guru,
        orang_tua=data["orang_tua"],
        nama=data["nama"],
        tanggal_lahir=data["tanggal_lahir"],
        kelas=data["kelas"],
        disetujui_guru=timezone.now(),
    )


def simpan_skrining(murid, isi):
    data = penilaian.baca(isi)
    hasil = penilaian.nilai(data, murid.usia, murid.izin_kamera)
    ada = Skrining.objects.filter(kode=data["kode"]).first()
    if ada:
        if ada.murid_id != murid.pk:
            raise penilaian.DataTidakValid
        return ada
    status = {str(h["aspek"]): str(h["status"]) for h in hasil}
    isi_saran, sumber, model = saran.pilih(murid.kelas, status)
    with transaction.atomic():
        skrining, baru = Skrining.objects.get_or_create(
            kode=data["kode"],
            defaults={
                "murid": murid,
                "saran": isi_saran,
                "saran_sumber": sumber,
                "saran_model": model,
                "versi": penilaian.VERSI,
            },
        )
        if baru:
            HasilAspek.objects.bulk_create(HasilAspek(skrining=skrining, **h) for h in hasil)
    if skrining.murid_id != murid.pk:
        raise penilaian.DataTidakValid
    return skrining


@transaction.atomic
def simpan_rekomendasi(skrining, guru, data, kirim):
    isi = {nama: data[nama] for nama in ("langkah", "tanggal", "catatan", "saran")}
    rekomendasi, _ = Rekomendasi.objects.update_or_create(
        skrining=skrining, defaults={"guru": guru, **isi}
    )
    if kirim or rekomendasi.dikirim:
        rekomendasi.dikirim = timezone.now()
        rekomendasi.dibaca = None
        rekomendasi.save(update_fields=["dikirim", "dibaca"])
    for game, target in data["latihan"].items():
        latihan = rekomendasi.latihan.filter(game=game).first()
        if target:
            Latihan.objects.update_or_create(
                rekomendasi=rekomendasi, game=game, defaults={"target": target, "aktif": True}
            )
        elif latihan and latihan.sesi.exists():
            latihan.aktif = False
            latihan.save(update_fields=["aktif"])
        elif latihan:
            latihan.delete()
    return rekomendasi


def latihan_murid(murid):
    rekomendasi = (
        Rekomendasi.objects.filter(skrining__murid=murid, dikirim__isnull=False)
        .order_by("-skrining__selesai", "-skrining__pk")
        .first()
    )
    if rekomendasi is None:
        return []
    return list(rekomendasi.latihan.filter(aktif=True).prefetch_related("sesi"))


def simpan_latihan(latihan, isi):
    data = penilaian.baca(isi)
    nilai = penilaian.hitung_latihan(data, latihan.game)
    sesi, _ = SesiLatihan.objects.get_or_create(
        kode=data["kode"], defaults={"latihan": latihan, **nilai}
    )
    if sesi.latihan_id != latihan.pk:
        raise penilaian.DataTidakValid
    return sesi


@transaction.atomic
def hapus_murid(murid):
    murid.user.delete()


@transaction.atomic
def lepas_orang_tua(guru, orang_tua):
    HubunganGuru.objects.filter(guru=guru, orang_tua=orang_tua).delete()
    baru = SandiAwal.objects.filter(user=orang_tua, guru=guru).exists()
    if baru and not orang_tua.guru_terhubung.exists() and not orang_tua.murid_orang_tua.exists():
        orang_tua.delete()
