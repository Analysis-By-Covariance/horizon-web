from allauth.account.views import SignupView
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import FormView, TemplateView, View

from .. import layanan
from ..forms import (
    DaftarGuruForm,
    DataGuruForm,
    GantiSandiForm,
)
from ..models import SandiAwal
from ..roles import GURU, PERAN, has_role, landing_url, needs_teacher_data, role_name


class MasukView(TemplateView):
    template_name = "akun/masuk.html"

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(landing_url(request.user))
        return super().get(request, *args, **kwargs)


class HalamanSayaView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        user, peran = request.user, request.GET.get("peran")
        grup = PERAN.get(peran)
        calon_guru = grup == GURU and needs_teacher_data(user)
        if grup and not has_role(user, grup) and not calon_guru:
            akun = role_name(user) or "lain"
            logout(request)
            return redirect(f"{reverse('account_login')}?peran={peran}&akun={akun}")
        return redirect(landing_url(user))


class GantiSandiView(LoginRequiredMixin, FormView):
    template_name = "akun/ganti_sandi.html"
    form_class = GantiSandiForm
    success_url = reverse_lazy("halaman_saya")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not layanan.belum_ganti(request.user):
            return redirect("halaman_saya")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "user": self.request.user}

    @transaction.atomic
    def form_valid(self, form):
        user = form.save()
        SandiAwal.objects.filter(user=user).delete()
        update_session_auth_hash(self.request, user)
        return super().form_valid(form)


class DaftarGuruView(SignupView):
    template_name = "akun/daftar.html"
    form_class = DaftarGuruForm
    success_url = reverse_lazy("guru")

    def get_authenticated_redirect_url(self):
        return landing_url(self.request.user)


class LengkapiGuruView(LoginRequiredMixin, FormView):
    template_name = "akun/lengkapi_guru.html"
    form_class = DataGuruForm
    success_url = reverse_lazy("guru")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not needs_teacher_data(request.user):
            return redirect(landing_url(request.user))
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        return {"nama": self.request.user.display_name}

    @transaction.atomic
    def form_valid(self, form):
        form.save_guru(self.request.user)
        return super().form_valid(form)


class SignupRedirectView(SignupView):
    def get(self, request, *args, **kwargs):
        return redirect("daftar")
