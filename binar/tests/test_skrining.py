import io
import json
import re
import uuid
from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from binar.models import HasilAspek, HubunganGuru, Murid, Skrining
from binar.roles import GURU, MURID, ORANG_TUA
from binar.skrining import penilaian, saran

User = get_user_model()
PASSWORD = "a-Strong-pass-123"


def user(name, group):
    u = User.objects.create_user(name, f"{name}@example.com", PASSWORD, display_name=name)
    u.groups.add(Group.objects.get_or_create(name=group)[0])
    return u


def lahir(usia):
    return date(timezone.localdate().year - usia, 1, 1)


def murid(guru, ortu, name="bima", setuju=True, **extra):
    now = timezone.now()
    return Murid.objects.create(
        user=user(name, MURID), guru=guru, orang_tua=ortu, nama=name.title(), kelas=2,
        tanggal_lahir=lahir(8), disetujui_guru=now, disetujui_orang_tua=now if setuju else None, **extra,
    )


def trials(n_target, n_lain, kena, salah, waktu=500):
    return (
        [{"target": True, "waktu": waktu if i < kena else None} for i in range(n_target)]
        + [{"target": False, "waktu": waktu if i < salah else None} for i in range(n_lain)]
    )


def kartu(salah=0, lambat=False):
    return [{"fase": 1, "benar": True, "waktu": 1.0, "perseveratif": False}] * 12 + [
        {"fase": 2, "benar": i >= salah, "waktu": 4.0 if lambat and i < 3 else 1.1, "perseveratif": i < salah} for i in range(12)
    ]


def payload(perhatian=None, fleksibel=None, memori=None, **extra):
    game = {}
    if perhatian is not None:
        game["perhatian"] = {"trial": perhatian, "durasi": 80}
    if fleksibel is not None:
        game["fleksibel"] = {"trial": fleksibel, "durasi": 70}
    if memori is not None:
        game["memori"] = {"trial": memori, "durasi": 90}
    return {"kode": str(uuid.uuid4()), "game": game, "bantuan": {}, "kamera": None, **extra}


BAIK = {
    "perhatian": trials(45, 15, 45, 1),
    "fleksibel": kartu(),
    "memori": [{"panjang": p, "benar": p < 5} for p in (2, 2, 3, 3, 4, 4, 5, 5)],
}
KURANG = {
    "perhatian": trials(45, 15, 22, 9),
    "fleksibel": kartu(salah=8),
    "memori": [{"panjang": 2, "benar": False}, {"panjang": 2, "benar": False}],
}


