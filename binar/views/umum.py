from django.http import Http404

from ..models import HasilAspek, Murid
from ..skrining import saran


def murid_lengkap():
    return Murid.objects.select_related("user", "guru", "orang_tua").prefetch_related("skrining")


class HasilMixin:
    template_name = "murid/detail_murid.html"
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
