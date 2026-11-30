import io
import json
import re
import uuid
from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from binar import penilaian, saran
from binar.models import HasilAspek, Murid, Skrining
from binar.roles import GURU, MURID, ORANG_TUA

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


def payload(perhatian=None, impuls=None, memori=None, **extra):
    game = {}
    if perhatian is not None:
        game["perhatian"] = {"trial": perhatian, "durasi": 80}
    if impuls is not None:
        game["impuls"] = {"trial": impuls, "durasi": 70}
    if memori is not None:
        game["memori"] = {"trial": memori, "durasi": 90}
    return {"kode": str(uuid.uuid4()), "game": game, "bantuan": {}, "kamera": None, **extra}


BAIK = {
    "perhatian": trials(15, 33, 15, 0),
    "impuls": trials(30, 10, 30, 1),
    "memori": [{"panjang": p, "benar": p < 5} for p in (2, 2, 3, 3, 4, 4, 5, 5)],
}
KURANG = {
    "perhatian": trials(15, 33, 6, 0),
    "impuls": trials(30, 10, 30, 9),
    "memori": [{"panjang": 2, "benar": False}, {"panjang": 2, "benar": False}],
}


class PenilaianTests(TestCase):
    def nilai(self, data, usia=8, izin=False):
        return {str(h["aspek"]): h for h in penilaian.nilai(penilaian.baca(data), usia, izin)}

    def status(self, *args, **kwargs):
        return {a: str(h["status"]) for a, h in self.nilai(*args, **kwargs).items()}

    def test_good_play(self):
        self.assertEqual(self.status(payload(**BAIK)), {
            "perhatian": "sesuai", "impuls": "sesuai", "memori": "sesuai", "gerak": "tidak_dinilai"})

    def test_needs_attention(self):
        s = self.status(payload(**KURANG))
        self.assertEqual([s[a] for a in ("perhatian", "impuls", "memori")], ["perlu"] * 3)

    def test_skipped_game_is_not_wrong(self):
        s = self.status(payload(impuls=BAIK["impuls"], perhatian=trials(2, 3, 0, 0)))
        self.assertEqual((s["perhatian"], s["impuls"], s["memori"]), ("tidak_dinilai", "sesuai", "tidak_dinilai"))

    def test_random_pressing_is_not_scored(self):
        s = self.status(payload(perhatian=trials(15, 33, 15, 33), impuls=trials(30, 10, 5, 0), memori=BAIK["memori"]))
        self.assertEqual((s["perhatian"], s["impuls"]), ("tidak_dinilai", "tidak_dinilai"))

    def test_memory_stopped_early_is_not_wrong(self):
        s = self.status(payload(impuls=BAIK["impuls"], memori=[{"panjang": 2, "benar": True}, {"panjang": 2, "benar": False}]))
        self.assertEqual(s["memori"], "tidak_dinilai")

    def test_age_changes_limit(self):
        data = payload(impuls=trials(30, 20, 30, 9))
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
            with self.subTest(str(jawaban)), self.assertLogs("binar.saran", "WARNING"):
                self.assertEqual(self.ai(jawaban)[0][1], "baku")

    @override_settings(AI_ACCOUNT_ID="a", AI_TOKEN="t", AI_MODEL="m")
    def test_network_error_falls_back(self):
        with patch("urllib.request.urlopen", side_effect=TimeoutError), self.assertLogs("binar.saran", "WARNING"):
            self.assertEqual(saran.pilih(2, self.status)[1], "baku")

    def test_codes_are_unique(self):
        kode = [k for a in saran.DAFTAR.values() for t in a.values() for k in t]
        self.assertEqual(len(kode), len(set(kode)))


