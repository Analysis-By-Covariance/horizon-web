from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import FormView, TemplateView, View

from .. import layanan
from ..forms import (
    TambahMuridForm,
    TambahOrangTuaForm,
)
from ..mixins import RoleRequiredMixin
from ..roles import GURU, has_role
from .umum import HasilMixin, murid_lengkap


class GuruView(RoleRequiredMixin, TemplateView):
    template_name = "guru/guru.html"
    role = GURU

    def get_context_data(self, **kwargs):
        daftar = list(murid_lengkap().filter(guru=self.request.user))
        punya = {m.orang_tua_id for m in daftar}
        orang_tua = layanan.orang_tua_guru(self.request.user).select_related("sandi_awal")
        return super().get_context_data(
            daftar=daftar, tanpa_murid=[o for o in orang_tua if o.pk not in punya], **kwargs
        )


class TambahView(RoleRequiredMixin, TemplateView):
    template_name = "guru/tambah.html"
    role = GURU

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            ada_orang_tua=layanan.orang_tua_guru(self.request.user).exists(), **kwargs
        )


class TambahAkunView(RoleRequiredMixin, FormView):
    role = GURU

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "guru": self.request.user}

    def selesai(self, **akun):
        self.request.session["akun_baru"] = akun
        return redirect("akun_baru")


class TambahOrangTuaView(TambahAkunView):
    template_name = "guru/tambah_orang_tua.html"
    form_class = TambahOrangTuaForm

    def form_valid(self, form):
        orang_tua, baru = layanan.tambah_orang_tua(
            self.request.user, form.cleaned_data, form.pemilik
        )
        return self.selesai(
            jenis="orang_tua" if baru else "orang_tua_ada",
            nama=str(orang_tua),
            login=orang_tua.email,
            orang_tua=orang_tua.pk,
        )


class TambahMuridView(TambahAkunView):
    template_name = "guru/tambah_murid.html"
    form_class = TambahMuridForm

    def dispatch(self, request, *args, **kwargs):
        if has_role(request.user, GURU) and not layanan.orang_tua_guru(request.user).exists():
            return redirect("tambah")
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        return {"orang_tua": self.request.GET.get("orang_tua")}

    def form_valid(self, form):
        murid = layanan.tambah_murid(self.request.user, form.cleaned_data)
        return self.selesai(
            jenis="murid", nama=murid.nama, login=murid.login, wali=str(murid.orang_tua)
        )


class SandiOrangTuaView(RoleRequiredMixin, View):
    role = GURU

    def post(self, request, *args, **kwargs):
        orang_tua = get_object_or_404(layanan.orang_tua_guru(request.user), pk=kwargs["pk"])
        if not layanan.boleh_buat_sandi(request.user, orang_tua):
            raise PermissionDenied
        request.session["akun_baru"] = {
            "jenis": "sandi_orang_tua",
            "nama": str(orang_tua),
            "login": orang_tua.email,
            "sandi": layanan.sandi_baru(orang_tua),
        }
        return redirect("akun_baru")


class MuridGuruMixin(RoleRequiredMixin):
    role = GURU

    def get_murid(self):
        return get_object_or_404(murid_lengkap(), pk=self.kwargs["pk"], guru=self.request.user)


class AturMuridView(MuridGuruMixin, TemplateView):
    template_name = "guru/atur_murid.html"

    def get_context_data(self, **kwargs):
        murid = self.get_murid()
        return super().get_context_data(
            murid=murid,
            belum_ganti=layanan.belum_ganti(murid.orang_tua),
            boleh_sandi=layanan.boleh_buat_sandi(self.request.user, murid.orang_tua),
            **kwargs,
        )

    def post(self, request, *args, **kwargs):
        murid = self.get_murid()
        request.session["akun_baru"] = {
            "jenis": "sandi_murid",
            "nama": murid.nama,
            "login": murid.login,
            "sandi": layanan.sandi_baru(murid.user),
        }
        return redirect("akun_baru")


class AkunBaruView(RoleRequiredMixin, TemplateView):
    template_name = "guru/akun_baru.html"
    role = GURU

    def get(self, request, *args, **kwargs):
        akun = request.session.pop("akun_baru", None)
        if not akun:
            return redirect("guru")
        response = self.render_to_response(self.get_context_data(akun=akun))
        response["Cache-Control"] = "no-store"
        return response


class DetailMuridView(HasilMixin, MuridGuruMixin, TemplateView):
    tempat = "kelas"


class DetailOrangTuaView(MuridGuruMixin, TemplateView):
    template_name = "guru/detail_orang_tua.html"

    def get_context_data(self, **kwargs):
        murid = self.get_murid()
        if not murid.disetujui:
            raise Http404
        return super().get_context_data(murid=murid, **kwargs)
