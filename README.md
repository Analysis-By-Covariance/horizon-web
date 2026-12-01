<img width="125" height="137" alt="image" src="https://github.com/user-attachments/assets/966a0a5f-a29e-492d-9501-e6818bf8b8cd" /> <img width="459" height="183" alt="image" src="https://github.com/user-attachments/assets/e533608c-4848-4d9f-8c05-e74e2278f879" />

<br/>
Proyek Ini Dibuat Oleh Mahasiswa Universitas Indonesia:
1. Anindya Raihani Hasan
2. Jehezkiel Jefferson I Latupeirissa
3. Vincent Leow Vintizei

# BINAR
BINAR adalah website skrining awal dan rekomendasi untuk anak ADHD usia SD. Anak bermain game singkat, lalu guru dan orang tua melihat catatan hasilnya dan menentukan langkah berikutnya bersama. BINAR bukan alat diagnosis. Diagnosis ADHD hanya bisa diberikan oleh psikolog atau dokter.
Website: https://binar-id.vercel.app
Repo Github: https://github.com/Analysis-By-Covariance/horizon-web


## Latar Belakang
Baca paper & ppt untuk analisis lebih lanjut: 
https://drive.google.com/drive/folders/1pVolmtB3xIoSa-XcP1cvSSxQF6y57kSD?usp=sharing

Anak dengan ADHD sering terlambat dikenali, padahal pendampingan di kelas dan di rumah bisa dimulai lebih awal. Beberapa penelitian di Indonesia menunjukkan masalah ini:

- 8,09% dari 173 anak usia 6-12 tahun yang diperiksa psikolog di Yogyakarta dan Sleman didiagnosis ADHD [Wimbarti & Kusrohmaniah, 2023]
- 8% dari 75 siswa SD negeri di Padang Timur terjaring ADHD lewat kuesioner orang tua dan guru [Novriana et al., 2014]
- 55,2% dari 96 guru SD inklusif di Jakarta masih berpengetahuan rendah tentang ADHD [Rizka et al., 2021]

Ada dua hal yang membuat pendidikan anak ADHD belum inklusif. Di sekolah, guru memegang banyak murid sehingga tidak punya data khusus tentang anak ADHD. Di rumah, skrining terasa mahal dan harus ke psikolog, sehingga tanda ADHD baru disadari belakangan.

## Tujuan

1. Membantu guru dan orang tua mengenali tanda ADHD lebih awal lewat kegiatan yang singkat.
2. Memberi data tiap murid dalam bahasa yang mudah dibaca guru dan orang tua.
3. Menghubungkan guru dan orang tua lewat saran, latihan, dan langkah berikutnya yang jelas.
4. Menjaga data dan kenyamanan anak selama skrining.
5. Mendukung pendidikan inklusif bagi anak ADHD di sekolah dasar.

## Fitur

### Skrining lewat game

| Game | Aspek yang dilihat |
| --- | --- |
| Cari bintang | Perhatian dan kontrol impuls |
| Sortir kartu | Fleksibilitas kognitif |
| Urutan kotak | Memori |

Anak mengerjakan sendiri, bisa mendengarkan petunjuk, melewati game, atau berhenti kapan saja. Bagian yang dilewati tidak dianggap salah, dan anak tidak melihat hasilnya.

### Kamera dengan izin orang tua

Kalau orang tua mengizinkan, kamera membaca gerak badan, arah wajah, arah mata, dan ekspresi selama bermain. Gambar diolah di perangkat anak, tidak dikirim, dan tidak disimpan. Yang disimpan hanya angka hasilnya. Ekspresi hanya menjadi catatan dan tidak menentukan hasil.

### Hasil dan perkembangan

Guru dan orang tua melihat ringkasan, penjelasan tiap aspek, riwayat skrining, dan tabel perkembangan. Hasil bisa diunduh atau dicetak.

### Rekomendasi guru

Guru memilih langkah berikutnya, saran di kelas, saran di rumah, latihan, dan menulis catatan. Rekomendasi bisa disimpan sebagai draf, lalu dikirim ke orang tua. Guru tahu kapan rekomendasinya sudah dibaca.

