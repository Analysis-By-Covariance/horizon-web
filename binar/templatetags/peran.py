from django import template
from django.urls import reverse

from ..roles import PERAN

register = template.Library()


@register.simple_tag
def halaman_peran(peran):
    return reverse("halaman_saya") + (f"?peran={peran}" if peran in PERAN else "")
