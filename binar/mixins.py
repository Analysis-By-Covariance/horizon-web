from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin

from .roles import has_role


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    role = None

    def test_func(self):
        return has_role(self.request.user, self.role)
