from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import redirect
from django.utils.cache import add_never_cache_headers

from .models import SandiAwal
from .roles import has_role


class SandiSendiriMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and SandiAwal.objects.filter(user=request.user).exists():
            return redirect("ganti_sandi")
        response = super().dispatch(request, *args, **kwargs)
        add_never_cache_headers(response)
        return response


class RoleRequiredMixin(SandiSendiriMixin, UserPassesTestMixin):
    role = None

    def test_func(self):
        return has_role(self.request.user, self.role)
