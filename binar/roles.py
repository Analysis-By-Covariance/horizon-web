from django.urls import reverse

from accounts.permissions import GURU, MURID, ORANG_TUA

ROLE_URL_NAMES = {GURU: "guru", ORANG_TUA: "orang_tua", MURID: "murid"}


def role_url(user):
    names = set(user.groups.values_list("name", flat=True))
    for group, url_name in ROLE_URL_NAMES.items():
        if group in names:
            return reverse(url_name)
    return None


def has_role(user, group):
    return user.is_superuser or user.groups.filter(name=group).exists()
