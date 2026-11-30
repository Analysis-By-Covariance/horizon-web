from django.urls import path
from django.views.generic import TemplateView

from . import views

urlpatterns = [
    path("cara-kerja/", TemplateView.as_view(template_name="binar/cara_kerja.html"), name="cara_kerja"),
    path("faq/", TemplateView.as_view(template_name="binar/faq.html"), name="faq"),
    path("legal/", TemplateView.as_view(template_name="binar/legal.html"), name="legal"),
    path("demo/", views.DemoView.as_view(), name="demo"),
    path("masuk/", views.MasukView.as_view(), name="masuk"),
    path("daftar/", views.DaftarGuruView.as_view(), name="daftar"),
    path("daftar/lengkapi/", views.LengkapiGuruView.as_view(), name="lengkapi_guru"),
    path("accounts/signup/", views.SignupRedirectView.as_view()),
    path("saya/", views.HalamanSayaView.as_view(), name="halaman_saya"),
    path("ganti-sandi/", views.GantiSandiView.as_view(), name="ganti_sandi"),
    path("guru/", views.GuruView.as_view(), name="guru"),
    path("guru/tambah/", views.TambahView.as_view(), name="tambah"),
    path("guru/tambah/orang-tua/", views.TambahOrangTuaView.as_view(), name="tambah_orang_tua"),
    path("guru/tambah/murid/", views.TambahMuridView.as_view(), name="tambah_murid"),
    path("guru/orang-tua/<int:pk>/sandi/", views.SandiOrangTuaView.as_view(), name="sandi_orang_tua"),
    path("guru/akun-baru/", views.AkunBaruView.as_view(), name="akun_baru"),
    path("guru/murid/<int:pk>/", views.DetailMuridView.as_view(), name="detail_murid"),
    path("guru/murid/<int:pk>/atur/", views.AturMuridView.as_view(), name="atur_murid"),
    path("guru/orang-tua/<int:pk>/", views.DetailOrangTuaView.as_view(), name="detail_orang_tua"),
    path("orang-tua/", views.OrangTuaView.as_view(), name="orang_tua"),
    path("orang-tua/guru/", views.ProfilGuruView.as_view(), name="profil_guru"),
    path("orang-tua/anak/<int:pk>/", views.DetailAnakView.as_view(), name="detail_anak"),
    path("orang-tua/anak/<int:pk>/hapus/", views.HapusHasilView.as_view(), name="hapus_hasil"),
    path("perjanjian/<int:pk>/", views.PerjanjianView.as_view(), name="perjanjian"),
    path("murid/", views.MuridView.as_view(), name="murid"),
    path("skrining/<int:pk>/", views.SkriningView.as_view(), name="skrining"),
    path("skrining/<int:pk>/kirim/", views.KirimSkriningView.as_view(), name="kirim_skrining"),
]
