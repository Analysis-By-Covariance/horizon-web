from django.urls import path
from django.views.generic import TemplateView

from .views import akun, guru, orang_tua, skrining

urlpatterns = [
    path("cara-kerja/", TemplateView.as_view(template_name="umum/cara_kerja.html"), name="cara_kerja"),
    path("faq/", TemplateView.as_view(template_name="umum/faq.html"), name="faq"),
    path("legal/", TemplateView.as_view(template_name="umum/legal.html"), name="legal"),
    path("demo/", skrining.DemoView.as_view(), name="demo"),
    path("masuk/", akun.MasukView.as_view(), name="masuk"),
    path("daftar/", akun.DaftarGuruView.as_view(), name="daftar"),
    path("daftar/lengkapi/", akun.LengkapiGuruView.as_view(), name="lengkapi_guru"),
    path("accounts/signup/", akun.SignupRedirectView.as_view()),
    path("saya/", akun.HalamanSayaView.as_view(), name="halaman_saya"),
    path("ganti-sandi/", akun.GantiSandiView.as_view(), name="ganti_sandi"),
    path("guru/", guru.GuruView.as_view(), name="guru"),
    path("guru/tambah/", guru.TambahView.as_view(), name="tambah"),
    path("guru/tambah/orang-tua/", guru.TambahOrangTuaView.as_view(), name="tambah_orang_tua"),
    path("guru/tambah/murid/", guru.TambahMuridView.as_view(), name="tambah_murid"),
    path("guru/orang-tua/<int:pk>/sandi/", guru.SandiOrangTuaView.as_view(), name="sandi_orang_tua"),
    path("guru/akun-baru/", guru.AkunBaruView.as_view(), name="akun_baru"),
    path("guru/murid/<int:pk>/", guru.DetailMuridView.as_view(), name="detail_murid"),
    path("guru/murid/<int:pk>/atur/", guru.AturMuridView.as_view(), name="atur_murid"),
    path("guru/orang-tua/<int:pk>/", guru.DetailOrangTuaView.as_view(), name="detail_orang_tua"),
    path("orang-tua/", orang_tua.OrangTuaView.as_view(), name="orang_tua"),
    path("orang-tua/guru/", orang_tua.ProfilGuruView.as_view(), name="profil_guru"),
    path("orang-tua/anak/<int:pk>/", orang_tua.DetailAnakView.as_view(), name="detail_anak"),
    path("orang-tua/anak/<int:pk>/hapus/", orang_tua.HapusHasilView.as_view(), name="hapus_hasil"),
    path("perjanjian/<int:pk>/", orang_tua.PerjanjianView.as_view(), name="perjanjian"),
    path("murid/", skrining.MuridView.as_view(), name="murid"),
    path("skrining/<int:pk>/", skrining.SkriningView.as_view(), name="skrining"),
    path("skrining/<int:pk>/kirim/", skrining.KirimSkriningView.as_view(), name="kirim_skrining"),
]
