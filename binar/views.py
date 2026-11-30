import json

from allauth.account.views import SignupView
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import FormView, TemplateView, View

from . import layanan, saran
from .forms import (
    DaftarGuruForm,
    DataGuruForm,
    GantiSandiForm,
    PersetujuanForm,
    TambahMuridForm,
    TambahOrangTuaForm,
)
from .mixins import RoleRequiredMixin, SandiSendiriMixin
from .models import HasilAspek, Murid, SandiAwal
from .penilaian import DataTidakValid
from .roles import GURU, MURID, ORANG_TUA, has_role, landing_url, needs_teacher_data


class MasukView(TemplateView):
    template_name = "binar/masuk.html"

    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(landing_url(request.user))
        return super().get(request, *args, **kwargs)


class HalamanSayaView(LoginRequiredMixin, View):
    def get(self, request, *args, **kwargs):
        return redirect(landing_url(request.user))


class GantiSandiView(LoginRequiredMixin, FormView):
    template_name = "binar/ganti_sandi.html"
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


def murid_lengkap():
    return Murid.objects.select_related("user", "guru", "orang_tua").prefetch_related("skrining")


class GuruView(RoleRequiredMixin, TemplateView):
    template_name = "binar/guru.html"
    role = GURU

    def get_context_data(self, **kwargs):
        daftar = list(murid_lengkap().filter(guru=self.request.user))
        punya = {m.orang_tua_id for m in daftar}
        orang_tua = layanan.orang_tua_guru(self.request.user).select_related("sandi_awal")
        return super().get_context_data(
            daftar=daftar, tanpa_murid=[o for o in orang_tua if o.pk not in punya], **kwargs
        )


class TambahView(RoleRequiredMixin, TemplateView):
    template_name = "binar/tambah.html"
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
    template_name = "binar/tambah_orang_tua.html"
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
    template_name = "binar/tambah_murid.html"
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
    template_name = "binar/atur_murid.html"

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
    template_name = "binar/akun_baru.html"
    role = GURU

    def get(self, request, *args, **kwargs):
        akun = request.session.pop("akun_baru", None)
        if not akun:
            return redirect("guru")
        response = self.render_to_response(self.get_context_data(akun=akun))
        response["Cache-Control"] = "no-store"
        return response


class HasilMixin:
    template_name = "binar/detail_murid.html"
    tempat = None

    def get_context_data(self, **kwargs):
        murid = self.get_murid()
        if not murid.ada_hasil:
            raise Http404
        riwayat = list(murid.skrining.all())
        pilihan = self.request.GET.get("skrining")
        skrining = riwayat[0]
        if pilihan:
            skrining = next((s for s in riwayat if str(s.pk) == pilihan), None)
            if skrining is None:
                raise Http404
        hasil = list(skrining.hasil.all())
        nama = dict(HasilAspek.Aspek.choices)
        perlu = [h.get_aspek_display() for h in hasil if h.status == HasilAspek.Status.PERLU]
        dinilai = [h for h in hasil if h.status != HasilAspek.Status.TIDAK_DINILAI]
        return super().get_context_data(
            murid=murid,
            riwayat=riwayat,
            skrining=skrining,
            hasil=hasil,
            perlu=perlu,
            dinilai=len(dinilai),
            saran=[(nama[a], k) for a, k in saran.teks(skrining.saran, self.tempat)],
            tempat=self.tempat,
            **kwargs,
        )


class DetailMuridView(HasilMixin, MuridGuruMixin, TemplateView):
    tempat = "kelas"


class DetailOrangTuaView(MuridGuruMixin, TemplateView):
    template_name = "binar/detail_orang_tua.html"

    def get_context_data(self, **kwargs):
        murid = self.get_murid()
        if not murid.disetujui:
            raise Http404
        return super().get_context_data(murid=murid, **kwargs)


class OrangTuaView(RoleRequiredMixin, TemplateView):
    template_name = "binar/orang_tua.html"
    role = ORANG_TUA

    def get_context_data(self, **kwargs):
        daftar = list(murid_lengkap().filter(orang_tua=self.request.user))
        return super().get_context_data(
            anak=[m for m in daftar if m.disetujui],
            menunggu=[m for m in daftar if not m.disetujui],
            email_guru=",".join(sorted({m.guru.email for m in daftar})),
            **kwargs,
        )


class MuridOrangTuaMixin(RoleRequiredMixin):
    role = ORANG_TUA

    def get_murid(self):
        return get_object_or_404(murid_lengkap(), pk=self.kwargs["pk"], orang_tua=self.request.user)


class DetailAnakView(HasilMixin, MuridOrangTuaMixin, TemplateView):
    tempat = "rumah"


class HapusHasilView(MuridOrangTuaMixin, TemplateView):
    template_name = "binar/hapus_hasil.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(murid=self.get_murid(), **kwargs)

    def post(self, request, *args, **kwargs):
        self.get_murid().skrining.all().delete()
        return redirect("perjanjian", pk=self.kwargs["pk"])


class ProfilGuruView(RoleRequiredMixin, TemplateView):
    template_name = "binar/profil_guru.html"
    role = ORANG_TUA

    def get_context_data(self, **kwargs):
        guru = {}
        for m in murid_lengkap().filter(orang_tua=self.request.user).select_related("guru__guru_profile"):
            guru.setdefault(m.guru, []).append(m.nama)
        return super().get_context_data(
            guru=[(g, getattr(g, "guru_profile", None), nama) for g, nama in guru.items()], **kwargs
        )


class PerjanjianView(SandiSendiriMixin, TemplateView):
    template_name = "binar/perjanjian.html"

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


class MuridView(RoleRequiredMixin, TemplateView):
    template_name = "binar/murid.html"
    role = MURID

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            murid=Murid.objects.filter(user=self.request.user).first(), **kwargs
        )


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
    template_name = "binar/skrining.html"

    def get_context_data(self, **kwargs):
        murid = self.get_murid()
        return super().get_context_data(
            murid=murid, kirim=reverse("kirim_skrining", args=[murid.pk]), **kwargs
        )


class DemoView(TemplateView):
    template_name = "binar/skrining.html"
    extra_context = {"demo": True}


class KirimSkriningView(SkriningMixin, View):
    maks_byte = 100_000

    def post(self, request, *args, **kwargs):
        murid = self.get_murid()
        if int(request.META.get("CONTENT_LENGTH") or 0) > self.maks_byte:
            return JsonResponse({"pesan": "Data terlalu besar."}, status=413)
        try:
            layanan.simpan_skrining(murid, json.loads(request.body))
        except (DataTidakValid, ValueError, RecursionError):
            return JsonResponse({"pesan": "Data belum cukup."}, status=400)
        return JsonResponse({"ok": True})
