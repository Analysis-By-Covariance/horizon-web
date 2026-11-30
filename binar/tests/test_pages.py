import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from binar.models import GuruProfile
from binar.roles import GURU, MURID, ORANG_TUA

User = get_user_model()
PASSWORD = "a-Strong-pass-123"
ROLE_PAGES = {GURU: "guru", ORANG_TUA: "orang_tua", MURID: "murid"}


def make_user(name, group=None):
    user = User.objects.create_user(name, f"{name}@example.com", PASSWORD)
    if group:
        user.groups.add(Group.objects.get_or_create(name=group)[0])
    return user


class PublicPageTests(TestCase):
    def test_public_pages_open(self):
        for name in ["home", "cara_kerja", "faq", "masuk", "daftar", "account_login"]:
            with self.subTest(name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_home_shows_landing(self):
        self.assertContains(self.client.get(reverse("home")), "Bantu Anak ADHD belajar lebih inklusif")

    def test_login_shows_chosen_role(self):
        resp = self.client.get(reverse("account_login"), {"peran": "orang_tua"})
        self.assertContains(resp, "Masuk sebagai orang tua")

    def test_login_ignores_unknown_role(self):
        resp = self.client.get(reverse("account_login"), {"peran": "<b>x</b>"})
        self.assertNotContains(resp, "<b>x</b>")

    def test_other_account_pages_open(self):
        self.assertEqual(self.client.get(reverse("account_reset_password")).status_code, 200)


class DaftarTests(TestCase):
    def data(self, **extra):
        return {
            "nama": "Bu Rina", "sekolah": "SD 1", "email": "rina@example.com",
            "password1": PASSWORD, "setuju": "on", **extra,
        }

    def test_creates_teacher_and_opens_teacher_page(self):
        resp = self.client.post(reverse("daftar"), self.data())
        self.assertRedirects(resp, reverse("guru"))
        user = User.objects.get(email="rina@example.com")
        self.assertEqual(user.display_name, "Bu Rina")
        self.assertTrue(user.username)
        self.assertTrue(user.groups.filter(name=GURU).exists())
        self.assertEqual(GuruProfile.objects.get(user=user).sekolah, "SD 1")

    def test_required_fields(self):
        for field in ["nama", "sekolah", "email", "password1", "setuju"]:
            with self.subTest(field):
                data = self.data()
                data.pop(field)
                resp = self.client.post(reverse("daftar"), data)
                self.assertEqual(resp.status_code, 200)
                self.assertIn(field, resp.context["form"].errors)
        self.assertFalse(User.objects.exists())

    def test_rejects_duplicate_email(self):
        make_user("rina")
        resp = self.client.post(reverse("daftar"), self.data(email="RINA@example.com"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(User.objects.count(), 1)

    def test_rejects_short_password(self):
        resp = self.client.post(reverse("daftar"), self.data(password1="abc123"))
        self.assertIn("password1", resp.context["form"].errors)

    def test_old_signup_page_goes_to_daftar(self):
        self.assertRedirects(self.client.get(reverse("account_signup")), reverse("daftar"))


class RoleTests(TestCase):
    def login(self, name, **params):
        form_page = self.client.get(reverse("account_login"), params)
        target = re.search(r'name="next" value="([^"]+)"', form_page.content.decode()).group(1)
        return self.client.post(
            reverse("account_login"), {"login": name, "password": PASSWORD, "next": target}, follow=True
        )

    def test_login_opens_own_page(self):
        for group, page in ROLE_PAGES.items():
            with self.subTest(group):
                make_user(page, group)
                self.assertRedirects(self.login(page), reverse(page))
                self.client.post(reverse("account_logout"))

    def test_login_without_role_opens_home(self):
        make_user("bob")
        self.assertRedirects(self.login("bob"), reverse("home"))

    def test_login_keeps_requested_page(self):
        make_user("rina", GURU)
        self.assertRedirects(self.login("rina", next=reverse("profile")), reverse("profile"))

    def test_login_ignores_other_site(self):
        make_user("rina", GURU)
        resp = self.login("rina", next="https://example.org/")
        self.assertTrue(resp.redirect_chain)
        self.assertFalse(any("example.org" in url for url, _ in resp.redirect_chain))

    def test_own_page_needs_login(self):
        resp = self.client.get(reverse("halaman_saya"))
        self.assertRedirects(resp, f"{reverse('account_login')}?next={reverse('halaman_saya')}")

    def test_role_groups_exist_after_migrate(self):
        self.assertEqual(Group.objects.filter(name__in=ROLE_PAGES).count(), 3)

    def test_each_role_only_opens_its_page(self):
        for group, own in ROLE_PAGES.items():
            user = make_user(own, group)
            self.client.force_login(user)
            for page in ROLE_PAGES.values():
                with self.subTest(group=group, page=page):
                    expected = 200 if page == own else 403
                    self.assertEqual(self.client.get(reverse(page)).status_code, expected)

    def test_no_role_is_forbidden(self):
        self.client.force_login(make_user("bob"))
        for page in ROLE_PAGES.values():
            self.assertEqual(self.client.get(reverse(page)).status_code, 403)

    def test_anonymous_goes_to_login(self):
        for page in ROLE_PAGES.values():
            resp = self.client.get(reverse(page))
            self.assertRedirects(resp, f"{reverse('account_login')}?next={reverse(page)}")

    def test_superuser_opens_every_page(self):
        self.client.force_login(User.objects.create_superuser("root", "root@example.com", PASSWORD))
        for page in ROLE_PAGES.values():
            self.assertEqual(self.client.get(reverse(page)).status_code, 200)

    def test_masuk_skips_when_logged_in(self):
        self.client.force_login(make_user("rina", GURU))
        self.assertRedirects(self.client.get(reverse("masuk")), reverse("guru"))

    def test_logout(self):
        self.client.force_login(make_user("rina", GURU))
        self.assertRedirects(self.client.post(reverse("account_logout")), reverse("home"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_profile_opens(self):
        self.client.force_login(make_user("rina", GURU))
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)


class DetailMuridTests(TestCase):
    def test_teacher_opens_detail_from_list(self):
        self.client.force_login(make_user("rina", GURU))
        guru = self.client.get(reverse("guru"))
        for nomor in (1, 2, 5):
            url = reverse("detail_murid", args=[nomor])
            self.assertContains(guru, f'href="{url}"')
            self.assertContains(self.client.get(url), f"<h1>Murid {nomor}</h1>")

    def test_student_without_result_is_not_found(self):
        self.client.force_login(make_user("rina", GURU))
        for nomor in (0, 3, 4, 6):
            self.assertEqual(self.client.get(reverse("detail_murid", args=[nomor])).status_code, 404)

    def test_other_roles_are_forbidden(self):
        for name, group in [("ortu", ORANG_TUA), ("anak", MURID), ("bob", None)]:
            self.client.force_login(make_user(name, group))
            self.assertEqual(self.client.get(reverse("detail_murid", args=[1])).status_code, 403)

    def test_anonymous_goes_to_login(self):
        url = reverse("detail_murid", args=[1])
        self.assertRedirects(self.client.get(url), f"{reverse('account_login')}?next={url}")


class NamaNavbarTests(TestCase):
    def profile_label(self, url):
        html = self.client.get(url).content.decode()
        return re.search(r'class="(?:profile|reg) name" href="[^"]+">([^<]*)<', html).group(1)

    def test_navbar_shows_display_name(self):
        for group, own in ROLE_PAGES.items():
            user = make_user(own, group)
            user.display_name = "Bu Rina"
            user.save()
            self.client.force_login(user)
            for page in [own, "home", "faq", "cara_kerja"]:
                with self.subTest(group=group, page=page):
                    self.assertEqual(self.profile_label(reverse(page)), "Bu Rina")

    def test_navbar_falls_back_to_username(self):
        self.client.force_login(make_user("bagas", GURU))
        self.assertEqual(self.profile_label(reverse("guru")), "bagas")

    def test_name_is_escaped(self):
        user = make_user("rina", GURU)
        user.display_name = "<b>x</b>"
        user.save()
        self.client.force_login(user)
        self.assertNotContains(self.client.get(reverse("guru")), "<b>x</b>")


class ProfilNavbarTests(TestCase):
    def test_profile_navbar_is_simple(self):
        for group, own in ROLE_PAGES.items():
            with self.subTest(group):
                self.client.force_login(make_user(own, group))
                html = self.client.get(reverse("profile")).content.decode()
                header = html.split("<header", 1)[1].split("</header>", 1)[0]
                self.assertIn(f'<a href="{reverse("halaman_saya")}">Kembali</a>', header)
                self.assertIn("Logout", header)
                for label in ["Cara Kerja", "FAQ", "Kontak", "Profil"]:
                    self.assertNotIn(label, header)


class LogoTests(TestCase):
    def logo_targets(self, url):
        html = self.client.get(url).content.decode()
        return re.findall(r'class="logo" href="([^"]+)"', html)

    def test_anonymous_logo_opens_landing(self):
        for name in ["home", "cara_kerja", "faq", "masuk", "daftar", "account_login"]:
            with self.subTest(name):
                targets = self.logo_targets(reverse(name))
                self.assertTrue(targets)
                self.assertEqual(set(targets), {reverse("home")})

    def test_logged_in_logo_opens_own_page(self):
        for group, own in ROLE_PAGES.items():
            self.client.force_login(make_user(own, group))
            for name in ["home", "cara_kerja", "faq", "profile", own]:
                with self.subTest(group=group, page=name):
                    targets = self.logo_targets(reverse(name))
                    self.assertTrue(targets)
                    self.assertEqual(set(targets), {reverse("halaman_saya")})
            self.assertRedirects(self.client.get(reverse("halaman_saya")), reverse(own))

    def test_detail_murid_logo_opens_teacher_page(self):
        self.client.force_login(make_user("rina", GURU))
        targets = self.logo_targets(reverse("detail_murid", args=[1]))
        self.assertEqual(set(targets), {reverse("halaman_saya")})


class DetailOrangTuaTests(TestCase):
    def test_teacher_opens_detail_from_list(self):
        self.client.force_login(make_user("rina", GURU))
        guru = self.client.get(reverse("guru"))
        for nomor in (1, 2, 3, 5):
            url = reverse("detail_orang_tua", args=[nomor])
            self.assertContains(guru, f'href="{url}"')
            self.assertContains(self.client.get(url), f"<h1>Orang tua Murid {nomor}</h1>")

    def test_student_link_only_when_result_exists(self):
        self.client.force_login(make_user("rina", GURU))
        for nomor, ada in [(1, 1), (3, 0)]:
            resp = self.client.get(reverse("detail_orang_tua", args=[nomor]))
            self.assertContains(resp, f'href="{reverse("detail_murid", args=[nomor])}"', count=ada)

    def test_parent_without_agreement_is_not_found(self):
        self.client.force_login(make_user("rina", GURU))
        for nomor in (0, 4, 6):
            self.assertEqual(self.client.get(reverse("detail_orang_tua", args=[nomor])).status_code, 404)

    def test_other_roles_are_forbidden(self):
        for name, group in [("ortu", ORANG_TUA), ("anak", MURID), ("bob", None)]:
            self.client.force_login(make_user(name, group))
            self.assertEqual(self.client.get(reverse("detail_orang_tua", args=[1])).status_code, 403)

    def test_anonymous_goes_to_login(self):
        url = reverse("detail_orang_tua", args=[1])
        self.assertRedirects(self.client.get(url), f"{reverse('account_login')}?next={url}")
