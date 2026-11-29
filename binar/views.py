from allauth.account.views import SignupView
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import TemplateView

from accounts.permissions import GURU, MURID, ORANG_TUA

from .forms import DaftarGuruForm
from .mixins import RoleRequiredMixin
from .roles import role_url


class MasukView(TemplateView):
    template_name = "binar/masuk.html"

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(role_url(request.user) or "home")
        return super().get(request, *args, **kwargs)


class DaftarGuruView(SignupView):
    template_name = "binar/daftar.html"
    form_class = DaftarGuruForm
    success_url = reverse_lazy("guru")


class SignupRedirectView(SignupView):
    def get(self, request, *args, **kwargs):
        return redirect("daftar")


class GuruView(RoleRequiredMixin, TemplateView):
    template_name = "binar/guru.html"
    role = GURU


class OrangTuaView(RoleRequiredMixin, TemplateView):
    template_name = "binar/orang_tua.html"
    role = ORANG_TUA


class MuridView(RoleRequiredMixin, TemplateView):
    template_name = "binar/murid.html"
    role = MURID
