from allauth.account.forms import SignupForm
from django import forms
from django.contrib.auth.models import Group
from django.db import transaction

from accounts.permissions import GURU

from .models import GuruProfile


class DaftarGuruForm(SignupForm):
    nama = forms.CharField(
        label="Nama Anda", max_length=150, widget=forms.TextInput(attrs={"autocomplete": "name"})
    )
    sekolah = forms.CharField(
        label="Nama sekolah",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "organization"}),
    )
    setuju = forms.BooleanField()

    field_order = ["nama", "sekolah", "email", "password1", "setuju"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs["placeholder"] = ""
        self.fields["password1"].label = "Kata sandi"
        self.fields["password1"].help_text = ""
        self.fields["password1"].widget.attrs["placeholder"] = "Minimal 8 karakter"

    def _get_signup_fields(self, kwargs):
        return {"email": {"required": True}, "password1": {"required": True}}

    @transaction.atomic
    def save(self, request):
        user = super().save(request)
        user.display_name = self.cleaned_data["nama"]
        user.save(update_fields=["display_name"])
        GuruProfile.objects.create(user=user, sekolah=self.cleaned_data["sekolah"])
        user.groups.add(Group.objects.get_or_create(name=GURU)[0])
        return user
