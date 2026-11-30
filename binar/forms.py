from allauth.account.forms import SignupForm
from django import forms
from django.contrib.auth.models import Group
from django.db import transaction

from .models import GuruProfile
from .roles import GURU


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
