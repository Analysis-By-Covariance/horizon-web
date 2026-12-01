import math
import uuid
from statistics import mean, pstdev

from ..models import HasilAspek

VERSI = "3"
A = HasilAspek.Aspek
S = HasilAspek.Status

BATAS = {
    "lewat": (0.30, 0.25, 0.20),
    "variasi": (0.45, 0.40, 0.35),
    "salah_tekan": (0.45, 0.35, 0.30),
    "biaya_ganti": (1.00, 0.80, 0.65),
    "perseveratif": (0.30, 0.25, 0.20),
    "rentang": (3, 3, 4),
    "gerak": (0.35, 0.30, 0.25),
    "menoleh": (0.35, 0.35, 0.30),
    "lepas": (0.40, 0.35, 0.30),
}
MIN_TRIAL_G1 = 24
MIN_TRIAL_G2 = 16
MAKS_TRIAL = 200
MAKS_DURASI = 7200
MIN_DETIK_KAMERA = 30
MIN_WAJAH = 60
MIN_WAKTU = 150
MAKS_WAKTU_KARTU = 30
PORSI_ASAL_TEKAN = 0.4
EKSPRESI = {"senyum": "tersenyum", "kerut": "alis berkerut", "mulut": "mulut terbuka", "terpejam": "mata terpejam lama"}


class DataTidakValid(ValueError):
    pass


def _batas(nama, usia):
    return BATAS[nama][0 if usia <= 7 else 1 if usia <= 9 else 2]


def _cek(syarat):
    if not syarat:
        raise DataTidakValid


def _bulat(nilai, maks):
    _cek(type(nilai) is int and 0 <= nilai <= maks)
    return nilai


def _pecahan(nilai, maks):
    _cek(type(nilai) in (int, float) and math.isfinite(nilai) and 0 <= nilai <= maks)
    return float(nilai)


def _persen(nilai):
    return f"{round(nilai * 100)}%"


def baca(data):
    _cek(isinstance(data, dict))
    try:
        kode = uuid.UUID(str(data.get("kode")))
    except ValueError:
        raise DataTidakValid from None

    game = data.get("game") or {}
    bantuan = data.get("bantuan") or {}
    kamera = data.get("kamera")
    _cek(isinstance(game, dict) and isinstance(bantuan, dict))

    hasil = {"kode": kode, "game": {}, "bantuan": {}, "kamera": None}

    for aspek in (A.PERHATIAN, A.FLEKSIBEL, A.MEMORI):
        hasil["bantuan"][aspek] = _bulat(bantuan.get(aspek, 0), 1000)
        isi = game.get(aspek)
        if isi is None:
            continue
        _cek(isinstance(isi, dict) and isinstance(isi.get("trial"), list))
        _cek(len(isi["trial"]) <= MAKS_TRIAL)

        trial = []
        for t in isi["trial"]:
            _cek(isinstance(t, dict))
            if aspek == A.MEMORI:
                _cek(type(t.get("benar")) is bool)
                trial.append((_bulat(t.get("panjang"), 20), t["benar"]))
            elif aspek == A.FLEKSIBEL:
                _cek(type(t.get("benar")) is bool and type(t.get("perseveratif")) is bool)
                trial.append((
                    _bulat(t.get("fase"), 2),
                    t["benar"],
                    min(_pecahan(t.get("waktu"), 7200), MAKS_WAKTU_KARTU),
                    t["perseveratif"],
                ))
            else:
                waktu = t.get("waktu")
                _cek(type(t.get("target")) is bool)
                waktu = None if waktu is None else _bulat(waktu, 10000)
                trial.append((t["target"], waktu, _bulat(t.get("tekan", int(waktu is not None)), 1000)))

        hasil["game"][aspek] = (trial, min(_bulat(isi.get("durasi", 0), 10**9), MAKS_DURASI))

    hasil["bantuan"][A.IMPULS] = _bulat(bantuan.get(A.IMPULS, 0), 1000)

    if kamera is not None:
        _cek(isinstance(kamera, dict))
        hasil["kamera"] = {
            "frame": _bulat(kamera.get("frame"), 100000),
            "terbaca": _bulat(kamera.get("terbaca"), 100000),
            "detik": _bulat(kamera.get("detik"), 7200),
            "gerak": _pecahan(kamera.get("gerak"), 1000),
            "menoleh": _pecahan(kamera.get("menoleh"), 1),
        }
        _cek(hasil["kamera"]["terbaca"] <= hasil["kamera"]["frame"])
        for nama in ("wajah_frame", "wajah", "dinilai"):
            hasil["kamera"][nama] = _bulat(kamera.get(nama, 0), 100000)
        for nama in ("lepas", *EKSPRESI):
            hasil["kamera"][nama] = _pecahan(kamera.get(nama, 0), 1)
        _cek(hasil["kamera"]["dinilai"] <= hasil["kamera"]["wajah"] <= hasil["kamera"]["wajah_frame"])

    return hasil