Saran awal dipilih AI dari daftar saran BINAR. AI hanya menerima kelas dan status tiap aspek, tanpa nama, sekolah, email, atau gambar. Kalau AI tidak tersedia, BINAR memakai saran baku.

### Latihan murid

Guru dapat memberi latihan berupa game pendek dengan target 3, 5, atau 7 kali. Kemajuannya terlihat oleh guru dan orang tua.

### Akun dan perjanjian

- Hanya guru yang bisa mendaftar, lewat email atau Google. Akun orang tua dan murid dibuat oleh guru.
- Skrining baru bisa dimulai setelah guru dan orang tua menyetujui perjanjian.
- Orang tua bisa mencabut persetujuan, mengatur izin kamera, dan menghapus hasil kapan saja.

### Halaman umum

Beranda, cara kerja, FAQ, aturan legal, demo game, dan contoh hasil bisa dibuka tanpa akun. Tampilan menyesuaikan laptop, tablet, dan HP.

## Tech Stack

| Bagian | Teknologi |
| --- | --- |
| Backend | Python 3.12, Django 6.1 |
| Akun | django-allauth (email dan Google) |
| Frontend | HTML, CSS, JavaScript, htmx |
| Database | PostgreSQL di Neon, SQLite untuk komputer sendiri |
| Computer vision | MediaPipe Pose Landmarker dan Face Landmarker di browser |
| Suara petunjuk | Web Speech API |
| Saran AI | Cloudflare Workers AI (Llama 3.3 70B) |
| Video dan karakter | Blender |
| Deployment | Vercel, WhiteNoise |
| Pengujian | Django test, GitHub Actions |

## Cara Penggunaan

### Mencoba tanpa akun

1. Buka https://binar-id.vercel.app, lalu klik **Ayo mulai**.
2. Centang siap, klik **Mulai**, lalu mainkan tiga game.
3. Klik **Lihat contoh hasil** untuk melihat tampilan guru dan orang tua.

### Guru

1. Klik **Daftar**, lalu isi nama, sekolah, email, dan kata sandi, atau pakai akun Google.
2. Klik **Tambahkan orang tua/murid**. Buat akun orang tua dulu, lalu akun murid.
3. Berikan email dan kata sandinya kepada orang tua dan murid.
4. Setelah murid selesai skrining, klik **Detail**, lalu **Buat rekomendasi**.
5. Pilih langkah berikutnya, saran, dan latihan, lalu klik **Kirim ke orang tua**.

### Orang tua

1. Masuk dengan akun dari guru, lalu ganti kata sandi.
2. Baca dan setujui perjanjian. Izin kamera boleh dikosongkan.
3. Klik **Detail** pada nama anak untuk melihat hasil dan rekomendasi guru.

### Murid

1. Masuk dengan akun dari guru, lalu klik **Ayo main**.
2. Duduk nyaman, nyalakan kamera kalau diizinkan, lalu mainkan game satu per satu.
3. Kalau guru memberi latihan, latihan muncul di halaman murid.

### Menjalankan di komputer sendiri

Perlu Python 3.12 dan Git.

```
git clone https://github.com/Analysis-By-Covariance/horizon-web.git
cd horizon-web
python -m venv venv
```

Aktifkan venv, pasang kebutuhannya, lalu salin pengaturan.

Windows:

```
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

macOS dan Linux:

```
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Siapkan database, lalu jalankan:

```
python manage.py migrate
python manage.py runserver
```

Buka http://localhost:8000. Tanpa mengisi `.env`, BINAR memakai SQLite, email tampil di terminal, dan saran memakai daftar baku.

Untuk mengisi data contoh (satu guru, dua orang tua, empat murid):

```
python manage.py isi_contoh
```

Perintah ini meminta satu kata sandi untuk semua akun contoh, lalu menampilkan emailnya. Untuk menghapusnya, jalankan `python manage.py isi_contoh --hapus`.

Untuk menjalankan tes:

```
python manage.py test
```
