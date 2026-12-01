from datetime import timedelta
from types import SimpleNamespace

from django.http import Http404
from django.utils import timezone
from django.views.generic import TemplateView

from ..models import HasilAspek, Latihan, Murid, Rekomendasi
from ..skrining import contoh, penilaian, saran


def murid_lengkap():
    return Murid.objects.select_related("user", "guru", "orang_tua").prefetch_related(
        "skrining__rekomendasi"
    )


def perkembangan(riwayat, batas=5):
    kolom = list(reversed(riwayat[:batas]))
    isi = [{h.aspek: h for h in s.hasil.all()} for s in kolom]
    nama = dict(HasilAspek.Aspek.choices)
    urutan = dict.fromkeys(aspek for x in reversed(isi) for aspek in x)
    return {"kolom": kolom, "baris": [(nama[a], [x.get(a) for x in isi]) for a in urutan]}


def ringkasan(hasil):
    status = HasilAspek.Status
    return {
        "hasil": hasil,
        "perlu": [h.get_aspek_display() for h in hasil if h.status == status.PERLU],
        "dinilai": sum(h.status != status.TIDAK_DINILAI for h in hasil),
    }


def daftar_saran(isi, tempat):
    nama = dict(HasilAspek.Aspek.choices)
    return [(nama[a], kalimat) for a, kalimat in saran.teks(isi, tempat)]


def tampilan_rekomendasi(rekomendasi):
    isi = [
        ("Di kelas", daftar_saran(rekomendasi.saran, "kelas")),
        ("Di rumah", daftar_saran(rekomendasi.saran, "rumah")),
    ]
    return {"rekomendasi": rekomendasi, "saran_guru": [x for x in isi if x[1]]}


class HasilMixin:
    template_name = "murid/detail_murid.html"
    tempat = None

    def boleh_lihat(self, rekomendasi):
        return True

    def get_context_data(self, **kwargs):
        murid = self.get_murid()
        if not murid.ada_hasil:
            raise Http404
        riwayat = list(murid.skrining.prefetch_related("hasil"))
        pilihan = self.request.GET.get("skrining")
        skrining = riwayat[0]
        if pilihan:
            skrining = next((s for s in riwayat if str(s.pk) == pilihan), None)
            if skrining is None:
                raise Http404
        hasil = list(skrining.hasil.all())
        rekomendasi = Rekomendasi.objects.filter(skrining=skrining).first()
        if rekomendasi and self.boleh_lihat(rekomendasi):
            kwargs |= tampilan_rekomendasi(rekomendasi)
            kwargs["latihan"] = list(rekomendasi.latihan.prefetch_related("sesi"))
        return super().get_context_data(
            murid=murid,
            riwayat=riwayat,
            perkembangan=perkembangan(riwayat),
            skrining=skrining,
            tempat=self.tempat,
            **ringkasan(hasil),
            saran=daftar_saran(skrining.saran, self.tempat),
            **kwargs,
        )


class ContohHasilView(TemplateView):
    template_name = "murid/detail_murid.html"

    def get_context_data(self, **kwargs):
        now = timezone.now()
        pertama, terbaru = (
            [HasilAspek(**h) for h in penilaian.nilai(penilaian.baca(main), 8, True)]
            for main in (
                contoh.permainan(terlewat=16, salah=8, kartu_salah=5, rentang=2, kamera=contoh.KAMERA),
                contoh.permainan(terlewat=14, salah=3, kartu_salah=1, rentang=2, kamera=contoh.KAMERA),
            )
        )
        perlu = [h.aspek for h in terbaru if h.status == HasilAspek.Status.PERLU]
        pilihan = saran.baku(perlu)
        rekomendasi = Rekomendasi(
            guru=None,
            langkah=Rekomendasi.Langkah.BERTEMU,
            tanggal=timezone.localdate() + timedelta(days=7),
            catatan="Bima lebih tenang setelah istirahat pendek. Di rumah, coba belajar 10 menit lalu istirahat.",
            saran=pilihan,
            dikirim=now,
            dibaca=now,
        )
        sesi = SimpleNamespace(tepat=15, total=18, selesai=now)
        latihan = [
            SimpleNamespace(game=g, get_game_display=nama, selesai=n, target=3, tuntas=n >= 3, aktif=True, terakhir=sesi)
            for (g, nama), n in zip(Latihan.Game.choices[::2], (3, 1), strict=True)
        ]
        kolom = [SimpleNamespace(selesai=now - timedelta(days=90)), SimpleNamespace(selesai=now)]
        lama = {h.aspek: h for h in pertama}
        return super().get_context_data(
            contoh=True,
            tempat="rumah" if self.request.GET.get("sebagai") == "orang_tua" else "kelas",
            murid=SimpleNamespace(nama="Bima", usia=8, kelas=2),
            skrining=SimpleNamespace(selesai=now, saran_sumber="baku"),
            perkembangan={
                "kolom": kolom,
                "baris": [(h.get_aspek_display(), [lama[h.aspek], h]) for h in terbaru],
            },
            nama_guru="Bu Rina",
            latihan=latihan,
            **ringkasan(terbaru),
            **tampilan_rekomendasi(rekomendasi),
            **kwargs,
        )
