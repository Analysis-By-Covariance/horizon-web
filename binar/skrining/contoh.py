import uuid

KAMERA = {
    "frame": 800, "terbaca": 790, "detik": 160, "gerak": 0.12, "menoleh": 0.08,
    "wajah_frame": 800, "wajah": 780, "dinilai": 760, "lepas": 0.18,
    "senyum": 0.12, "kerut": 0.04, "mulut": 0.06, "terpejam": 0.01,
}


def permainan(terlewat=2, salah=1, kartu_salah=1, rentang=5, kamera=None):
    bintang = [
        {"target": True, "waktu": 460 + i * 37 % 150, "tekan": 1} for i in range(45 - terlewat)
    ]
    bintang += [{"target": True, "waktu": None, "tekan": 0}] * terlewat
    lain = [{"target": False, "waktu": 430, "tekan": 1}] * salah
    lain += [{"target": False, "waktu": None, "tekan": 0}] * (15 - salah)
    kartu = [
        {"fase": 1, "benar": True, "waktu": 0.9 + i % 4 / 10, "perseveratif": False}
        for i in range(12)
    ]
    kartu += [
        {"fase": 2, "benar": i >= kartu_salah, "waktu": 1.1 + i % 3 / 10, "perseveratif": i < kartu_salah}
        for i in range(12)
    ]
    memori = [{"panjang": p, "benar": True} for p in range(2, rentang + 1)]
    memori += [{"panjang": rentang + 1, "benar": False}] * 2
    return {
        "kode": str(uuid.uuid4()),
        "bantuan": {"memori": 1},
        "kamera": kamera,
        "game": {
            "perhatian": {"trial": bintang + lain, "durasi": 118},
            "fleksibel": {"trial": kartu, "durasi": 64},
            "memori": {"trial": memori, "durasi": 52},
        },
    }