class PenilaianTests(TestCase):
    def nilai(self, data, usia=8, izin=False):
        return {str(h["aspek"]): h for h in penilaian.nilai(penilaian.baca(data), usia, izin)}

    def status(self, *args, **kwargs):
        return {a: str(h["status"]) for a, h in self.nilai(*args, **kwargs).items()}

    def test_good_play(self):
        self.assertEqual(self.status(payload(**BAIK)), {
            "perhatian": "sesuai", "impuls": "sesuai", "fleksibel": "sesuai", "memori": "sesuai", "gerak": "tidak_dinilai"})

    def test_needs_attention(self):
        s = self.status(payload(**KURANG))
        self.assertEqual([s[a] for a in ("perhatian", "impuls", "fleksibel", "memori")], ["perlu"] * 4)

    def test_slow_after_rule_change(self):
        self.assertEqual(self.status(payload(fleksibel=kartu(lambat=True)))["fleksibel"], "perlu")

    def test_long_thinking_does_not_lose_result(self):
        data = kartu()
        data[3] = {**data[3], "waktu": 600.5}
        self.assertEqual(self.status(payload(fleksibel=data))["fleksibel"], "sesuai")

    def test_skipped_game_is_not_wrong(self):
        s = self.status(payload(memori=BAIK["memori"], perhatian=trials(2, 3, 0, 0), fleksibel=kartu()[:5]))
        self.assertEqual([s[a] for a in ("perhatian", "impuls", "fleksibel", "memori")], ["tidak_dinilai"] * 3 + ["sesuai"])

    def test_random_pressing_is_not_scored(self):
        for asal in (
            [{**t, "tekan": 3} for t in trials(45, 15, 45, 0)],
            trials(45, 15, 45, 0, waktu=80),
            trials(45, 15, 5, 0),
            trials(45, 15, 45, 15, waktu=90),
        ):
            s = self.status(payload(perhatian=asal, memori=BAIK["memori"]))
            self.assertEqual(s["impuls"], "tidak_dinilai")

    def test_few_double_presses_are_still_scored(self):
        data = [{**t, "tekan": 2 if i < 10 else 1} for i, t in enumerate(trials(45, 15, 45, 1))]
        self.assertEqual(self.status(payload(perhatian=data))["perhatian"], "sesuai")

    def test_memory_stopped_early_is_not_wrong(self):
        s = self.status(payload(perhatian=BAIK["perhatian"], memori=[{"panjang": 2, "benar": True}, {"panjang": 2, "benar": False}]))
        self.assertEqual(s["memori"], "tidak_dinilai")

    def test_age_changes_limit(self):
        data = payload(perhatian=trials(45, 20, 45, 8))
        self.assertEqual(self.status(data, usia=6)["impuls"], "sesuai")
        self.assertEqual(self.status(data, usia=11)["impuls"], "perlu")

    def test_camera(self):
        def s(izin=True, **kw):
            kamera = {"frame": 500, "terbaca": 480, "detik": 100, "gerak": 0.05, "menoleh": 0.1, **kw}
            return self.status(payload(**BAIK, kamera=kamera), izin=izin)["gerak"]
        self.assertEqual(s(), "sesuai")
        self.assertEqual(s(gerak=2), "perlu")
        self.assertEqual(s(menoleh=0.9), "perlu")
        self.assertEqual(s(terbaca=100), "tidak_dinilai")
        self.assertEqual(s(detik=5), "tidak_dinilai")
        self.assertEqual(s(izin=False, gerak=2), "tidak_dinilai")

    def test_gaze_and_expression(self):
        def h(**kw):
            kamera = {
                "frame": 500, "terbaca": 480, "detik": 100, "gerak": 0.05, "menoleh": 0.1,
                "wajah_frame": 500, "wajah": 480, "dinilai": 400, "lepas": 0.1,
                "senyum": 0.1, "kerut": 0.1, "mulut": 0.1, "terpejam": 0.0, **kw,
            }
            return self.nilai(payload(**BAIK, kamera=kamera), izin=True)["gerak"]
        self.assertEqual(h()["status"], "sesuai")
        self.assertIn("Pandangan ke layar sekitar 90% waktu", h()["penjelasan"])
        self.assertEqual(h(lepas=0.8)["status"], "perlu")
        self.assertIn("pandangan sering lepas dari layar", h(lepas=0.8)["penjelasan"])
        for ekspresi in ("senyum", "kerut", "mulut", "terpejam"):
            self.assertEqual(h(**{ekspresi: 1.0})["status"], "sesuai")
        for kurang in ({"dinilai": 20}, {"wajah": 200, "dinilai": 150}):
            self.assertEqual(h(lepas=0.8, **kurang)["status"], "sesuai")
            self.assertIn("Arah mata belum cukup terbaca", h(**kurang)["penjelasan"])
            self.assertNotIn("lepas", h(**kurang)["metrik"])
        for salah in ({"lepas": 1.5}, {"senyum": -1}, {"wajah": 501}, {"dinilai": 481}, {"kerut": "x"}):
            with self.subTest(str(salah)), self.assertRaises(penilaian.DataTidakValid):
                h(**salah)

    def test_old_camera_data_still_works(self):
        kamera = {"frame": 500, "terbaca": 480, "detik": 100, "gerak": 0.05, "menoleh": 0.1}
        hasil = self.nilai(payload(**BAIK, kamera=kamera), izin=True)["gerak"]
        self.assertEqual(hasil["status"], "sesuai")

    def test_bad_data_is_rejected(self):
        ok = payload(**BAIK)
        for salah in [
            [], None, {}, {**ok, "kode": "x"}, {**ok, "game": []}, {**ok, "bantuan": {"memori": -1}},
            payload(), payload(perhatian=trials(1, 1, 1, 0)),
            payload(perhatian=[{"target": 1, "waktu": 5}] * 30),
            payload(perhatian=[{"target": True, "waktu": "5"}] * 30),
            payload(perhatian=trials(200, 200, 1, 1)),
            payload(memori=[{"panjang": "2", "benar": True}]),
            payload(memori=["x"]),
            payload(fleksibel=[{"fase": 3, "benar": True, "waktu": 1, "perseveratif": False}] * 20),
            payload(fleksibel=[{"fase": 1, "benar": 1, "waktu": 1, "perseveratif": False}] * 20),
            payload(perhatian=[{"target": True, "waktu": 500, "tekan": -1}] * 30),
            payload(**BAIK, kamera={"frame": 1, "terbaca": 2, "detik": 1, "gerak": 0, "menoleh": 0}),
            payload(**BAIK, kamera={"frame": 1, "terbaca": 1, "detik": 1, "gerak": float("nan"), "menoleh": 0}),
        ]:
            with self.subTest(str(salah)[:80]), self.assertRaises(penilaian.DataTidakValid):
                self.nilai(salah)


