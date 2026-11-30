import secrets

from allauth.utils import generate_unique_username
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import HasilAspek, HubunganGuru, Murid, SandiAwal, Skrining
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


def _grup(user, nama):
    user.groups.add(Group.objects.get_or_create(name=nama)[0])


def _buat_akun(email, nama, sandi, grup):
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


@transaction.atomic
def tambah_orang_tua(guru, data, orang_tua=None):
    baru = orang_tua is None
    if baru:
        orang_tua = _buat_akun(data["email"], data["nama"], data["sandi"], ORANG_TUA)
        SandiAwal.objects.create(user=orang_tua, guru=guru)
    HubunganGuru.objects.get_or_create(guru=guru, orang_tua=orang_tua)
    return orang_tua, baru


@transaction.atomic
def tambah_murid(guru, data):
    akun = _buat_akun(data["email"], data["nama"], data["sandi"], MURID)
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
