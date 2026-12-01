from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from binar.roles import GURU

User = get_user_model()
PASSWORD = "a-Strong-pass-123"


class EmailTests(TestCase):
    def signup(self):
        return self.client.post(reverse("daftar"), {
            "nama": "Bu Rina", "sekolah": "SD 1", "email": "rina@example.com",
            "password1": PASSWORD, "setuju": "on",
        })

    @override_settings(ACCOUNT_EMAIL_VERIFICATION="mandatory")
    def test_teacher_must_verify_email_before_login(self):
        resp = self.signup()
        self.assertRedirects(resp, reverse("account_email_verification_sent"))
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(mail.outbox[0].to, ["rina@example.com"])
        self.assertTrue(User.objects.get().groups.filter(name=GURU).exists())

        EmailAddress.objects.update(verified=True)
        resp = self.client.post(reverse("account_login"), {
            "login": "rina@example.com", "password": PASSWORD, "next": reverse("halaman_saya"),
        })
        self.assertRedirects(resp, reverse("halaman_saya"), fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse("halaman_saya")), reverse("guru"))

    def test_password_reset_sends_email(self):
        self.signup()
        self.client.post(reverse("account_logout"))
        mail.outbox.clear()
        resp = self.client.post(reverse("account_reset_password"), {"email": "rina@example.com"})
        self.assertRedirects(resp, reverse("account_reset_password_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/accounts/password/reset/key/", mail.outbox[0].body)
        self.assertTrue(mail.outbox[0].subject.startswith("[BINAR]"))
        self.assertNotIn("example.com!", mail.outbox[0].body)


class ProfileTests(TestCase):
    def test_profile_can_be_updated(self):
        user = User.objects.create_user("rina", "rina@example.com", PASSWORD)
        self.client.force_login(user)
        resp = self.client.post(reverse("profile"), {"display_name": "Bu Rina", "avatar_url": ""})
        self.assertRedirects(resp, reverse("profile"))
        user.refresh_from_db()
        self.assertEqual(user.display_name, "Bu Rina")

    def test_htmx_profile_returns_form_only(self):
        self.client.force_login(User.objects.create_user("rina", "rina@example.com", PASSWORD))
        resp = self.client.get(reverse("profile"), headers={"HX-Request": "true"})
        self.assertTemplateUsed(resp, "accounts/partials/profile_form.html")
        self.assertNotContains(resp, "<html")
