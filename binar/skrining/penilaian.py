import math
import uuid
from statistics import mean, pstdev

from ..models import HasilAspek

VERSI = "2"
A = HasilAspek.Aspek
S = HasilAspek.Status

BATAS = {
    "lewat": (0.30, 0.25, 0.20),
    "variasi": (0.55, 0.50, 0.45),
    "salah_tekan": (0.50, 0.40, 0.35),
    "rentang": (3, 3, 4),
    "gerak": (0.35, 0.30, 0.25),
    "menoleh": (0.35, 0.35, 0.30),
    "lepas": (0.40, 0.35, 0.30),
}
MIN_TRIAL = 24
MAKS_TRIAL = 200
MIN_DETIK_KAMERA = 30
MIN_WAJAH = 60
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
    for aspek in (A.PERHATIAN, A.IMPULS, A.MEMORI):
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
            else:
                waktu = t.get("waktu")
                _cek(type(t.get("target")) is bool)
                trial.append((t["target"], None if waktu is None else _bulat(waktu, 10000)))
        hasil["game"][aspek] = (trial, _bulat(isi.get("durasi", 0), 7200))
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


def _perhatian(trial, usia):
    target = [w for t, w in trial if t]
    lain = [w for t, w in trial if not t]
    tepat = sum(w is not None for w in target) + sum(w is None for w in lain)
    dasar = {"aspek": A.PERHATIAN, "tepat": tepat, "total": len(trial)}
    if len(trial) < MIN_TRIAL or len(target) < 5 or not lain:
        return _kosong(penjelasan="Game dilewati atau belum cukup dimainkan, jadi aspek ini tidak dinilai.", **dasar)
    kena = [w for w in target if w is not None]
    salah = sum(w is not None for w in lain) / len(lain)
    if len(kena) < 3 or salah > 0.6:
        return _kosong(penjelasan="Cara bermainnya belum bisa dibaca dengan jelas. Coba ulangi di lain waktu.", **dasar)
    lewat = 1 - len(kena) / len(target)
    variasi = pstdev(kena) / mean(kena) if mean(kena) else 0
    tanda = []
    if lewat > _batas("lewat", usia):
        tanda.append(f"{_persen(lewat)} bintang terlewat")
    if len(kena) >= 8 and variasi > _batas("variasi", usia):
        tanda.append("kecepatan menekan sering berubah")
    kalimat = "Anak menekan tombol saat bintang muncul. "
    if tanda:
        kalimat += f"Yang terlihat: {' dan '.join(tanda)}. Anak mungkin mudah kehilangan fokus pada tugas yang panjang."
    else:
        kalimat += "Sebagian besar bintang direspons dengan waktu yang cukup stabil."
    return {
        **dasar,
        "status": S.PERLU if tanda else S.SESUAI,
        "penjelasan": kalimat,
        "metrik": {"lewat": round(lewat, 3), "variasi": round(variasi, 3), "salah_tekan": round(salah, 3), "waktu": round(mean(kena))},
    }


def _impuls(trial, usia):
    target = [w for t, w in trial if t]
    tahan = [w for t, w in trial if not t]
    tepat = sum(w is not None for w in target) + sum(w is None for w in tahan)
    dasar = {"aspek": A.IMPULS, "tepat": tepat, "total": len(trial)}
    if len(trial) < MIN_TRIAL or len(tahan) < 5 or not target:
        return _kosong(penjelasan="Game dilewati atau belum cukup dimainkan, jadi aspek ini tidak dinilai.", **dasar)
    kena = sum(w is not None for w in target) / len(target)
    if kena < 0.5:
        return _kosong(penjelasan="Cara bermainnya belum bisa dibaca dengan jelas. Coba ulangi di lain waktu.", **dasar)
    salah = sum(w is not None for w in tahan) / len(tahan)
    perlu = salah > _batas("salah_tekan", usia)
    kalimat = "Anak diminta menahan diri saat awan muncul. "
    if perlu:
        kalimat += f"Tombol tetap ditekan pada {_persen(salah)} kemunculan awan. Anak mungkin kesulitan menunggu atau menahan respons."
    else:
        kalimat += "Anak dapat menahan diri pada sebagian besar kemunculan awan."
    return {
        **dasar,
        "status": S.PERLU if perlu else S.SESUAI,
        "penjelasan": kalimat,
        "metrik": {"salah_tekan": round(salah, 3), "kena": round(kena, 3)},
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
    hasil = []
    for aspek, fungsi in ((A.PERHATIAN, _perhatian), (A.IMPULS, _impuls), (A.MEMORI, _memori)):
        trial, durasi = data["game"].get(aspek, ([], 0))
        hasil.append({**fungsi(trial, usia), "durasi": durasi, "bantuan": data["bantuan"][aspek]})
    _cek(any(h["status"] != S.TIDAK_DINILAI for h in hasil))
    hasil.append(_gerak(data["kamera"], usia, izin_kamera))
    return hasil