class SaranTests(TestCase):
    status = {"perhatian": "perlu", "impuls": "sesuai", "memori": "tidak_dinilai", "gerak": "tidak_dinilai"}

    def test_default_without_key(self):
        with patch("urllib.request.urlopen") as buka, override_settings(AI_ACCOUNT_ID="", AI_TOKEN=""):
            hasil, sumber, _ = saran.pilih(2, self.status)
        buka.assert_not_called()
        self.assertEqual(sumber, "baku")
        self.assertEqual(hasil["kelas"], {"perhatian": ["pk1", "pk2", "pk3"]})

    @override_settings(AI_ACCOUNT_ID="a", AI_TOKEN="t", AI_MODEL="m")
    def ai(self, jawaban):
        isi = io.BytesIO(json.dumps({"result": {"response": jawaban}}).encode())
        with patch("urllib.request.urlopen", return_value=isi) as buka:
            return saran.pilih(2, self.status), buka

    def test_ai_choice_is_used_and_filtered(self):
        jawaban = {"kelas": {"perhatian": ["pk5", "obat", "pk5", "mk1", "pk1"]}, "rumah": {"perhatian": ["pr4"]}}
        for bentuk in (jawaban, json.dumps(jawaban), "Ini:\n" + json.dumps(jawaban)):
            (hasil, sumber, model), _ = self.ai(bentuk)
            self.assertEqual((sumber, model), ("ai", "m"))
            self.assertEqual(hasil, {"kelas": {"perhatian": ["pk5", "pk1"]}, "rumah": {"perhatian": ["pr4"]}})

    def test_bad_ai_answer_falls_back(self):
        for jawaban in ["halo", {}, {"kelas": {"perhatian": ["obat"]}, "rumah": {"perhatian": ["pr1"]}}, None]:
            with self.subTest(str(jawaban)), self.assertLogs("binar.skrining.saran", "WARNING"):
                self.assertEqual(self.ai(jawaban)[0][1], "baku")

    @override_settings(AI_ACCOUNT_ID="a", AI_TOKEN="t", AI_MODEL="m")
    def test_network_error_falls_back(self):
        with patch("urllib.request.urlopen", side_effect=TimeoutError), self.assertLogs("binar.skrining.saran", "WARNING"):
            self.assertEqual(saran.pilih(2, self.status)[1], "baku")

    def test_codes_are_unique(self):
        kode = [k for a in saran.DAFTAR.values() for t in a.values() for k in t]
        self.assertEqual(len(kode), len(set(kode)))


