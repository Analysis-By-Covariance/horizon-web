from allauth.account.forms import SignupForm
from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.models import Group
from django.db import transaction
from django.utils import timezone

from .layanan import orang_tua_guru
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


def sandi_field(label):
    return forms.CharField(
        label=label,
        strip=False,
        max_length=128,
        widget=forms.PasswordInput(
            render_value=False,
            attrs={"autocomplete": "new-password", "placeholder": "Minimal 8 karakter"},
        ),
    )


class AkunForm(forms.Form):
    email = forms.EmailField(label="Email", widget=forms.EmailInput(attrs={"autocomplete": "off"}))
    sandi = sandi_field("Kata sandi")

    def clean_email(self):
        email = User.objects.normalize_email(self.cleaned_data["email"])
        if email.endswith(".invalid"):
            raise forms.ValidationError("Email ini tidak bisa dipakai.")
        self.pemilik = User.objects.filter(email=email).first()
        if self.pemilik and not self.boleh_dipakai(self.pemilik):
            raise forms.ValidationError("Email ini sudah dipakai akun lain.")
        return email

    def boleh_dipakai(self, user):
        return False

    def clean(self):
        data = super().clean()
        if data.get("sandi") and data.get("email") and self.pemilik is None:
            try:
                password_validation.validate_password(
                    data["sandi"], User(email=data["email"], display_name=data.get("nama", ""))
                )
            except forms.ValidationError as error:
                self.add_error("sandi", error)
        return data


class TambahOrangTuaForm(AkunForm):
    nama = forms.CharField(label="Nama orang tua", max_length=150)

    field_order = ["nama", "email", "sandi"]

    def __init__(self, *args, guru, **kwargs):
        super().__init__(*args, **kwargs)
        self.guru = guru
        self.fields["sandi"].required = False

    def boleh_dipakai(self, user):
        return user.groups.filter(name=ORANG_TUA).exists()

    def clean(self):
        data = super().clean()
        if data.get("email"):
            if self.pemilik is None and not data.get("sandi"):
                self.add_error("sandi", "Kata sandi wajib diisi untuk akun baru.")
            elif self.pemilik and orang_tua_guru(self.guru).filter(pk=self.pemilik.pk).exists():
                self.add_error("email", "Orang tua ini sudah ada di daftar Anda.")
        return data


class PilihOrangTua(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj} ({obj.email})"


class TambahMuridForm(AkunForm):
    orang_tua = PilihOrangTua(queryset=User.objects.none(), label="Orang tua", empty_label="Pilih orang tua")
    nama = forms.CharField(label="Nama murid", max_length=150)
    kelas = forms.TypedChoiceField(
        label="Kelas",
        coerce=int,
        choices=[("", "Pilih kelas")] + [(k, f"Kelas {k}") for k in range(1, 7)],
    )
    tanggal_lahir = forms.DateField(
        label="Tanggal lahir", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
    )
    setuju = forms.BooleanField()

    def __init__(self, *args, guru, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["orang_tua"].queryset = orang_tua_guru(guru)

    def clean_tanggal_lahir(self):
        lahir = self.cleaned_data["tanggal_lahir"]
        today = timezone.localdate()
        usia = today.year - lahir.year - ((today.month, today.day) < (lahir.month, lahir.day))
        if not 5 <= usia <= 13:
            raise forms.ValidationError("BINAR untuk murid SD, sekitar usia 6–12 tahun.")
        return lahir


class GantiSandiForm(SetPasswordForm):
    def clean_new_password1(self):
        sandi = self.cleaned_data["new_password1"]
        if self.user.check_password(sandi):
            raise forms.ValidationError("Pakai kata sandi yang berbeda dari kata sandi guru.")
        return sandi


class PersetujuanForm(forms.Form):
    setuju = forms.BooleanField()
    izin_kamera = forms.BooleanField(required=False)
