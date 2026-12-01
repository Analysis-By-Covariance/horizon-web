from allauth.account.forms import SignupForm
from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.models import Group
from django.db import transaction
from django.utils import timezone

from .layanan import orang_tua_guru
from .models import GuruProfile, HasilAspek, Latihan, Murid, Rekomendasi
from .roles import GURU, ORANG_TUA
from .skrining.saran import DAFTAR, TEMPAT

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


def cek_usia(lahir):
    today = timezone.localdate()
    usia = today.year - lahir.year - ((today.month, today.day) < (lahir.month, lahir.day))
    if not 5 <= usia <= 13:
        raise forms.ValidationError("BINAR untuk murid SD, sekitar usia 6–12 tahun.")
    return lahir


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
        return cek_usia(self.cleaned_data["tanggal_lahir"])


class GantiSandiForm(SetPasswordForm):
    def clean_new_password1(self):
        sandi = self.cleaned_data["new_password1"]
        if self.user.check_password(sandi):
            raise forms.ValidationError("Pakai kata sandi yang berbeda dari kata sandi guru.")
        return sandi


class PersetujuanForm(forms.Form):
    setuju = forms.BooleanField()
    izin_kamera = forms.BooleanField(required=False)


class UbahMuridForm(forms.ModelForm):
    kelas = forms.TypedChoiceField(
        label="Kelas", coerce=int, choices=[(k, f"Kelas {k}") for k in range(1, 7)]
    )

    class Meta:
        model = Murid
        fields = ["nama", "kelas", "tanggal_lahir"]
        labels = {"nama": "Nama murid", "tanggal_lahir": "Tanggal lahir"}
        widgets = {"tanggal_lahir": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def clean_tanggal_lahir(self):
        return cek_usia(self.cleaned_data["tanggal_lahir"])


ASPEK_LATIHAN = {
    "perhatian": ("perhatian", "impuls"),
    "fleksibel": ("fleksibel",),
    "memori": ("memori",),
}


class RekomendasiForm(forms.Form):
    langkah = forms.ChoiceField(
        label="Langkah berikutnya", choices=Rekomendasi.Langkah.choices, widget=forms.RadioSelect
    )
    tanggal = forms.DateField(
        label="Tanggal (boleh dikosongkan)",
        required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )
    catatan = forms.CharField(
        label="Catatan untuk orang tua",
        required=False,
        max_length=1000,
        widget=forms.Textarea(
            attrs={"rows": 5, "placeholder": "Contoh: Bima lebih tenang setelah istirahat pendek."}
        ),
    )

    def __init__(self, *args, skrining, **kwargs):
        self.skrining = skrining
        hasil = skrining.hasil.all()
        self.perlu = [h.aspek for h in hasil if h.status == HasilAspek.Status.PERLU]
        kwargs["initial"] = {**self.nilai_awal(), **kwargs.get("initial", {})}
        super().__init__(*args, **kwargs)
        for aspek, isi in DAFTAR.items():
            for tempat in TEMPAT:
                self.fields[f"{tempat}_{aspek}"] = forms.MultipleChoiceField(
                    required=False,
                    choices=list(isi[tempat].items()),
                    widget=forms.CheckboxSelectMultiple,
                )
        for game, nama in Latihan.Game.choices:
            self.fields[f"latihan_{game}"] = forms.TypedChoiceField(
                label=nama,
                coerce=int,
                choices=[(0, "Tidak perlu"), (3, "3 kali"), (5, "5 kali"), (7, "7 kali")],
            )

    def nilai_awal(self):
        lama = getattr(self.skrining, "rekomendasi", None)
        saran = lama.saran if lama else self.skrining.saran
        awal = {
            f"{tempat}_{aspek}": saran.get(tempat, {}).get(aspek, [])
            for tempat in TEMPAT
            for aspek in DAFTAR
        }
        if lama:
            target = {x.game: x.target for x in lama.latihan.filter(aktif=True)}
            awal |= {"langkah": lama.langkah, "tanggal": lama.tanggal, "catatan": lama.catatan}
            awal |= {f"latihan_{g}": target.get(g, 0) for g in ASPEK_LATIHAN}
        else:
            langkah = Rekomendasi.Langkah
            awal["langkah"] = (langkah.DAMPINGI, langkah.BERTEMU, langkah.AHLI)[min(len(self.perlu), 2)]
            awal |= {
                f"latihan_{g}": 3 if set(aspek) & set(self.perlu) else 0
                for g, aspek in ASPEK_LATIHAN.items()
            }
        return awal

    def kelompok(self):
        nama = dict(HasilAspek.Aspek.choices)
        urut = sorted(DAFTAR, key=lambda a: a not in self.perlu)
        return [
            {
                "nama": nama[a],
                "perlu": a in self.perlu,
                "kelas": self[f"kelas_{a}"],
                "rumah": self[f"rumah_{a}"],
            }
            for a in urut
        ]

    def latihan(self):
        return [self[f"latihan_{g}"] for g in ASPEK_LATIHAN]

    def clean_tanggal(self):
        tanggal = self.cleaned_data["tanggal"]
        lama = getattr(self.skrining, "rekomendasi", None)
        if tanggal and tanggal < timezone.localdate() and tanggal != getattr(lama, "tanggal", None):
            raise forms.ValidationError("Pilih hari ini atau setelahnya.")
        return tanggal

    def clean(self):
        data = super().clean()
        data["saran"] = {
            tempat: {a: data[f"{tempat}_{a}"] for a in DAFTAR if data.get(f"{tempat}_{a}")}
            for tempat in TEMPAT
        }
        data["latihan"] = {g: data.get(f"latihan_{g}") or 0 for g in ASPEK_LATIHAN}
        isi = [*data["saran"].values(), any(data["latihan"].values()), (data.get("catatan") or "").strip()]
        if not any(isi):
            raise forms.ValidationError("Pilih minimal satu saran atau latihan, atau tulis catatan.")
        return data
