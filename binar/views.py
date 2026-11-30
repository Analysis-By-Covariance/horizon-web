from allauth.account.views import SignupView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import TemplateView, View

from .forms import DaftarGuruForm
from .mixins import RoleRequiredMixin
from .roles import GURU, MURID, ORANG_TUA, role_url


class MasukView(TemplateView):
    template_name = "binar/masuk.html"

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(role_url(request.user) or "home")
        return super().get(request, *args, **kwargs)


class HalamanSayaView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return redirect(role_url(request.user) or "home")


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
