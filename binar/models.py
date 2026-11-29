from django.conf import settings
from django.db import models


class GuruProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="guru_profile"
    )
    sekolah = models.CharField(max_length=150)

    def __str__(self):
        return f"{self.user} ({self.sekolah})"