def _kosong(aspek, penjelasan, **lain):
    return {"aspek": aspek, "status": S.TIDAK_DINILAI, "penjelasan": penjelasan, **lain}


def _asal_tekan(trial):
    asal = sum(n >= 2 or (w is not None and w < MIN_WAKTU) for _, w, n in trial)
    return asal >= len(trial) * PORSI_ASAL_TEKAN


ASAL_TEKAN = "Tombol sering ditekan berkali-kali atau terlalu cepat, jadi aspek ini tidak dinilai. Coba ulangi di lain waktu."


def _perhatian(trial, usia):
    target = [w for t, w, _ in trial if t]
    lain = [w for t, w, _ in trial if not t]
    tepat = sum(w is not None for w in target) + sum(w is None for w in lain)
    dasar = {"aspek": A.PERHATIAN, "tepat": tepat, "total": len(trial)}

    if len(trial) < MIN_TRIAL_G1 or len(target) < 5 or not lain:
        return _kosong(penjelasan="Game dilewati atau belum cukup dimainkan, jadi aspek ini tidak dinilai.", **dasar)
    if _asal_tekan(trial):
        return _kosong(penjelasan=ASAL_TEKAN, **dasar)

    # Filter tekanan < 150 ms (tebakan / spam)
    kena = [w for w in target if w is not None and w >= MIN_WAKTU]
    salah = sum(w is not None for w in lain) / len(lain)
    if len(kena) < 3 or salah > 0.65:
        return _kosong(penjelasan="Cara bermainnya belum bisa dibaca dengan jelas. Coba ulangi di lain waktu.", **dasar)

    lewat = 1 - (sum(w is not None for w in target) / len(target))
    variasi = pstdev(kena) / mean(kena) if mean(kena) else 0

    tanda = []
    if lewat > _batas("lewat", usia):
        tanda.append(f"{_persen(lewat)} bintang terlewat")
    if len(kena) >= 6 and variasi > _batas("variasi", usia):
        tanda.append("kecepatan menekan sering berubah")

    kalimat = "Anak diminta menekan satu kali setiap bintang muncul. "
    if tanda:
        kalimat += f"Yang terlihat: {' dan '.join(tanda)}. Anak mungkin mudah kehilangan fokus pada tugas yang panjang."
    else:
        kalimat += "Sebagian besar bintang direspons dengan waktu yang cukup stabil."

    return {
        **dasar,
        "status": S.PERLU if tanda else S.SESUAI,
        "penjelasan": kalimat,
        "metrik": {
            "lewat": round(lewat, 3),
            "variasi": round(variasi, 3),
            "salah_tekan": round(salah, 3),
            "waktu": round(mean(kena)),
        },
    }


