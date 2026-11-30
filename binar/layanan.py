import secrets

from allauth.account.forms import ResetPasswordForm, default_token_generator
from allauth.account.utils import user_pk_to_url_str
from allauth.utils import generate_unique_username
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from . import penilaian, saran
from .models import HasilAspek, Murid, Skrining
from .roles import MURID, ORANG_TUA

User = get_user_model()
KATA = [
    "apel", "awan", "bola", "buku", "bunga", "daun", "gajah", "hujan", "ikan", "jeruk",
    "kapal", "kelinci", "kucing", "kuda", "lampu", "mangga", "pelangi", "pensil", "pisang",
    "rumah", "rusa", "sepeda", "singa", "tas", "topi",
]


def sandi_murid():
    return f"{secrets.choice(KATA)}-{secrets.choice(KATA)}-{secrets.randbelow(9000) + 1000}"


def sandi_baru(murid):
    sandi = sandi_murid()
    murid.user.set_password(sandi)
    murid.user.save(update_fields=["password"])
    return sandi


def _grup(user, nama):
    user.groups.add(Group.objects.get_or_create(name=nama)[0])


def belum_aktif(user):
    return not user.has_usable_password() and not user.socialaccount_set.exists()


@transaction.atomic
def tambah_murid(guru, data):
    orang_tua = User.objects.filter(email=User.objects.normalize_email(data["email_orang_tua"])).first()
    if orang_tua is None:
        email = data["email_orang_tua"]
        orang_tua = User(
            username=generate_unique_username([email, data["nama_orang_tua"], "orangtua"]),
            email=email,
            display_name=data["nama_orang_tua"],
        )
        orang_tua.set_unusable_password()
        orang_tua.save()
        _grup(orang_tua, ORANG_TUA)
    username = data["username_murid"]
    sandi = sandi_murid()
    akun = User.objects.create_user(
        username, f"{username}@murid.invalid", sandi, display_name=data["nama_murid"]
    )
    _grup(akun, MURID)
    murid = Murid.objects.create(
        user=akun,
        guru=guru,
        orang_tua=orang_tua,
        nama=data["nama_murid"],
        tanggal_lahir=data["tanggal_lahir"],
        kelas=data["kelas"],
        disetujui_guru=timezone.now(),
    )
    return murid, sandi


def undang_orang_tua(request, user):
    if not belum_aktif(user):
        return {"jenis": "aktif"}
    if settings.EMAIL_AKTIF:
        form = ResetPasswordForm({"email": user.email})
        if form.is_valid():
            form.save(request)
        return {"jenis": "email"}
    key = f"{user_pk_to_url_str(user)}-{default_token_generator.make_token(user)}"
    uid, token = key.split("-", 1)
    path = reverse("account_reset_password_from_key", kwargs={"uidb36": uid, "key": token})
    return {"jenis": "tautan", "tautan": request.build_absolute_uri(path)}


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
