import json

from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.generic import TemplateView, View

from .. import layanan
from ..mixins import RoleRequiredMixin, SandiSendiriMixin
from ..models import Latihan, Murid
from ..roles import MURID
from ..skrining.penilaian import DataTidakValid


class MuridView(RoleRequiredMixin, TemplateView):
    template_name = "murid/murid.html"
    role = MURID

    def get_context_data(self, **kwargs):
        murid = Murid.objects.filter(user=self.request.user).first()
        latihan = layanan.latihan_murid(murid) if murid and murid.disetujui else []
        return super().get_context_data(murid=murid, latihan=latihan, **kwargs)


class SkriningMixin(SandiSendiriMixin):
    def get_murid(self):
        user = self.request.user
        murid = get_object_or_404(
            Murid.objects.filter(Q(user=user) | Q(orang_tua=user)), pk=self.kwargs["pk"]
        )
        if not murid.disetujui:
            raise Http404
        return murid


class SkriningView(SkriningMixin, TemplateView):
    template_name = "murid/skrining.html"

    def get_context_data(self, **kwargs):
        murid = self.get_murid()
        return super().get_context_data(
            murid=murid,
            kirim=reverse("kirim_skrining", args=[murid.pk]),
            orang_tua=murid.orang_tua_id == self.request.user.pk,
            **kwargs,
        )


class DemoView(TemplateView):
    template_name = "murid/skrining.html"
    extra_context = {"demo": True}


class KirimSkriningView(SkriningMixin, View):
    maks_byte = 100_000

    def simpan(self, isi):
        layanan.simpan_skrining(self.tujuan, isi)

    def post(self, request, *args, **kwargs):
        self.tujuan = self.get_murid()
        if int(request.META.get("CONTENT_LENGTH") or 0) > self.maks_byte:
            return JsonResponse({"pesan": "Data terlalu besar."}, status=413)
        try:
            self.simpan(json.loads(request.body))
        except (DataTidakValid, ValueError, RecursionError):
            return JsonResponse({"pesan": "Data belum cukup."}, status=400)
        return JsonResponse({"ok": True})


class LatihanMixin(SandiSendiriMixin):
    def get_latihan(self):
        user = self.request.user
        milik = Q(rekomendasi__skrining__murid__user=user) | Q(
            rekomendasi__skrining__murid__orang_tua=user
        )
        latihan = get_object_or_404(
            Latihan.objects.filter(milik, aktif=True, rekomendasi__dikirim__isnull=False)
            .select_related("rekomendasi__skrining__murid"),
            pk=self.kwargs["pk"],
        )
        if not latihan.rekomendasi.skrining.murid.disetujui:
            raise Http404
        return latihan


class LatihanView(LatihanMixin, TemplateView):
    template_name = "murid/skrining.html"

    def get_context_data(self, **kwargs):
        latihan = self.get_latihan()
        return super().get_context_data(
            latihan=latihan, kirim=reverse("kirim_latihan", args=[latihan.pk]), **kwargs
        )


class KirimLatihanView(LatihanMixin, KirimSkriningView):
    def get_murid(self):
        return self.get_latihan()

    def simpan(self, isi):
        layanan.simpan_latihan(self.tujuan, isi)
