import json
import uuid
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from binar import layanan
from binar.models import (
    HubunganGuru,
    Latihan,
    Murid,
    Rekomendasi,
    SesiLatihan,
    Skrining,
)
from binar.roles import GURU, MURID, ORANG_TUA
from binar.skrining import contoh, saran

from .test_skrining import BAIK, kartu, lahir, murid, payload, trials, user

User = get_user_model()


class RekomendasiTests(TestCase):
    def setUp(self):
        self.guru, self.ortu = user("guru", GURU), user("ortu", ORANG_TUA)
        self.m = murid(self.guru, self.ortu)
        self.s = layanan.simpan_skrining(self.m, contoh.permainan(terlewat=20, rentang=2))
        self.url = reverse("rekomendasi", args=[self.m.pk, self.s.pk])
        self.client.force_login(self.guru)

    def data(self, **extra):
        return {
            "langkah": "bertemu", "tanggal": "", "catatan": "Bima suka belajar pagi.",
            "rumah_perhatian": ["pr1", "pr3"], "kelas_memori": ["mk1"],
            "latihan_perhatian": "3", "latihan_fleksibel": "0", "latihan_memori": "5", **extra,
        }

    def kirim(self, **extra):
        return self.client.post(self.url, self.data(kirim="1", **extra))

    def test_form_starts_from_result(self):
        form = self.client.get(self.url).context["form"]
        self.assertEqual(form.perlu, ["perhatian", "memori"])
        self.assertEqual(form["langkah"].value(), "ahli")
        self.assertEqual(form["rumah_memori"].value(), list(saran.DAFTAR["memori"]["rumah"])[:3])
        self.assertEqual([x.value() for x in form.latihan()], [3, 0, 3])
        self.assertEqual([g["perlu"] for g in form.kelompok()], [True, True, False, False, False])

    def test_draft_is_hidden_from_parent(self):
        self.client.post(self.url, self.data())
        self.assertEqual(Rekomendasi.objects.get().status, "draf")
        self.assertContains(self.client.get(reverse("detail_murid", args=[self.m.pk])), "Draf, belum dikirim")
        self.client.force_login(self.ortu)
        resp = self.client.get(reverse("detail_anak", args=[self.m.pk]))
        self.assertContains(resp, "Guru belum mengirim rekomendasi")
        self.assertNotContains(resp, "Bima suka belajar pagi.")
        self.assertIsNone(Rekomendasi.objects.get().dibaca)
        self.client.force_login(self.m.user)
        self.assertNotContains(self.client.get(reverse("murid")), "Latihan dari guru")

    def test_send_read_and_update(self):
        resp = self.kirim()
        self.assertRedirects(resp, f"{reverse('detail_murid', args=[self.m.pk])}?skrining={self.s.pk}")
        self.assertContains(self.client.get(reverse("guru")), "Rekomendasi terkirim")
        self.client.force_login(self.ortu)
        self.assertContains(self.client.get(reverse("orang_tua")), "Rekomendasi baru dari guru")
        resp = self.client.get(reverse("detail_anak", args=[self.m.pk]))
        for teks in ("Bertemu guru di sekolah", "Bima suka belajar pagi.", saran.DAFTAR["perhatian"]["rumah"]["pr3"],
                     saran.DAFTAR["memori"]["kelas"]["mk1"], "0 dari 5 kali"):
            self.assertContains(resp, teks)
        self.assertNotContains(resp, saran.DAFTAR["perhatian"]["rumah"]["pr2"])
        for latihan in Latihan.objects.all():
            self.assertContains(resp, reverse("latihan", args=[latihan.pk]))
        self.assertNotContains(self.client.get(reverse("orang_tua")), "Rekomendasi baru dari guru")

        self.client.force_login(self.guru)
        self.assertContains(self.client.get(reverse("guru")), "Rekomendasi dibaca orang tua")
        self.assertContains(self.client.get(self.url), "Perbarui dan kirim")
        self.assertNotContains(self.client.get(self.url), "Simpan draf")
        self.client.post(self.url, self.data(catatan="Catatan baru"))
        r = Rekomendasi.objects.get()
        self.assertEqual((r.status, r.catatan), ("terkirim", "Catatan baru"))

    def test_parent_can_start_again_from_next_step(self):
        self.client.force_login(self.ortu)
        for langkah, ada in (("bertemu", 0), ("ulang", 1)):
            layanan.simpan_rekomendasi(self.s, self.guru, {
                "langkah": langkah, "tanggal": None, "catatan": "", "saran": {}, "latihan": {},
            }, kirim=True)
            resp = self.client.get(reverse("detail_anak", args=[self.m.pk]))
            self.assertContains(resp, reverse("skrining", args=[self.m.pk]), count=ada)

    def test_invalid_input(self):
        kemarin = (timezone.localdate() - timedelta(days=1)).isoformat()
        for extra, field in [
            ({"langkah": ""}, "langkah"), ({"langkah": "obat"}, "langkah"), ({"tanggal": kemarin}, "tanggal"),
            ({"rumah_perhatian": ["obat"]}, "rumah_perhatian"), ({"latihan_memori": "99"}, "latihan_memori"),
            ({"catatan": "x" * 1001}, "catatan"),
        ]:
            with self.subTest(str(extra)[:40]):
                self.assertIn(field, self.kirim(**extra).context["form"].errors)
        kosong = {"langkah": "dampingi", "catatan": "  ", "kirim": "1",
                  "latihan_perhatian": "0", "latihan_fleksibel": "0", "latihan_memori": "0"}
        self.assertTrue(self.client.post(self.url, kosong).context["form"].non_field_errors())
        self.assertFalse(Rekomendasi.objects.exists())

    def test_old_date_can_stay_when_updating(self):
        self.kirim(tanggal=timezone.localdate().isoformat())
        lama = timezone.localdate() - timedelta(days=3)
        Rekomendasi.objects.update(tanggal=lama)
        self.assertEqual(self.kirim(tanggal=lama.isoformat()).status_code, 302)

    def test_note_is_escaped(self):
        self.kirim(catatan="<script>x</script>")
        self.assertNotContains(self.client.get(reverse("detail_murid", args=[self.m.pk])), "<script>x")

    def test_access(self):
        lain = murid(self.guru, self.ortu, "sari")
        salah = reverse("rekomendasi", args=[lain.pk, self.s.pk])
        self.assertEqual(self.client.get(salah).status_code, 404)
        for u, kode in [(user("guru2", GURU), 404), (self.ortu, 403), (self.m.user, 403)]:
            self.client.force_login(u)
            self.assertEqual(self.client.get(self.url).status_code, kode)
            self.assertEqual(self.client.post(self.url, self.data(kirim="1")).status_code, kode)
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), f"{reverse('account_login')}?next={self.url}")
        Murid.objects.filter(pk=self.m.pk).update(disetujui_orang_tua=None)
        self.client.force_login(self.guru)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertFalse(Rekomendasi.objects.exists())

    def test_progress_table(self):
        url = reverse("detail_murid", args=[self.m.pk])
        self.assertNotContains(self.client.get(url), "Perkembangan")
        for _ in range(6):
            layanan.simpan_skrining(self.m, contoh.permainan())
        resp = self.client.get(url)
        self.assertContains(resp, "Perkembangan")
        data = resp.context["perkembangan"]
        self.assertEqual(len(data["kolom"]), 5)
        self.assertEqual([n for n, _ in data["baris"]], [h.get_aspek_display() for h in resp.context["hasil"]])
        self.assertLess(data["kolom"][0].pk, data["kolom"][-1].pk)

    def test_delete_results_removes_everything(self):
        self.kirim()
        self.client.force_login(self.ortu)
        self.client.post(reverse("hapus_hasil", args=[self.m.pk]))
        self.assertFalse(Rekomendasi.objects.exists() or Latihan.objects.exists())


