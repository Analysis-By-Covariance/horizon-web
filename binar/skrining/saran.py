import json
import logging
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)

TEMPAT = ("kelas", "rumah")
MAKS_SARAN = 3
BATAS_WAKTU = 6

DAFTAR = {
    "perhatian": {
        "kelas": {
            "pk1": "Beri satu instruksi pendek setiap kali.",
            "pk2": "Bagi tugas panjang menjadi beberapa bagian kecil.",
            "pk3": "Pilih tempat duduk yang jauh dari pintu dan jendela.",
            "pk4": "Beri jeda singkat di antara kegiatan.",
            "pk5": "Sepakati tanda kecil untuk mengingatkan murid kembali ke tugas.",
        },
        "rumah": {
            "pr1": "Siapkan tempat belajar yang tenang dan rapi.",
            "pr2": "Matikan televisi dan simpan gawai saat belajar.",
            "pr3": "Belajar sebentar, lalu istirahat sebentar.",
            "pr4": "Puji saat anak menyelesaikan satu bagian tugas.",
        },
    },
    "impuls": {
        "kelas": {
            "ik1": "Buat aturan giliran yang jelas dan mudah dilihat.",
            "ik2": "Ajak murid berhenti dan menarik napas sebelum menjawab.",
            "ik3": "Puji segera saat murid berhasil menunggu.",
            "ik4": "Ingatkan aturan sebelum kegiatan dimulai.",
        },
        "rumah": {
            "ir1": "Main game bergiliran bersama keluarga.",
            "ir2": "Buat aturan rumah yang singkat dan tetap.",
            "ir3": "Latih anak menghitung sampai tiga sebelum bertindak.",
            "ir4": "Beri tahu anak sebelum kegiatan berganti.",
        },
    },
    "memori": {
        "kelas": {
            "mk1": "Tulis langkah tugas di papan.",
            "mk2": "Minta murid mengulang instruksi dengan kata-katanya sendiri.",
            "mk3": "Pakai gambar atau contoh untuk setiap langkah.",
            "mk4": "Ulangi informasi penting di akhir pelajaran.",
        },
        "rumah": {
            "mr1": "Tempel daftar kegiatan harian yang mudah dilihat.",
            "mr2": "Beri satu sampai dua permintaan sekaligus.",
            "mr3": "Siapkan tas sekolah bersama memakai daftar.",
            "mr4": "Minta anak menceritakan kembali tugasnya.",
        },
    },
    "gerak": {
        "kelas": {
            "gk1": "Beri tugas yang melibatkan gerak, seperti membagikan buku.",
            "gk2": "Sisipkan peregangan singkat di antara pelajaran.",
            "gk3": "Izinkan murid berdiri saat mengerjakan tugas tertentu.",
        },
        "rumah": {
            "gr1": "Sediakan waktu bermain aktif setiap hari.",
            "gr2": "Selingi belajar dengan gerakan singkat.",
            "gr3": "Jaga jadwal tidur yang teratur.",
        },
    },
    "fleksibel": {
        "kelas": {
            "fk1": "Beri aba-aba 15 detik sebelum berpindah topik atau aturan tugas.",
            "fk2": "Tunjukkan satu contoh pengerjaan setiap kali jenis soal berubah.",
            "fk3": "Gunakan penanda visual atau warna berbeda untuk tiap bagian tugas.",
            "fk4": "Beri waktu jeda singkat saat transisi antar-pelajaran.",
        },
        "rumah": {
            "fr1": "Ingatkan anak beberapa menit sebelum waktu bermain atau belajar selesai.",
            "fr2": "Selesaikan satu kegiatan terlebih dahulu sebelum memulai kegiatan baru.",
            "fr3": "Gunakan jadwal harian bergambar agar perubahan kegiatan mudah diprediksi.",
            "fr4": "Beri pujian saat anak berhasil beralih ke kegiatan berikutnya dengan tenang.",
        },
    },
}


def baku(aspek_perlu):
    return {t: {a: list(DAFTAR[a][t])[:MAKS_SARAN] for a in aspek_perlu} for t in TEMPAT}


def _saring(jawaban, aspek_perlu):
    hasil = {}
    for tempat in TEMPAT:
        hasil[tempat] = {}
        for aspek in aspek_perlu:
            pilihan = jawaban[tempat][aspek]
            if not isinstance(pilihan, list):
                raise ValueError("jawaban bukan daftar")
            sah = [p for p in dict.fromkeys(str(p) for p in pilihan) if p in DAFTAR[aspek][tempat]]
            if not sah:
                raise ValueError("tidak ada pilihan yang sah")
            hasil[tempat][aspek] = sah[:MAKS_SARAN]
    return hasil


def _tanya(kelas, status):
    perlu = [a for a, s in status.items() if s == "perlu"]
    isi = {
        "kelas": kelas,
        "status": status,
        "pilihan": {t: {a: DAFTAR[a][t] for a in perlu} for t in TEMPAT},
    }
    body = {
        "messages": [
            {
                "role": "system",
                "content": (
                    "Pilih saran pendampingan anak SD. Untuk setiap tempat dan aspek di pilihan, "
                    "pilih paling banyak 3 kode yang paling cocok dengan kelas dan status anak. "
                    "Jangan membuat saran baru dan jangan memberi diagnosis. Jawab hanya JSON "
                    'dengan bentuk {"kelas": {"aspek": ["kode"]}, "rumah": {"aspek": ["kode"]}}.'
                ),
            },
            {"role": "user", "content": json.dumps(isi, ensure_ascii=False)},
        ],
        "max_tokens": 400,
        "temperature": 0,
    }
    request = urllib.request.Request(
        f"https://api.cloudflare.com/client/v4/accounts/{settings.AI_ACCOUNT_ID}/ai/run/{settings.AI_MODEL}",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {settings.AI_TOKEN}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=BATAS_WAKTU) as response:
        jawaban = json.loads(response.read(200_000))["result"]["response"]
    if isinstance(jawaban, dict):
        return jawaban
    return json.loads(jawaban[jawaban.index("{"):jawaban.rindex("}") + 1])


def pilih(kelas, status):
    perlu = [a for a, s in status.items() if s == "perlu"]
    if perlu and settings.AI_ACCOUNT_ID and settings.AI_TOKEN:
        try:
            return _saring(_tanya(kelas, status), perlu), "ai", settings.AI_MODEL
        except Exception as error:
            logger.warning("Saran AI gagal, memakai saran baku: %s", type(error).__name__)
    return baku(perlu), "baku", ""


def teks(saran, tempat):
    hasil = []
    for aspek, kode in (saran.get(tempat) or {}).items():
        kalimat = [DAFTAR[aspek][tempat][k] for k in kode if k in DAFTAR[aspek][tempat]]
        if kalimat:
            hasil.append((aspek, kalimat))
    return hasil
