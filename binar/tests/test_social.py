from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlparse

from allauth.socialaccount.models import SocialAccount
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.urls import reverse

from binar.models import GuruProfile
from binar.roles import GURU, ORANG_TUA

User = get_user_model()
PASSWORD = "a-Strong-pass-123"
ADAPTER = "allauth.socialaccount.providers.google.views.GoogleOAuth2Adapter."
PROVIDERS = {
    **settings.SOCIALACCOUNT_PROVIDERS,
    "google": {
        **settings.SOCIALACCOUNT_PROVIDERS["google"],
        "APP": {"client_id": "uji", "secret": "uji", "key": ""},
    },
}


@override_settings(SOCIALACCOUNT_PROVIDERS=PROVIDERS)
class GoogleTests(TestCase):
    data = {"nama": "Bu Rina", "sekolah": "SD 1", "setuju": "on"}

    def google(self, email="rina@example.com", sub="1", process="login", peran=""):
        tujuan = reverse("halaman_saya") + (f"?peran={peran}" if peran else "")
        start = self.client.post(
            f"{reverse('google_login')}?{urlencode({'process': process, 'next': tujuan})}"
        )
        self.assertEqual(start.status_code, 302)
        target = urlparse(start["Location"])
        self.assertEqual(target.netloc, "accounts.google.com")
        state = parse_qs(target.query)["state"][0]
        identity = {"sub": sub, "email": email, "email_verified": True, "given_name": "Rina"}

        def complete(adapter, request, app, token, **kwargs):
            return adapter.get_provider().sociallogin_from_response(request, identity)

        with (
            patch(ADAPTER + "get_access_token_data", return_value={"access_token": "x"}),
            patch(ADAPTER + "complete_login", autospec=True, side_effect=complete),
        ):
            return self.client.get(
                reverse("google_callback"), {"state": state, "code": "x"}, follow=True
            )

    def user(self, name, group=None):
        user = User.objects.create_user(name, f"{name}@example.com", PASSWORD)
        if group:
            user.groups.add(Group.objects.get_or_create(name=group)[0])
        return user

    def test_button_shown_only_when_configured(self):
        for page in ["account_login", "daftar"]:
            with self.subTest(page):
                self.assertContains(self.client.get(reverse(page)), "dengan Google")
                with override_settings(SOCIALACCOUNT_PROVIDERS={}):
                    self.assertNotContains(self.client.get(reverse(page)), "dengan Google")

    def test_new_user_completes_data_and_becomes_teacher(self):
        resp = self.google()
        self.assertRedirects(resp, reverse("lengkapi_guru"))
        self.assertContains(resp, 'value="Rina"')
        self.assertEqual(self.client.get(reverse("guru")).status_code, 403)

        resp = self.client.post(reverse("lengkapi_guru"), self.data)
        self.assertRedirects(resp, reverse("guru"))
        user = User.objects.get()
        self.assertEqual(user.display_name, "Bu Rina")
        self.assertEqual(GuruProfile.objects.get(user=user).sekolah, "SD 1")

        self.client.post(reverse("account_logout"))
        self.assertRedirects(self.google(), reverse("guru"))
        self.assertEqual(User.objects.count(), 1)

    def test_all_fields_are_required(self):
        self.google()
        for field in self.data:
            with self.subTest(field):
                data = {k: v for k, v in self.data.items() if k != field}
                resp = self.client.post(reverse("lengkapi_guru"), data)
                self.assertIn(field, resp.context["form"].errors)
        self.assertFalse(User.objects.get().groups.filter(name=GURU).exists())

    def test_saya_and_masuk_open_form_until_completed(self):
        self.google()
        for page in ["halaman_saya", "masuk"]:
            self.assertRedirects(self.client.get(reverse(page)), reverse("lengkapi_guru"))

    def test_existing_email_is_not_taken_over(self):
        self.user("rina", ORANG_TUA)
        resp = self.google()
        self.assertContains(resp, "Akun belum terhubung")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(User.objects.count(), 1)
        self.assertFalse(SocialAccount.objects.exists())

    def test_parent_connects_then_logs_in_with_google(self):
        parent = self.user("ortu", ORANG_TUA)
        self.client.post(reverse("account_login"), {"login": "ortu", "password": PASSWORD})
        self.google(email="lain@example.com", process="connect")
        self.assertEqual(SocialAccount.objects.get().user, parent)
        self.client.post(reverse("account_logout"))
        self.assertRedirects(self.google(email="lain@example.com"), reverse("orang_tua"))
        self.assertFalse(parent.groups.filter(name=GURU).exists())

    def test_google_account_must_match_chosen_role(self):
        self.google(peran="guru")
        self.client.post(reverse("lengkapi_guru"), self.data)
        self.client.post(reverse("account_logout"))
        self.assertRedirects(self.google(peran="guru"), reverse("guru"))
        self.client.post(reverse("account_logout"))
        for peran in ["orang_tua", "murid"]:
            with self.subTest(peran):
                resp = self.google(peran=peran)
                self.assertRedirects(resp, f"{reverse('account_login')}?peran={peran}&akun=guru")
                self.assertContains(resp, "Akun tadi terdaftar sebagai <b>guru</b>")
                self.assertNotIn("_auth_user_id", self.client.session)

    def test_only_teacher_can_sign_up_with_google(self):
        for peran in ["orang_tua", "murid"]:
            with self.subTest(peran):
                self.assertContains(self.google(peran=peran), "Akun belum terhubung")
                self.assertFalse(User.objects.exists())
        self.assertRedirects(self.google(peran="guru"), reverse("lengkapi_guru"))

    def test_student_page_has_no_google_button(self):
        for peran, ada in [("guru", True), ("orang_tua", True), ("murid", False), ("", True)]:
            with self.subTest(peran):
                resp = self.client.get(reverse("account_login"), {"peran": peran})
                self.assertEqual("dengan Google" in resp.content.decode(), ada)

    def test_google_always_asks_which_account(self):
        self.assertIn("prompt=select_account", self.client.post(reverse("google_login"))["Location"])

    def test_connections_page_opens(self):
        self.client.force_login(self.user("ortu", ORANG_TUA))
        self.assertEqual(self.client.get(reverse("socialaccount_connections")).status_code, 200)

    def test_form_closed_for_other_accounts(self):
        self.assertRedirects(
            self.client.get(reverse("lengkapi_guru")),
            f"{reverse('account_login')}?next={reverse('lengkapi_guru')}",
        )
        for name, group, page in [("ortu", ORANG_TUA, "orang_tua"), ("bob", None, "home")]:
            with self.subTest(name):
                user = self.user(name, group)
                self.client.force_login(user)
                resp = self.client.post(reverse("lengkapi_guru"), self.data)
                self.assertRedirects(resp, reverse(page))
                self.assertFalse(user.groups.filter(name=GURU).exists())

    def test_cancel_shows_page(self):
        start = self.client.post(reverse("google_login"))
        state = parse_qs(urlparse(start["Location"]).query)["state"][0]
        resp = self.client.get(
            reverse("google_callback"), {"state": state, "error": "access_denied"}, follow=True
        )
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