class LatihanTests(TestCase):
    def setUp(self):
        self.guru, self.ortu = user("guru", GURU), user("ortu", ORANG_TUA)
        self.m = murid(self.guru, self.ortu)
        self.s = layanan.simpan_skrining(self.m, contoh.permainan())
        self.r = self.rekomendasi({"perhatian": 3, "fleksibel": 0, "memori": 5})
        self.l = self.r.latihan.get(game="perhatian")
        self.url = reverse("kirim_latihan", args=[self.l.pk])

    def rekomendasi(self, latihan, kirim=True, skrining=None):
        return layanan.simpan_rekomendasi(skrining or self.s, self.guru, {
            "langkah": "dampingi", "tanggal": None, "catatan": "", "saran": {}, "latihan": latihan,
        }, kirim)

    def post(self, data, url=None):
        return self.client.post(url or self.url, json.dumps(data), content_type="application/json")

    def test_child_plays_until_done(self):
        self.client.force_login(self.m.user)
        self.assertContains(self.client.get(reverse("murid")), "0 dari 3 kali")
        resp = self.client.get(reverse("latihan", args=[self.l.pk]))
        self.assertContains(resp, 'data-latihan="perhatian"')
        self.assertNotContains(resp, "data-kamera")
        for _ in range(3):
            self.assertEqual(self.post(payload(perhatian=trials(14, 4, 12, 1))).status_code, 200)
        self.assertEqual({(x.tepat, x.total) for x in SesiLatihan.objects.all()}, {(15, 18)})
        self.assertContains(self.client.get(reverse("murid")), "Selesai!")
        self.assertEqual(Skrining.objects.count(), 1)
        self.client.force_login(self.guru)
        self.assertContains(self.client.get(reverse("detail_murid", args=[self.m.pk])), "3 dari 3 kali, terakhir 15 dari 18 tepat")

    def test_other_games(self):
        self.client.force_login(self.ortu)
        memori = self.r.latihan.get(game="memori")
        self.assertEqual(self.post(payload(memori=BAIK["memori"]), reverse("kirim_latihan", args=[memori.pk])).status_code, 200)
        self.rekomendasi({"perhatian": 3, "fleksibel": 3, "memori": 5})
        kartu_latihan = self.r.latihan.get(game="fleksibel")
        self.assertEqual(self.post(payload(fleksibel=kartu()[:12]), reverse("kirim_latihan", args=[kartu_latihan.pk])).status_code, 200)

    def test_retry_is_saved_once_and_short_play_is_rejected(self):
        self.client.force_login(self.m.user)
        data = payload(perhatian=trials(14, 4, 12, 1))
        for _ in range(2):
            self.assertEqual(self.post(data).status_code, 200)
        self.assertEqual(SesiLatihan.objects.count(), 1)
        memori = self.r.latihan.get(game="memori")
        salah = [
            payload(perhatian=trials(5, 3, 5, 0)), payload(memori=BAIK["memori"]), payload(), {}, [], "x",
        ]
        for isi in salah:
            self.assertEqual(self.post(isi).status_code, 400)
        self.assertEqual(self.post({**data, "game": payload(memori=BAIK["memori"])["game"]}, reverse("kirim_latihan", args=[memori.pk])).status_code, 400)
        self.assertEqual(SesiLatihan.objects.count(), 1)

    def test_access(self):
        data = payload(perhatian=trials(14, 4, 12, 1))
        halaman = reverse("latihan", args=[self.l.pk])
        self.assertEqual(self.post(data).status_code, 302)
        for u in (self.guru, user("ortu2", ORANG_TUA), murid(self.guru, self.ortu, "sari").user):
            self.client.force_login(u)
            self.assertEqual(self.client.get(halaman).status_code, 404)
            self.assertEqual(self.post(data).status_code, 404)
        self.client.force_login(self.m.user)
        Murid.objects.filter(pk=self.m.pk).update(disetujui_orang_tua=None)
        self.assertEqual(self.client.get(halaman).status_code, 404)
        self.assertEqual(self.post(data).status_code, 404)
        self.assertNotContains(self.client.get(reverse("murid")), "Latihan dari guru")
        self.assertFalse(SesiLatihan.objects.exists())

    def test_stopped_exercise_keeps_history(self):
        SesiLatihan.objects.create(latihan=self.l, kode=uuid.uuid4(), tepat=10, total=18)
        self.rekomendasi({"perhatian": 0, "fleksibel": 0, "memori": 0})
        self.l.refresh_from_db()
        self.assertFalse(self.l.aktif)
        self.assertEqual(list(self.r.latihan.all()), [self.l])
        self.client.force_login(self.m.user)
        self.assertEqual(self.client.get(reverse("latihan", args=[self.l.pk])).status_code, 404)
        self.rekomendasi({"perhatian": 5, "fleksibel": 0, "memori": 0})
        self.assertContains(self.client.get(reverse("murid")), "1 dari 5 kali")

    def test_newest_sent_recommendation_is_used(self):
        baru = layanan.simpan_skrining(self.m, contoh.permainan())
        self.rekomendasi({"perhatian": 0, "fleksibel": 7, "memori": 0}, kirim=False, skrining=baru)
        self.assertEqual([x.game for x in layanan.latihan_murid(self.m)], ["perhatian", "memori"])
        self.rekomendasi({"perhatian": 0, "fleksibel": 7, "memori": 0}, skrining=baru)
        self.assertEqual([x.game for x in layanan.latihan_murid(self.m)], ["fleksibel"])


