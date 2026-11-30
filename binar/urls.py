from django.urls import path
from django.views.generic import TemplateView

from . import views

urlpatterns = [
    path("cara-kerja/", TemplateView.as_view(template_name="binar/cara_kerja.html"), name="cara_kerja"),
    path("faq/", TemplateView.as_view(template_name="binar/faq.html"), name="faq"),
    path("masuk/", views.MasukView.as_view(), name="masuk"),
    path("daftar/", views.DaftarGuruView.as_view(), name="daftar"),
    path("accounts/signup/", views.SignupRedirectView.as_view()),
    path("saya/", views.HalamanSayaView.as_view(), name="halaman_saya"),
    path("guru/", views.GuruView.as_view(), name="guru"),
    path("orang-tua/", views.OrangTuaView.as_view(), name="orang_tua"),
    path("murid/", views.MuridView.as_view(), name="murid"),
]