class TambahMuridTests(TestCase):
    def setUp(self):
        self.guru = user("guru", GURU)
        self.client.force_login(self.guru)

    def data(self, **extra):
        return {
            "nama_murid": "Bima", "kelas": "2", "tanggal_lahir": lahir(8).isoformat(), "username_murid": "bima.1",
            "nama_orang_tua": "Pak Adi", "email_orang_tua": "Adi@Example.com", "setuju": "on", **extra,
        }

    def tambah(self, **extra):
        return self.client.post(reverse("tambah_murid"), self.data(**extra), follow=True)

    def test_creates_accounts_and_child_can_log_in(self):
        resp = self.tambah()
        m = Murid.objects.get()
        self.assertEqual((m.guru, m.orang_tua.email), (self.guru, "adi@example.com"))
        self.assertTrue(m.disetujui_guru)
        self.assertFalse(m.disetujui)
        sandi = resp.context["akun"]["sandi"]
        self.assertContains(resp, sandi)
        self.assertRedirects(self.client.get(reverse("akun_baru")), reverse("guru"))
        self.client.post(reverse("account_logout"))
        self.client.post(reverse("account_login"), {"login": "bima.1", "password": sandi})
        self.assertRedirects(self.client.get(reverse("halaman_saya")), reverse("murid"))
        self.assertContains(self.client.get(reverse("murid")), "Tunggu, ya")

    @override_settings(EMAIL_AKTIF=False)
    def test_parent_link_sets_password(self):
        resp = self.tambah()
        tautan = resp.context["akun"]["tautan"]
        self.client.post(reverse("account_logout"))
        form = self.client.get(tautan, follow=True)
        self.assertEqual(form.status_code, 200)
        resp = self.client.post(form.request["PATH_INFO"], {"password1": PASSWORD, "password2": PASSWORD})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(int(self.client.session["_auth_user_id"]), Murid.objects.get().orang_tua_id)
        self.assertRedirects(self.client.get(reverse("halaman_saya")), reverse("orang_tua"))

    @override_settings(EMAIL_AKTIF=True)
    def test_parent_email_and_no_link_shown(self):
        resp = self.tambah()
        self.assertNotIn("tautan", resp.context["akun"])
        self.assertEqual(mail.outbox[0].to, ["adi@example.com"])

    def test_active_parent_never_gets_link(self):
        user("adi", ORANG_TUA)
        resp = self.tambah()
        self.assertEqual(resp.context["akun"]["jenis"], "aktif")
        m = Murid.objects.get()
        resp = self.client.post(reverse("atur_murid", args=[m.pk]), {"aksi": "undang"}, follow=True)
        self.assertNotIn("tautan", resp.context["akun"])
        self.assertEqual(len(mail.outbox), 0)

    def test_two_children_share_parent(self):
        self.tambah()
        self.tambah(username_murid="sari", nama_murid="Sari")
        self.assertEqual(Murid.objects.values("orang_tua").distinct().count(), 1)
        self.assertEqual(Murid.objects.count(), 2)

    def test_invalid_input(self):
        for extra, field in [
            ({"username_murid": "guru"}, "username_murid"), ({"username_murid": "A b"}, "username_murid"),
            ({"email_orang_tua": "guru@example.com"}, "email_orang_tua"), ({"email_orang_tua": "x@murid.invalid"}, "email_orang_tua"),
            ({"tanggal_lahir": lahir(30).isoformat()}, "tanggal_lahir"), ({"kelas": "7"}, "kelas"), ({"setuju": ""}, "setuju"),
        ]:
            with self.subTest(str(extra)):
                self.assertIn(field, self.client.post(reverse("tambah_murid"), self.data(**extra)).context["form"].errors)
        self.assertFalse(Murid.objects.exists())

    def test_new_child_password(self):
        self.tambah()
        m = Murid.objects.get()
        resp = self.client.post(reverse("atur_murid", args=[m.pk]), {"aksi": "sandi"}, follow=True)
        m.user.refresh_from_db()
        self.assertTrue(m.user.check_password(resp.context["akun"]["sandi"]))

    def test_child_default_name_is_escaped(self):
        self.tambah(nama_murid="<script>x</script>")
        self.assertNotContains(self.client.get(reverse("guru")), "<script>x")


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
        self.assertEqual(HasilAspek.objects.count(), 4)
        self.client.force_login(self.guru)
        self.assertContains(self.client.get(reverse("guru")), reverse("detail_murid", args=[self.m.pk]))
        resp = self.client.get(reverse("detail_murid", args=[self.m.pk]))
        self.assertContains(resp, "3 aspek perlu perhatian: Perhatian, Kontrol impuls, Memori.")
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
        self.assertContains(self.client.get(url), "Tidak ada aspek yang perlu perhatian dari 3 aspek")
        self.assertContains(self.client.get(url, {"skrining": lama.pk}), "3 aspek perlu perhatian")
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

    def test_lists_do_not_grow_queries(self):
        self.client.force_login(self.guru)
        with self.assertNumQueries(5):
            self.client.get(reverse("guru"))
        for i in range(4):
            murid(self.guru, self.ortu, f"anak{i}")
        with self.assertNumQueries(5):
            self.client.get(reverse("guru"))

    def test_no_dead_links_except_social_media(self):
        halaman = {self.guru: ["guru", "tambah_murid"], self.ortu: ["orang_tua", "profil_guru"], self.m.user: ["murid"]}
        for u, names in halaman.items():
            self.client.force_login(u)
            for name in names + ["home", "faq", "cara_kerja", "legal"]:
                html = self.client.get(reverse(name)).content.decode()
                mati = set(re.findall(r'href="#">([^<]*)<', html))
                self.assertLessEqual(mati, {"Instagram", "TikTok", "YouTube", "Facebook"}, name)

    def test_unknown_page_uses_binar_template(self):
        resp = self.client.get("/tidak-ada/")
        self.assertContains(resp, "Halaman tidak ditemukan", status_code=404)
