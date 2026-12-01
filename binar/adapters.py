from urllib.parse import parse_qs, urlparse

from allauth.socialaccount.models import SocialApp
from django.http import Http404

from accounts.adapters import SocialAccountAdapter as AkunSosialAdapter


class SocialAccountAdapter(AkunSosialAdapter):
    def get_app(self, request, provider, client_id=None):
        try:
            return super().get_app(request, provider, client_id=client_id)
        except SocialApp.DoesNotExist:
            raise Http404 from None

    def is_open_for_signup(self, request, sociallogin):
        tujuan = parse_qs(urlparse(sociallogin.state.get("next") or "").query)
        if tujuan.get("peran", ["guru"])[0] != "guru":
            return False
        return super().is_open_for_signup(request, sociallogin)
