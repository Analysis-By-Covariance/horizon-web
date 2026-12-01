from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.generic import TemplateView

from .. import layanan
from ..forms import PersetujuanForm
from ..mixins import RoleRequiredMixin, SandiSendiriMixin
from ..roles import ORANG_TUA
from .umum import HasilMixin, murid_lengkap


class OrangTuaView(RoleRequiredMixin, TemplateView):
    template_name = "orang_tua/orang_tua.html"
    role = ORANG_TUA

    def get_context_data(self, **kwargs):
        daftar = list(murid_lengkap().filter(orang_tua=self.request.user))
        return super().get_context_data(
            anak=[m for m in daftar if m.disetujui],
            menunggu=[m for m in daftar if not m.disetujui],
            email_guru=",".join(g.email for g in layanan.guru_orang_tua(self.request.user)),
            **kwargs,
        )


class MuridOrangTuaMixin(RoleRequiredMixin):
    role = ORANG_TUA

    def get_murid(self):
        return get_object_or_404(murid_lengkap(), pk=self.kwargs["pk"], orang_tua=self.request.user)


class DetailAnakView(HasilMixin, MuridOrangTuaMixin, TemplateView):
    tempat = "rumah"

    def boleh_lihat(self, rekomendasi):
        if rekomendasi.dikirim and not rekomendasi.dibaca:
            rekomendasi.dibaca = timezone.now()
            rekomendasi.save(update_fields=["dibaca"])
        return rekomendasi.dikirim is not None


class HapusHasilView(MuridOrangTuaMixin, TemplateView):
    template_name = "orang_tua/hapus_hasil.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(murid=self.get_murid(), **kwargs)

    def post(self, request, *args, **kwargs):
        self.get_murid().skrining.all().delete()
        return redirect("perjanjian", pk=self.kwargs["pk"])


class ProfilGuruView(RoleRequiredMixin, TemplateView):
    template_name = "orang_tua/profil_guru.html"
    role = ORANG_TUA

    def get_context_data(self, **kwargs):
        anak = {}
        for m in self.request.user.murid_orang_tua.all():
            anak.setdefault(m.guru_id, []).append(m.nama)
        guru = layanan.guru_orang_tua(self.request.user)
        return super().get_context_data(
            guru=[(g, getattr(g, "guru_profile", None), anak.get(g.pk)) for g in guru], **kwargs
        )


class PerjanjianView(SandiSendiriMixin, TemplateView):
    template_name = "orang_tua/perjanjian.html"

    def get_murid(self):
        user = self.request.user
        return get_object_or_404(
            murid_lengkap().filter(Q(guru=user) | Q(orang_tua=user)), pk=self.kwargs["pk"]
        )

    def get_context_data(self, **kwargs):
        murid = self.get_murid()
        kwargs.setdefault("form", PersetujuanForm(initial={"izin_kamera": murid.izin_kamera}))
        return super().get_context_data(
            murid=murid,
            sebagai_orang_tua=murid.orang_tua_id == self.request.user.pk,
            **kwargs,
        )

    def post(self, request, *args, **kwargs):
        murid = self.get_murid()
        if murid.orang_tua_id != request.user.pk:
            raise PermissionDenied
        if request.POST.get("aksi") == "cabut":
            murid.disetujui_orang_tua = None
            murid.izin_kamera = False
        else:
            form = PersetujuanForm(request.POST)
            if not form.is_valid():
                return self.render_to_response(self.get_context_data(form=form))
            murid.disetujui_orang_tua = murid.disetujui_orang_tua or timezone.now()
            murid.izin_kamera = form.cleaned_data["izin_kamera"]
        murid.save(update_fields=["disetujui_orang_tua", "izin_kamera"])
        return redirect("orang_tua" if murid.disetujui else reverse("perjanjian", args=[murid.pk]))
