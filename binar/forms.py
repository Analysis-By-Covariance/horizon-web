from allauth.account.forms import SignupForm
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.validators import RegexValidator
from django.db import transaction
from django.utils import timezone

from .models import GuruProfile
from .roles import GURU, ORANG_TUA

User = get_user_model()


class DataGuruForm(forms.Form):
    nama = forms.CharField(
        label="Nama Anda", max_length=150, widget=forms.TextInput(attrs={"autocomplete": "name"})
    )
    sekolah = forms.CharField(
        label="Nama sekolah",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "organization"}),
    )
    setuju = forms.BooleanField()

    def save_guru(self, user):
        user.display_name = self.cleaned_data["nama"]
        user.save(update_fields=["display_name"])
        GuruProfile.objects.update_or_create(
            user=user, defaults={"sekolah": self.cleaned_data["sekolah"]}
        )
        user.groups.add(Group.objects.get_or_create(name=GURU)[0])


class DaftarGuruForm(DataGuruForm, SignupForm):
    field_order = ["nama", "sekolah", "email", "password1", "setuju"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields.pop("username", None)
        self.fields.pop("password2", None)
        self.fields["email"].widget.attrs["placeholder"] = ""
        self.fields["password1"].label = "Kata sandi"
        self.fields["password1"].help_text = ""
        self.fields["password1"].widget.attrs["placeholder"] = "Minimal 8 karakter"

    @transaction.atomic
    def save(self, request):
        user = super().save(request)
        self.save_guru(user)
        return user


class TambahMuridForm(forms.Form):
    nama_murid = forms.CharField(label="Nama murid", max_length=150)
    kelas = forms.TypedChoiceField(
        label="Kelas", coerce=int, choices=[(k, f"Kelas {k}") for k in range(1, 7)]
    )
    tanggal_lahir = forms.DateField(
        label="Tanggal lahir murid", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
    )
    username_murid = forms.CharField(
        label="Username murid",
        min_length=3,
        max_length=30,
        validators=[RegexValidator(r"^[a-z0-9._-]+$", "Pakai huruf, angka, titik, garis, tanpa spasi.")],
        widget=forms.TextInput(attrs={"autocomplete": "off", "placeholder": "Contoh: bima.sd1"}),
    )
    nama_orang_tua = forms.CharField(label="Nama orang tua", max_length=150)
    email_orang_tua = forms.EmailField(label="Email orang tua")
    setuju = forms.BooleanField()

    def clean_tanggal_lahir(self):
        lahir = self.cleaned_data["tanggal_lahir"]
        today = timezone.localdate()
        usia = today.year - lahir.year - ((today.month, today.day) < (lahir.month, lahir.day))
        if not 5 <= usia <= 13:
            raise forms.ValidationError("BINAR untuk murid SD, sekitar usia 6–12 tahun.")
        return lahir

    def clean_username_murid(self):
        username = self.cleaned_data["username_murid"]
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Username ini sudah dipakai.")
        return username

    def clean_email_orang_tua(self):
        email = User.objects.normalize_email(self.cleaned_data["email_orang_tua"])
        if email.endswith(".invalid"):
            raise forms.ValidationError("Email ini tidak bisa dipakai.")
        user = User.objects.filter(email=email).first()
        if user and not user.groups.filter(name=ORANG_TUA).exists():
            raise forms.ValidationError("Email ini sudah dipakai akun lain.")
        return email


class PersetujuanForm(forms.Form):
    setuju = forms.BooleanField()
    izin_kamera = forms.BooleanField(required=False)
