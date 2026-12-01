from django.contrib.auth.models import Group
from django.urls import reverse

GURU = "Guru"
ORANG_TUA = "Orang Tua"
MURID = "Murid"

ROLE_URL_NAMES = {GURU: "guru", ORANG_TUA: "orang_tua", MURID: "murid"}
PERAN = {url_name: group for group, url_name in ROLE_URL_NAMES.items()}


def role_name(user):
    names = set(user.groups.values_list("name", flat=True))
    for group, url_name in ROLE_URL_NAMES.items():
        if group in names:
            return url_name
    return None


def role_url(user):
    name = role_name(user)
    return reverse(name) if name else None


def landing_url(user):
    url = role_url(user)
    if url:
        return url
    return reverse("lengkapi_guru") if needs_teacher_data(user) else reverse("home")


def needs_teacher_data(user):
    return not user.is_superuser and role_url(user) is None and user.socialaccount_set.exists()


def has_role(user, group):
    return user.is_superuser or user.groups.filter(name=group).exists()


def create_role_groups(sender, **kwargs):
    for name in ROLE_URL_NAMES:
        Group.objects.get_or_create(name=name)