class TambahTests(TestCase):
    SANDI_MURID = "Bintang-biru-71"
    SANDI_ORTU = "Pelangi-sore-82"
    BARU = {"new_password1": "Sandi-baru-93", "new_password2": "Sandi-baru-93"}

    def setUp(self):
        self.guru = user("guru", GURU)
        self.client.force_login(self.guru)

    def data_ortu(self, **extra):
        return {"nama": "Pak Adi", "email": "Adi@Example.com", "sandi": self.SANDI_ORTU, **extra}

    def data_murid(self, ortu=None, **extra):
        return {
            "orang_tua": ortu.pk if ortu else "", "nama": "Bima", "kelas": "2", "tanggal_lahir": lahir(8).isoformat(),
            "email": "Bima@Example.com", "sandi": self.SANDI_MURID, "setuju": "on", **extra,
        }

    def ortu(self, **extra):
        resp = self.client.post(reverse("tambah_orang_tua"), self.data_ortu(**extra), follow=True)
        return resp, User.objects.filter(email=User.objects.normalize_email(self.data_ortu(**extra)["email"])).first()

    def murid(self, ortu, **extra):
        return self.client.post(reverse("tambah_murid"), self.data_murid(ortu, **extra), follow=True)

    def masuk(self, email, sandi):
        self.client.post(reverse("account_logout"))
        return self.client.post(
            reverse("account_login"), {"login": email, "password": sandi, "next": reverse("halaman_saya")}, follow=True
        )

    def test_student_needs_parent_first(self):
        resp = self.client.get(reverse("tambah"))
        self.assertContains(resp, reverse("tambah_orang_tua"))
        self.assertNotContains(resp, f'href="{reverse("tambah_murid")}"')
        self.assertRedirects(self.client.get(reverse("tambah_murid")), reverse("tambah"))
        lain = user("lain", ORANG_TUA)
        self.assertRedirects(self.client.post(reverse("tambah_murid"), self.data_murid(lain)), reverse("tambah"))
        self.assertFalse(Murid.objects.exists())

        self.ortu()
        self.assertContains(self.client.get(reverse("tambah")), f'href="{reverse("tambah_murid")}"')
        self.assertEqual(self.client.get(reverse("tambah_murid")).status_code, 200)
        for pilihan in (None, lain):
            resp = self.client.post(reverse("tambah_murid"), self.data_murid(pilihan))
            self.assertIn("orang_tua", resp.context["form"].errors)
        self.assertFalse(Murid.objects.exists())

    def test_parent_then_student(self):
        resp, ortu = self.ortu()
        self.assertContains(resp, "adi@example.com")
        self.assertContains(resp, f"{reverse('tambah_murid')}?orang_tua={ortu.pk}")
        self.assertNotContains(resp, self.SANDI_ORTU)
        self.assertContains(self.client.get(reverse("guru")), "Belum ada murid</span>")
        resp = self.client.get(reverse("tambah_murid"), {"orang_tua": ortu.pk})
        self.assertContains(resp, f'<option value="{ortu.pk}" selected>')

        resp = self.murid(ortu)
        self.assertContains(resp, "bima@example.com")
        self.assertNotContains(resp, self.SANDI_MURID)
        self.assertRedirects(self.client.get(reverse("akun_baru")), reverse("guru"))
        m = Murid.objects.get()
        self.assertEqual((m.guru, m.orang_tua, m.disetujui), (self.guru, ortu, False))
        self.assertNotContains(self.client.get(reverse("guru")), "Belum ada murid</span>")
        self.assertRedirects(self.masuk("bima@example.com", self.SANDI_MURID), reverse("murid"))

    def test_bad_initial_parent_is_ignored(self):
        self.ortu()
        for x in ("abc", "99999", ""):
            self.assertEqual(self.client.get(reverse("tambah_murid"), {"orang_tua": x}).status_code, 200)

    def test_other_teacher_list_is_separate(self):
        _, ortu = self.ortu()
        self.client.force_login(user("guru2", GURU))
        self.assertNotContains(self.client.get(reverse("guru")), "adi@example.com")
        self.assertRedirects(self.client.get(reverse("tambah_murid")), reverse("tambah"))
        self.assertEqual(self.client.post(reverse("sandi_orang_tua", args=[ortu.pk])).status_code, 404)

    def test_existing_parent_is_linked_without_new_password(self):
        ortu = user("adi", ORANG_TUA)
        resp, _ = self.ortu(sandi="")
        self.assertContains(resp, "sudah punya akun")
        ortu.refresh_from_db()
        self.assertTrue(ortu.check_password(PASSWORD))
        self.murid(ortu)
        self.murid(ortu, email="sari@example.com", nama="Sari")
        self.assertEqual(Murid.objects.filter(orang_tua=ortu).count(), 2)
        resp, _ = self.ortu(sandi="")
        self.assertIn("email", resp.context["form"].errors)
        self.assertEqual(self.client.post(reverse("sandi_orang_tua", args=[ortu.pk])).status_code, 403)

    def test_parent_must_change_password_before_anything(self):
        _, ortu = self.ortu()
        self.murid(ortu)
        m = Murid.objects.get()
        self.assertRedirects(self.masuk("adi@example.com", self.SANDI_ORTU), reverse("ganti_sandi"))
        perjanjian = reverse("perjanjian", args=[m.pk])
        for url in (perjanjian, reverse("orang_tua"), reverse("skrining", args=[m.pk])):
            self.assertRedirects(self.client.get(url), reverse("ganti_sandi"))
        self.client.post(perjanjian, {"aksi": "simpan", "setuju": "on"})
        m.refresh_from_db()
        self.assertFalse(m.disetujui)
        ganti = reverse("ganti_sandi")
        for a, b in [(self.SANDI_ORTU, self.SANDI_ORTU), ("12345678", "12345678"), ("Sandi-baru-93", "lain")]:
            resp = self.client.post(ganti, {"new_password1": a, "new_password2": b})
            self.assertTrue(resp.context["form"].errors)
        self.assertRedirects(self.client.post(ganti, self.BARU, follow=True), reverse("orang_tua"))
        self.assertRedirects(self.client.post(perjanjian, {"aksi": "simpan", "setuju": "on"}), reverse("orang_tua"))
        self.assertRedirects(self.masuk("adi@example.com", "Sandi-baru-93"), reverse("orang_tua"))

    def test_change_through_account_page_also_counts(self):
        self.ortu()
        self.masuk("adi@example.com", self.SANDI_ORTU)
        self.client.post(reverse("account_change_password"), {
            "oldpassword": self.SANDI_ORTU, "password1": "Sandi-baru-93", "password2": "Sandi-baru-93",
        })
        self.assertEqual(self.client.get(reverse("orang_tua")).status_code, 200)

    def test_teacher_resets_only_until_parent_changes(self):
        _, ortu = self.ortu()
        url = reverse("sandi_orang_tua", args=[ortu.pk])
        self.assertContains(self.client.get(reverse("guru")), url)
        baru = self.client.post(url, follow=True).context["akun"]["sandi"]
        self.assertRedirects(self.masuk("adi@example.com", baru), reverse("ganti_sandi"))
        self.client.post(reverse("ganti_sandi"), self.BARU)
        self.client.force_login(self.guru)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertNotContains(self.client.get(reverse("guru")), url)

    def test_linked_teacher_cannot_reset_parent_of_other(self):
        _, ortu = self.ortu()
        self.client.force_login(user("guru2", GURU))
        self.ortu(sandi="")
        self.assertEqual(self.client.post(reverse("sandi_orang_tua", args=[ortu.pk])).status_code, 403)

    def test_invalid_parent(self):
        for extra, field in [
            ({"email": "guru@example.com"}, "email"), ({"email": "bukan"}, "email"), ({"email": "x@murid.invalid"}, "email"),
            ({"sandi": ""}, "sandi"), ({"sandi": "password"}, "sandi"), ({"nama": ""}, "nama"),
        ]:
            with self.subTest(str(extra)):
                resp = self.client.post(reverse("tambah_orang_tua"), self.data_ortu(**extra))
                self.assertIn(field, resp.context["form"].errors)
                self.assertNotContains(resp, self.SANDI_ORTU)
        self.assertFalse(User.objects.filter(email="adi@example.com").exists())

    def test_invalid_student(self):
        _, ortu = self.ortu()
        for extra, field in [
            ({"email": "guru@example.com"}, "email"), ({"email": "adi@example.com"}, "email"), ({"email": "x@murid.invalid"}, "email"),
            ({"sandi": "123"}, "sandi"), ({"sandi": ""}, "sandi"), ({"tanggal_lahir": lahir(30).isoformat()}, "tanggal_lahir"),
            ({"kelas": "7"}, "kelas"), ({"kelas": ""}, "kelas"), ({"setuju": ""}, "setuju"),
        ]:
            with self.subTest(str(extra)):
                resp = self.client.post(reverse("tambah_murid"), self.data_murid(ortu, **extra))
                self.assertIn(field, resp.context["form"].errors)
                self.assertNotContains(resp, self.SANDI_MURID)
        self.assertFalse(Murid.objects.exists())

    def test_new_child_password(self):
        _, ortu = self.ortu()
        self.murid(ortu)
        m = Murid.objects.get()
        resp = self.client.post(reverse("atur_murid", args=[m.pk]), follow=True)
        m.user.refresh_from_db()
        self.assertTrue(m.user.check_password(resp.context["akun"]["sandi"]))

    def test_names_are_escaped(self):
        _, ortu = self.ortu(nama="<script>y</script>")
        self.assertNotContains(self.client.get(reverse("guru")), "<script>y")
        self.assertNotContains(self.client.get(reverse("tambah_murid")), "<script>y")
        self.murid(ortu, nama="<script>x</script>")
        self.assertNotContains(self.client.get(reverse("guru")), "<script>x")

    def test_other_roles_are_rejected(self):
        for name, group in [("ortu", ORANG_TUA), ("anak", MURID)]:
            self.client.force_login(user(name, group))
            for page in ("tambah", "tambah_orang_tua", "tambah_murid"):
                self.assertEqual(self.client.get(reverse(page)).status_code, 403)
        self.client.logout()
        for page in ("tambah", "tambah_orang_tua", "tambah_murid"):
            self.assertRedirects(self.client.get(reverse(page)), f"{reverse('account_login')}?next={reverse(page)}")