def _impuls(trial, usia):
    target = [w for t, w, _ in trial if t]
    tahan = [w for t, w, _ in trial if not t]
    tepat = sum(w is not None for w in target) + sum(w is None for w in tahan)
    dasar = {"aspek": A.IMPULS, "tepat": tepat, "total": len(trial)}

    if len(trial) < MIN_TRIAL_G1 or len(tahan) < 4 or not target:
        return _kosong(penjelasan="Game dilewati atau belum cukup dimainkan, jadi aspek ini tidak dinilai.", **dasar)
    if _asal_tekan(trial):
        return _kosong(penjelasan=ASAL_TEKAN, **dasar)

    kena = sum(w is not None for w in target) / len(target)
    if kena < 0.45:
        return _kosong(penjelasan="Cara bermainnya belum bisa dibaca dengan jelas. Coba ulangi di lain waktu.", **dasar)

    salah = sum(w is not None for w in tahan) / len(tahan)
    perlu = salah > _batas("salah_tekan", usia)

    kalimat = "Anak diminta menahan diri saat gambar bukan bintang muncul. "
    if perlu:
        kalimat += f"Tombol tetap ditekan pada {_persen(salah)} kemunculan gambar jebakan. Anak mungkin kesulitan menahan respons impulsif."
    else:
        kalimat += "Anak dapat menahan diri pada sebagian besar kemunculan gambar jebakan."

    return {
        **dasar,
        "status": S.PERLU if perlu else S.SESUAI,
        "penjelasan": kalimat,
        "metrik": {
            "salah_tekan": round(salah, 3),
            "kena": round(kena, 3),
            "ditahan": sum(w is None for w in tahan),
            "jebakan": len(tahan),
        },
    }


def _fleksibel(trial, usia):
    tepat = sum(1 for _, benar, _, _ in trial if benar)
    dasar = {"aspek": A.FLEKSIBEL, "tepat": tepat, "total": len(trial)}

    p1 = [(benar, waktu) for fase, benar, waktu, _ in trial if fase == 1]
    p2 = [(benar, waktu, pers) for fase, benar, waktu, pers in trial if fase == 2]

    if len(trial) < MIN_TRIAL_G2 or len(p1) < 4 or len(p2) < 4:
        return _kosong(penjelasan="Game dilewati atau belum cukup dimainkan, jadi aspek ini tidak dinilai.", **dasar)

    p1_mean = mean(w for _, w in p1)
    awal_p2 = [w for _, w, _ in p2[:3]]
    biaya_ganti = round(mean(awal_p2) - p1_mean, 2)
    perseveratif = sum(1 for _, _, pers in p2 if pers) / len(p2)
    akurasi_p2 = sum(1 for benar, _, _ in p2 if benar) / len(p2)

    tanda = []
    if biaya_ganti > _batas("biaya_ganti", usia):
        tanda.append("butuh waktu lebih lama saat aturan berganti")
    if perseveratif > _batas("perseveratif", usia):
        tanda.append(f"{_persen(perseveratif)} kartu masih dipilah memakai aturan lama")

    kalimat = "Anak diminta memilah kartu lalu berpindah dari aturan warna ke aturan bentuk. "
    if tanda:
        kalimat += f"Yang terlihat: {' dan '.join(tanda)}. Anak terbantu jika diberi aba-aba sebelum kegiatan berganti."
    else:
        kalimat += "Anak dapat menyesuaikan diri dengan baik saat aturan tugas berubah."

    return {
        **dasar,
        "status": S.PERLU if tanda else S.SESUAI,
        "penjelasan": kalimat,
        "metrik": {
            "biaya_ganti": biaya_ganti,
            "perseveratif": round(perseveratif, 3),
            "akurasi_p2": round(akurasi_p2, 3),
        },
    }


def _memori(trial, usia):
    dasar = {"aspek": A.MEMORI, "tepat": sum(b for _, b in trial), "total": len(trial)}
    if len(trial) < 2:
        return _kosong(penjelasan="Game dilewati atau belum cukup dimainkan, jadi aspek ini tidak dinilai.", **dasar)

    panjang = [p for p, b in trial if b]
    rentang = max(panjang, default=0)
    perlu = rentang < _batas("rentang", usia)

    if perlu and sum(not b for _, b in trial) < 2:
        return _kosong(penjelasan="Game berhenti sebelum selesai, jadi aspek ini tidak dinilai.", **dasar)

    kalimat = "Anak diminta mengingat dan mengulang urutan kotak. "
    kalimat += f"Urutan terpanjang yang tepat: {rentang} kotak. " if rentang else "Belum ada urutan yang tepat. "
    if perlu:
        kalimat += "Anak mungkin kesulitan mengingat beberapa instruksi sekaligus."
    else:
        kalimat += "Ini sesuai dengan batas untuk usianya."

    return {
        **dasar,
        "status": S.PERLU if perlu else S.SESUAI,
        "penjelasan": kalimat,
        "metrik": {"rentang": rentang},
    }


