from allauth.account.signals import password_changed, password_reset, password_set
from django.dispatch import receiver

from .models import SandiAwal


@receiver([password_changed, password_reset, password_set])
def sandi_sudah_diganti(sender, request, user, **kwargs):
    SandiAwal.objects.filter(user=user).delete()