class PerjanjianTests(TestCase):
    def setUp(self):
        self.guru, self.ortu = user("guru", GURU), user("ortu", ORANG_TUA)
        self.m = murid(self.guru, self.ortu, setuju=False)
        self.url = reverse("perjanjian", args=[self.m.pk])

    def test_child_hidden_until_approved(self):
        self.client.force_login(self.ortu)
        resp = self.client.get(reverse("orang_tua"))
        self.assertContains(resp, "Menunggu persetujuan Anda")
        self.assertEqual(resp.context["anak"], [])
        self.assertEqual(self.client.get(reverse("skrining", args=[self.m.pk])).status_code, 404)

        self.assertIn("setuju", self.client.post(self.url, {"aksi": "simpan"}).context["form"].errors)
        self.assertRedirects(self.client.post(self.url, {"aksi": "simpan", "setuju": "on"}), reverse("orang_tua"))
        self.m.refresh_from_db()
        self.assertTrue(self.m.disetujui)
        self.assertFalse(self.m.izin_kamera)
        self.assertEqual(self.client.get(reverse("skrining", args=[self.m.pk])).status_code, 200)
        self.assertNotContains(self.client.get(reverse("skrining", args=[self.m.pk])), "data-kamera")

    def test_camera_permission_and_withdraw(self):
        self.client.force_login(self.ortu)
        self.client.post(self.url, {"aksi": "simpan", "setuju": "on", "izin_kamera": "on"})
        self.assertContains(self.client.get(reverse("skrining", args=[self.m.pk])), "data-kamera")
        self.client.post(self.url, {"aksi": "cabut"})
        self.m.refresh_from_db()
        self.assertFalse(self.m.disetujui or self.m.izin_kamera)

    def test_teacher_reads_but_cannot_approve(self):
        self.client.force_login(self.guru)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.assertEqual(self.client.post(self.url, {"aksi": "simpan", "setuju": "on"}).status_code, 403)

    def test_others_not_found(self):
        for u in [user("guru2", GURU), user("ortu2", ORANG_TUA), self.m.user]:
            self.client.force_login(u)
            self.assertEqual(self.client.get(self.url).status_code, 404)
            self.assertEqual(self.client.post(self.url, {"setuju": "on"}).status_code, 404)