class KelolaMuridTests(TestCase):
    def setUp(self):
        self.guru, self.ortu = user("guru", GURU), user("ortu", ORANG_TUA)
        self.m = murid(self.guru, self.ortu)
        self.client.force_login(self.guru)

    def test_edit(self):
        url = reverse("ubah_murid", args=[self.m.pk])
        self.assertContains(self.client.get(url), f'value="{self.m.tanggal_lahir.isoformat()}"')
        data = {"nama": "Bima Putra", "kelas": "4", "tanggal_lahir": lahir(10).isoformat()}
        self.assertRedirects(self.client.post(url, data), reverse("atur_murid", args=[self.m.pk]))
        self.m.refresh_from_db()
        self.assertEqual((self.m.nama, self.m.kelas, self.m.user.display_name), ("Bima Putra", 4, "Bima Putra"))
        for salah in ({"kelas": "9"}, {"nama": ""}, {"tanggal_lahir": lahir(40).isoformat()}):
            self.assertTrue(self.client.post(url, {**data, **salah}).context["form"].errors)

    def test_delete_student(self):
        layanan.simpan_skrining(self.m, contoh.permainan())
        url = reverse("hapus_murid", args=[self.m.pk])
        self.assertContains(self.client.get(url), "Hapus Bima?")
        self.assertTrue(Murid.objects.exists())
        self.assertRedirects(self.client.post(url), reverse("guru"))
        self.assertFalse(Murid.objects.exists() or Skrining.objects.exists())
        self.assertFalse(User.objects.filter(pk=self.m.user_id).exists())
        self.assertTrue(User.objects.filter(pk=self.ortu.pk).exists())

    def test_remove_parent(self):
        url = reverse("hapus_orang_tua", args=[self.ortu.pk])
        self.assertEqual(self.client.post(url).status_code, 404)
        baru, _ = layanan.tambah_orang_tua(self.guru, {"email": "a@example.com", "nama": "A", "sandi": "Pelangi-82-x"})
        self.assertRedirects(self.client.post(reverse("hapus_orang_tua", args=[baru.pk])), reverse("guru"))
        self.assertFalse(User.objects.filter(pk=baru.pk).exists())
        lama = user("lama", ORANG_TUA)
        layanan.tambah_orang_tua(self.guru, {}, lama)
        self.client.post(reverse("hapus_orang_tua", args=[lama.pk]))
        self.assertTrue(User.objects.filter(pk=lama.pk).exists())
        self.assertFalse(HubunganGuru.objects.exists())

    def test_access(self):
        pages = ("ubah_murid", "hapus_murid")
        for u, kode in [(user("guru2", GURU), 404), (self.ortu, 403), (self.m.user, 403)]:
            self.client.force_login(u)
            for page in pages:
                url = reverse(page, args=[self.m.pk])
                self.assertEqual(self.client.get(url).status_code, kode)
                self.assertEqual(self.client.post(url).status_code, kode)
            self.assertIn(self.client.post(reverse("hapus_orang_tua", args=[self.ortu.pk])).status_code, (403, 404))
        self.assertTrue(Murid.objects.exists())