def _gerak(kamera, usia, izin):
    if not izin:
        return _kosong(A.GERAK, "Orang tua tidak mengizinkan kamera, jadi aspek ini tidak dinilai. Ini tidak memengaruhi hasil aspek lain.")
    if not kamera:
        return _kosong(A.GERAK, "Kamera tidak menyala saat bermain, jadi aspek ini tidak dinilai.")
    dasar = {"tepat": kamera["terbaca"], "total": kamera["frame"], "durasi": kamera["detik"]}
    if kamera["detik"] < MIN_DETIK_KAMERA or kamera["terbaca"] < kamera["frame"] * 0.5 or not kamera["frame"]:
        return _kosong(A.GERAK, "Badan anak belum cukup terlihat kamera, jadi aspek ini tidak dinilai.", **dasar)
    tanda = []
    if kamera["gerak"] > _batas("gerak", usia):
        tanda.append("badan sering bergerak")
    if kamera["menoleh"] > _batas("menoleh", usia):
        tanda.append("wajah sering menoleh dari layar")
    metrik = {"gerak": round(kamera["gerak"], 3), "menoleh": round(kamera["menoleh"], 3)}
    wajah_jelas = kamera["dinilai"] >= MIN_WAJAH and kamera["wajah"] >= kamera["wajah_frame"] * 0.5
    if wajah_jelas:
        metrik |= {n: round(kamera[n], 3) for n in ("lepas", *EKSPRESI)}
        if kamera["lepas"] > _batas("lepas", usia):
            tanda.append("pandangan sering lepas dari layar")
    kalimat = "Kamera membaca gerak badan, arah wajah, dan arah mata selama bermain. "
    kalimat += f"Yang terlihat: {', '.join(tanda)}." if tanda else "Gerak anak cukup tenang dan wajahnya sering ke layar."
    if wajah_jelas:
        kalimat += f" Pandangan ke layar sekitar {_persen(1 - kamera['lepas'])} waktu."
        ekspresi = ", ".join(f"{teks} {_persen(kamera[n])}" for n, teks in EKSPRESI.items())
        kalimat += f" Catatan ekspresi yang terlihat: {ekspresi}. Ekspresi tidak memengaruhi hasil dan bukan penilaian emosi."
    else:
        kalimat += " Arah mata belum cukup terbaca, jadi tidak dinilai."
    return {
        "aspek": A.GERAK,
        **dasar,
        "status": S.PERLU if tanda else S.SESUAI,
        "penjelasan": kalimat,
        "metrik": metrik,
    }


def nilai(data, usia, izin_kamera):
    trial_g1, durasi_g1 = data["game"].get(A.PERHATIAN, ([], 0))
    trial_g2, durasi_g2 = data["game"].get(A.FLEKSIBEL, ([], 0))
    trial_g3, durasi_g3 = data["game"].get(A.MEMORI, ([], 0))

    hasil = [
        {**_perhatian(trial_g1, usia), "durasi": durasi_g1, "bantuan": data["bantuan"][A.PERHATIAN]},
        {**_impuls(trial_g1, usia), "durasi": durasi_g1, "bantuan": data["bantuan"][A.IMPULS]},
        {**_fleksibel(trial_g2, usia), "durasi": durasi_g2, "bantuan": data["bantuan"][A.FLEKSIBEL]},
        {**_memori(trial_g3, usia), "durasi": durasi_g3, "bantuan": data["bantuan"][A.MEMORI]},
    ]
    _cek(any(h["status"] != S.TIDAK_DINILAI for h in hasil))
    hasil.append(_gerak(data["kamera"], usia, izin_kamera))
    return hasil


MIN_LATIHAN = {A.PERHATIAN: 12, A.FLEKSIBEL: 8, A.MEMORI: 2}


def hitung_latihan(data, game):
    trial, durasi = data["game"].get(game, ([], 0))
    _cek(len(trial) >= MIN_LATIHAN[game])
    fungsi = {A.PERHATIAN: _perhatian, A.FLEKSIBEL: _fleksibel, A.MEMORI: _memori}[game]
    hasil = fungsi(trial, 8)
    return {"tepat": hasil["tepat"], "total": hasil["total"], "durasi": durasi}