class KirimTests(TestCase):
    def setUp(self):
        self.guru, self.ortu = user("guru", GURU), user("ortu", ORANG_TUA)
        self.m = murid(self.guru, self.ortu)
        self.url = reverse("kirim_skrining", args=[self.m.pk])

    def kirim(self, data, **kw):
        return self.client.post(self.url, json.dumps(data), content_type="application/json", **kw)

    def test_child_sends_and_both_see_result(self):
        self.client.force_login(self.m.user)
        self.assertEqual(self.kirim(payload(**KURANG)).json(), {"ok": True})
        self.assertEqual(HasilAspek.objects.count(), 5)
        self.client.force_login(self.guru)
        self.assertContains(self.client.get(reverse("guru")), reverse("detail_murid", args=[self.m.pk]))
        resp = self.client.get(reverse("detail_murid", args=[self.m.pk]))
        self.assertContains(resp, "4 aspek perlu perhatian: Perhatian, Kontrol impuls, Fleksibilitas kognitif, Memori.")
        self.assertContains(resp, "Saran di kelas")
        self.assertContains(resp, saran.DAFTAR["memori"]["kelas"]["mk1"])
        self.client.force_login(self.ortu)
        resp = self.client.get(reverse("detail_anak", args=[self.m.pk]))
        self.assertContains(resp, "Saran di rumah")
        self.assertContains(resp, saran.DAFTAR["memori"]["rumah"]["mr1"])

    def test_retry_is_saved_once(self):
        self.client.force_login(self.ortu)
        data = payload(**BAIK)
        for _ in range(2):
            self.assertEqual(self.kirim(data).status_code, 200)
        self.assertEqual(Skrining.objects.count(), 1)

    def test_code_of_other_child_is_rejected(self):
        lain = murid(self.guru, self.ortu, "sari")
        self.client.force_login(self.ortu)
        data = payload(**BAIK)
        self.kirim(data)
        resp = self.client.post(reverse("kirim_skrining", args=[lain.pk]), json.dumps(data), content_type="application/json")
        self.assertEqual(resp.status_code, 400)

    def test_access(self):
        self.assertEqual(self.kirim(payload(**BAIK)).status_code, 302)
        for u in [self.guru, user("ortu2", ORANG_TUA), murid(self.guru, self.ortu, "sari").user]:
            self.client.force_login(u)
            self.assertEqual(self.kirim(payload(**BAIK)).status_code, 404)
        self.assertFalse(Skrining.objects.exists())

    def test_bad_body(self):
        self.client.force_login(self.ortu)
        for body in ["", "x", "[]", "{}", "[" * 5000, json.dumps(payload())]:
            resp = self.client.post(self.url, body, content_type="application/json")
            self.assertEqual(resp.status_code, 400)
        resp = self.client.post(self.url, "x" * 200_000, content_type="application/json")
        self.assertEqual(resp.status_code, 413)
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_camera_ignored_without_permission(self):
        self.client.force_login(self.ortu)
        kamera = {"frame": 500, "terbaca": 480, "detik": 100, "gerak": 2.0, "menoleh": 0.9}
        self.kirim(payload(**BAIK, kamera=kamera))
        h = HasilAspek.objects.get(aspek="gerak")
        self.assertEqual((h.status, h.metrik), ("tidak_dinilai", {}))

    def test_csrf_is_enforced(self):
        from django.test import Client

        c = Client(enforce_csrf_checks=True)
        c.force_login(self.ortu)
        page = c.get(reverse("skrining", args=[self.m.pk])).content.decode()
        body = json.dumps(payload(**BAIK))
        self.assertEqual(c.post(self.url, body, content_type="application/json").status_code, 403)
        token = re.search(r'data-csrf="([^"]+)"', page).group(1)
        resp = c.post(self.url, body, content_type="application/json", headers={"X-CSRFToken": token})
        self.assertEqual(resp.status_code, 200)

    def test_history_and_delete(self):
        self.client.force_login(self.ortu)
        self.kirim(payload(**KURANG))
        self.kirim(payload(**BAIK))
        lama = Skrining.objects.last()
        url = reverse("detail_anak", args=[self.m.pk])
        self.assertContains(self.client.get(url), "Tidak ada aspek yang perlu perhatian dari 4 aspek")
        self.assertContains(self.client.get(url, {"skrining": lama.pk}), "4 aspek perlu perhatian")
        for x in ["0", "abc", "99999"]:
            self.assertEqual(self.client.get(url, {"skrining": x}).status_code, 404)
        self.client.post(reverse("hapus_hasil", args=[self.m.pk]))
        self.assertFalse(Skrining.objects.exists())
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_withdraw_hides_result(self):
        self.client.force_login(self.ortu)
        self.kirim(payload(**BAIK))
        self.client.post(reverse("perjanjian", args=[self.m.pk]), {"aksi": "cabut"})
        self.assertEqual(self.client.get(reverse("detail_anak", args=[self.m.pk])).status_code, 404)
        self.client.force_login(self.guru)
        self.assertEqual(self.client.get(reverse("detail_murid", args=[self.m.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("detail_orang_tua", args=[self.m.pk])).status_code, 404)


class AksesHalamanTests(TestCase):
    def setUp(self):
        self.guru, self.ortu = user("guru", GURU), user("ortu", ORANG_TUA)
        self.m = murid(self.guru, self.ortu)
        penanda = Skrining.objects.create(murid=self.m, kode=uuid.uuid4(), versi="1")
        HasilAspek.objects.create(skrining=penanda, aspek="memori", status="sesuai", penjelasan="x")

    def test_matrix(self):
        guru_pages = ["detail_murid", "atur_murid", "detail_orang_tua"]
        ortu_pages = ["detail_anak", "hapus_hasil"]
        kasus = [
            (self.guru, guru_pages, 200), (self.guru, ortu_pages, 403),
            (self.ortu, ortu_pages, 200), (self.ortu, guru_pages, 403),
            (self.m.user, guru_pages + ortu_pages, 403),
            (user("guru2", GURU), guru_pages, 404), (user("ortu2", ORANG_TUA), ortu_pages, 404),
        ]
        for u, pages, kode in kasus:
            self.client.force_login(u)
            for page in pages:
                with self.subTest(user=u.username, page=page):
                    self.assertEqual(self.client.get(reverse(page, args=[self.m.pk])).status_code, kode)

    def test_anonymous_goes_to_login(self):
        for page in ["detail_murid", "atur_murid", "detail_orang_tua", "detail_anak", "hapus_hasil", "perjanjian", "skrining"]:
            url = reverse(page, args=[self.m.pk])
            self.assertRedirects(self.client.get(url), f"{reverse('account_login')}?next={url}")

    def test_other_pages_open(self):
        for name in ["legal", "demo"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.client.force_login(self.ortu)
        self.assertContains(self.client.get(reverse("profil_guru")), "guru@example.com")
        self.client.force_login(self.m.user)
        self.assertContains(self.client.get(reverse("murid")), reverse("skrining", args=[self.m.pk]))
        self.assertNotContains(self.client.get(reverse("profile")), "murid.invalid")

    def test_teacher_profile_shows_before_child_is_added(self):
        ortu = user("baru", ORANG_TUA)
        self.client.force_login(ortu)
        self.assertContains(self.client.get(reverse("profil_guru")), "Belum ada guru yang terhubung")
        HubunganGuru.objects.create(guru=self.guru, orang_tua=ortu)
        resp = self.client.get(reverse("profil_guru"))
        self.assertContains(resp, "mailto:guru@example.com")
        self.assertContains(resp, "Belum ada murid")
        self.assertContains(self.client.get(reverse("orang_tua")), "mailto:guru@example.com")
        murid(self.guru, ortu, "dina")
        resp = self.client.get(reverse("profil_guru"))
        self.assertContains(resp, "mailto:guru@example.com", count=1)
        self.assertContains(resp, "Dina")

    def test_lists_do_not_grow_queries(self):
        self.client.force_login(self.guru)
        with self.assertNumQueries(8):
            self.client.get(reverse("guru"))
        for i in range(4):
            murid(self.guru, self.ortu, f"anak{i}")
        with self.assertNumQueries(8):
            self.client.get(reverse("guru"))

    def test_no_dead_links_except_social_media(self):
        halaman = {self.guru: ["guru", "tambah", "tambah_orang_tua", "tambah_murid"], self.ortu: ["orang_tua", "profil_guru"], self.m.user: ["murid"]}
        for u, names in halaman.items():
            self.client.force_login(u)
            for name in names + ["home", "faq", "cara_kerja", "legal"]:
                html = self.client.get(reverse(name)).content.decode()
                mati = set(re.findall(r'href="#">([^<]*)<', html))
                self.assertLessEqual(mati, {"Instagram", "TikTok", "YouTube", "Facebook"}, name)

    def test_unknown_page_uses_binar_template(self):
        resp = self.client.get("/tidak-ada/")
        self.assertContains(resp, "Halaman tidak ditemukan", status_code=404)
