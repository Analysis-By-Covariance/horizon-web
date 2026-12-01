from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import FormView, TemplateView, View

from .. import layanan
from ..forms import RekomendasiForm, TambahMuridForm, TambahOrangTuaForm, UbahMuridForm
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

    def form_valid(self, form):
        try:
            return self.simpan(form)
        except IntegrityError:
            form.add_error("email", "Email ini sudah dipakai akun lain.")
            return self.form_invalid(form)

    def selesai(self, **akun):
        self.request.session["akun_baru"] = akun
        return redirect("akun_baru")


class TambahOrangTuaView(TambahAkunView):
    template_name = "guru/tambah_orang_tua.html"
    form_class = TambahOrangTuaForm

    def simpan(self, form):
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

    def simpan(self, form):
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


class UbahMuridView(MuridGuruMixin, FormView):
    template_name = "guru/ubah_murid.html"
    form_class = UbahMuridForm

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "instance": self.get_murid()}

    def form_valid(self, form):
        murid = form.save()
        murid.user.display_name = murid.nama
        murid.user.save(update_fields=["display_name"])
        return redirect("atur_murid", pk=murid.pk)


class HapusMuridView(MuridGuruMixin, TemplateView):
    template_name = "guru/hapus.html"

    def get_context_data(self, **kwargs):
        murid = self.get_murid()
        return super().get_context_data(
            nama=murid.nama,
            pesan="Akun murid, hasil skrining, rekomendasi, dan latihannya akan dihapus.",
            batal=reverse("atur_murid", args=[murid.pk]),
            **kwargs,
        )

    def post(self, request, *args, **kwargs):
        layanan.hapus_murid(self.get_murid())
        return redirect("guru")


class HapusOrangTuaView(RoleRequiredMixin, TemplateView):
    template_name = "guru/hapus.html"
    role = GURU

    def get_orang_tua(self):
        orang_tua = get_object_or_404(
            layanan.orang_tua_guru(self.request.user), pk=self.kwargs["pk"]
        )
        if orang_tua.murid_orang_tua.filter(guru=self.request.user).exists():
            raise Http404
        return orang_tua

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            nama=str(self.get_orang_tua()),
            pesan="Orang tua ini akan dihapus dari daftar Anda.",
            batal=reverse("guru"),
            **kwargs,
        )

    def post(self, request, *args, **kwargs):
        layanan.lepas_orang_tua(request.user, self.get_orang_tua())
        return redirect("guru")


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


class RekomendasiView(MuridGuruMixin, FormView):
    template_name = "guru/rekomendasi.html"
    form_class = RekomendasiForm

    def dispatch(self, request, *args, **kwargs):
        if has_role(request.user, GURU):
            self.murid = self.get_murid()
            if not self.murid.disetujui:
                raise Http404
            self.skrining = get_object_or_404(
                self.murid.skrining.select_related("rekomendasi").prefetch_related("hasil"),
                pk=kwargs["skrining"],
            )
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "skrining": self.skrining}

    def get_context_data(self, **kwargs):
        rekomendasi = getattr(self.skrining, "rekomendasi", None)
        return super().get_context_data(
            murid=self.murid,
            skrining=self.skrining,
            terkirim=bool(rekomendasi and rekomendasi.dikirim),
            **kwargs,
        )

    def form_valid(self, form):
        layanan.simpan_rekomendasi(
            self.skrining, self.request.user, form.cleaned_data, "kirim" in self.request.POST
        )
        url = reverse("detail_murid", args=[self.murid.pk])
        return redirect(f"{url}?skrining={self.skrining.pk}")


class DetailOrangTuaView(MuridGuruMixin, TemplateView):
    template_name = "guru/detail_orang_tua.html"

    def get_context_data(self, **kwargs):
        murid = self.get_murid()
        if not murid.disetujui:
            raise Http404
        return super().get_context_data(murid=murid, **kwargs)