class ContohTests(TestCase):
    def test_sample_result_page(self):
        for sebagai, teks in (("guru", "Dibaca orang tua"), ("orang_tua", "Dari Bu Rina"), ("x", "Dibaca orang tua")):
            resp = self.client.get(reverse("contoh_hasil"), {"sebagai": sebagai})
            self.assertContains(resp, teks)
            self.assertContains(resp, "Perkembangan")
            self.assertContains(resp, "12 dari 15 gambar jebakan ditahan")
            self.assertNotContains(resp, "mailto:")
        self.assertContains(self.client.get(reverse("demo")), reverse("contoh_hasil"))

    def test_parent_gets_notes_link_after_screening(self):
        guru, ortu = user("guru", GURU), user("ortu", ORANG_TUA)
        m = murid(guru, ortu)
        url = reverse("skrining", args=[m.pk])
        self.client.force_login(ortu)
        self.assertContains(self.client.get(url), "data-catatan")
        self.client.force_login(m.user)
        self.assertNotContains(self.client.get(url), "data-catatan")

    def test_sample_command(self):
        keluar = StringIO()
        with patch.dict("os.environ", {"SANDI_CONTOH": "Pelangi-sore-82"}):
            call_command("isi_contoh", stdout=keluar)
            with self.assertRaises(CommandError):
                call_command("isi_contoh", stdout=keluar)
        self.assertNotIn("Pelangi", keluar.getvalue())
        self.assertEqual((Murid.objects.count(), Skrining.objects.count()), (4, 3))
        self.assertTrue(self.client.login(username=User.objects.get(email="guru.contoh@example.com").username, password="Pelangi-sore-82"))
        for nama in ("guru", "murid"):
            self.assertLess(self.client.get(reverse(nama)).status_code, 500)
        aman = user("aman", MURID)
        lain = murid(User.objects.get(email="guru.contoh@example.com"), user("ortu", ORANG_TUA))
        with self.assertRaises(CommandError):
            call_command("isi_contoh", "--hapus", stdout=keluar)
        self.assertEqual(Murid.objects.count(), 5)
        for akun in (lain.user, lain.orang_tua):
            akun.delete()
        call_command("isi_contoh", "--hapus", stdout=keluar)
        self.assertEqual(list(User.objects.all()), [aman])

    def test_sample_command_rejects_weak_password(self):
        with patch.dict("os.environ", {"SANDI_CONTOH": "12345678"}), self.assertRaises(CommandError):
            call_command("isi_contoh", stdout=StringIO())
        self.assertFalse(User.objects.exists())
