from allauth.account.views import SignupView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import FormView, TemplateView, View

from .forms import DaftarGuruForm, DataGuruForm
from .mixins import RoleRequiredMixin
from .roles import GURU, MURID, ORANG_TUA, landing_url, needs_teacher_data


class MasukView(TemplateView):
    template_name = "binar/masuk.html"

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(landing_url(request.user))
        return super().get(request, *args, **kwargs)


class HalamanSayaView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return redirect(landing_url(request.user))


class DaftarGuruView(SignupView):
    template_name = "binar/daftar.html"
    form_class = DaftarGuruForm
    success_url = reverse_lazy("guru")


class LengkapiGuruView(LoginRequiredMixin, FormView):
    template_name = "binar/lengkapi_guru.html"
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


class GuruView(RoleRequiredMixin, TemplateView):
    template_name = "binar/guru.html"
    role = GURU


class DetailMuridView(RoleRequiredMixin, TemplateView):
    template_name = "binar/detail_murid.html"
    role = GURU
    contoh_murid = (1, 2, 5)

    def get_context_data(self, **kwargs):
        if kwargs["nomor"] not in self.contoh_murid:
            raise Http404
        return super().get_context_data(**kwargs)


class DetailOrangTuaView(RoleRequiredMixin, TemplateView):
    template_name = "binar/detail_orang_tua.html"
    role = GURU
    contoh_orang_tua = (1, 2, 3, 5)

    def get_context_data(self, **kwargs):
        if kwargs["nomor"] not in self.contoh_orang_tua:
            raise Http404
        return super().get_context_data(
            ada_hasil=kwargs["nomor"] in DetailMuridView.contoh_murid, **kwargs
        )


class OrangTuaView(RoleRequiredMixin, TemplateView):
    template_name = "binar/orang_tua.html"
    role = ORANG_TUA


class MuridView(RoleRequiredMixin, TemplateView):
    template_name = "binar/murid.html"
    role = MURID
