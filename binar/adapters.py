from urllib.parse import parse_qs, urlparse

from accounts.adapters import SocialAccountAdapter as AkunSosialAdapter


class SocialAccountAdapter(AkunSosialAdapter):
    def is_open_for_signup(self, request, sociallogin):
        tujuan = parse_qs(urlparse(sociallogin.state.get("next") or "").query)
        if tujuan.get("peran", ["guru"])[0] != "guru":
            return False
        return super().is_open_for_signup(request, sociallogin)
