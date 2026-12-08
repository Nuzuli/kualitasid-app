"""Mesin pemeriksa data Indonesia untuk aplikasi KualitasID (v1).

Port stdlib-only dari paket kualitasid v0.3.1 (PyPI):
``src/kualitasid/parsers.py`` + logika konsistensi NIK dari
``src/kualitasid/konsistensi.py`` — tanpa pandas, tanpa numpy, tanpa
jaringan. Semua pemeriksaan berjalan lokal di HP.

Perilaku yang dipertahankan persis dari paket aslinya:
- NIK 16 digit; digit 7-12 mengode tanggal lahir (hari, bulan, tahun
  2 digit); perempuan = hari + 40. Abad sengaja ambigu: cek
  konsistensi NIK vs tanggal lahir hanya membandingkan
  (hari, bulan, tahun % 100). validate_nik memakai
  ``date(2000 + tahun, ...)`` HANYA untuk menguji tanggal itu ada
  di kalender.
- Telepon dinormalisasi ke format +62.
- NPWP: 15 digit (format lama) atau 16 digit (format baru).
- Tanggal: format umum Indonesia (angka + nama bulan).
- Plat: pola plat Indonesia. Provinsi: cocokkan nama baku.
- Normalisasi gaya --bersihkan: telepon -> +62, tanggal -> date,
  rupiah -> angka.

Fungsi utama untuk UI: ``check_one(kind, value)`` dan
``check_nik_consistency(nik, tanggal_lahir, jenis_kelamin)``.
"""

from __future__ import annotations

import difflib
import math
import re
import unicodedata
from datetime import date, datetime
from typing import Optional

BULAN = {
    "januari": 1, "jan": 1, "februari": 2, "feb": 2, "pebruari": 2,
    "maret": 3, "mar": 3, "april": 4, "apr": 4, "mei": 5,
    "juni": 6, "jun": 6, "juli": 7, "jul": 7,
    "agustus": 8, "agu": 8, "agt": 8, "ags": 8, "agus": 8,
    "september": 9, "sep": 9, "sept": 9, "oktober": 10, "okt": 10,
    "november": 11, "nov": 11, "nop": 11, "desember": 12, "des": 12,
}

PROVINSI = {
    "11": "Aceh", "12": "Sumatera Utara", "13": "Sumatera Barat", "14": "Riau",
    "15": "Jambi", "16": "Sumatera Selatan", "17": "Bengkulu", "18": "Lampung",
    "19": "Kepulauan Bangka Belitung", "21": "Kepulauan Riau",
    "31": "DKI Jakarta", "32": "Jawa Barat", "33": "Jawa Tengah",
    "34": "DI Yogyakarta", "35": "Jawa Timur", "36": "Banten", "51": "Bali",
    "52": "Nusa Tenggara Barat", "53": "Nusa Tenggara Timur",
    "61": "Kalimantan Barat", "62": "Kalimantan Tengah",
    "63": "Kalimantan Selatan", "64": "Kalimantan Timur",
    "65": "Kalimantan Utara", "71": "Sulawesi Utara", "72": "Sulawesi Tengah",
    "73": "Sulawesi Selatan", "74": "Sulawesi Tenggara", "75": "Gorontalo",
    "76": "Sulawesi Barat", "81": "Maluku", "82": "Maluku Utara",
    "91": "Papua", "92": "Papua Barat", "93": "Papua Selatan",
    "94": "Papua Tengah", "95": "Papua Pegunungan", "96": "Papua Barat Daya",
}

_ALIAS_PROVINSI = {
    "nad": "Aceh", "nanggroe aceh darussalam": "Aceh",
    "jakarta": "DKI Jakarta", "dki": "DKI Jakarta",
    "jogja": "DI Yogyakarta", "yogyakarta": "DI Yogyakarta",
    "diy": "DI Yogyakarta", "di yogyakarta": "DI Yogyakarta",
    "d.i. yogyakarta": "DI Yogyakarta", "babel": "Kepulauan Bangka Belitung",
    "bangka belitung": "Kepulauan Bangka Belitung", "kepri": "Kepulauan Riau",
    "sumut": "Sumatera Utara", "sumbar": "Sumatera Barat",
    "sumsel": "Sumatera Selatan", "jabar": "Jawa Barat", "jateng": "Jawa Tengah",
    "jatim": "Jawa Timur", "ntb": "Nusa Tenggara Barat",
    "ntt": "Nusa Tenggara Timur", "kalbar": "Kalimantan Barat",
    "kalteng": "Kalimantan Tengah", "kalsel": "Kalimantan Selatan",
    "kaltim": "Kalimantan Timur", "kaltara": "Kalimantan Utara",
    "sulut": "Sulawesi Utara", "sulteng": "Sulawesi Tengah",
    "sulsel": "Sulawesi Selatan", "sultra": "Sulawesi Tenggara",
    "sulbar": "Sulawesi Barat",
}

# Jenis yang bisa dicek dari UI v1 (urutan tampil di pemilih jenis).
KINDS = ("nik", "npwp", "hp", "tanggal", "plat", "provinsi")
LABEL_KIND = {
    "nik": "NIK",
    "npwp": "NPWP",
    "hp": "No. HP",
    "tanggal": "Tanggal",
    "plat": "Plat Nomor",
    "provinsi": "Provinsi",
}


def _kosong(v) -> bool:
    if v is None:
        return True
    return (isinstance(v, float) and v != v) or str(v).strip() == ""


def parse_rupiah(v) -> Optional[float]:
    """'Rp 1.500.000,50' -> 1500000.5 ; '1,5 jt' -> 1500000 ; '500rb' -> 500000."""
    if _kosong(v):
        return None
    if isinstance(v, (int, float)):
        try:
            hasil = float(v)
        except (OverflowError, ValueError):
            return None
        return hasil if math.isfinite(hasil) else None
    s = str(v).lower().strip()
    s = re.sub(r"\b(rp|idr)\.?", "", s).replace(" ", "")
    s = re.sub(r",-+$", "", s)  # 'Rp 1.500.000,-' -> coret ',-' penanda sen kosong
    m = re.fullmatch(r"(-?[\d.,]+)(rb|ribu|k|jt|juta|m|miliar|milyar|t|triliun)?", s)
    if not m:
        return None
    angka, suf = m.groups()
    kali = {"rb": 1e3, "ribu": 1e3, "k": 1e3, "jt": 1e6, "juta": 1e6,
            "m": 1e9, "miliar": 1e9, "milyar": 1e9, "t": 1e12, "triliun": 1e12}.get(suf, 1)
    try:
        if suf:  # '1,5jt' desimal koma; '1.500rb' titik ribuan; '1.5jt' desimal titik
            if re.fullmatch(r"-?\d{1,3}(\.\d{3})+", angka):
                angka = angka.replace(".", "")
            elif "," in angka:
                angka = angka.replace(".", "").replace(",", ".")
        else:  # format Indonesia: titik ribuan, koma desimal
            if "," in angka:
                angka = angka.replace(".", "").replace(",", ".")
            elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", angka):
                angka = angka.replace(".", "")
        hasil = float(angka) * kali
    except (ValueError, OverflowError):
        return None
    return hasil if math.isfinite(hasil) else None


_HARI = ("senin", "selasa", "rabu", "kamis", "jumat", "sabtu", "minggu")


def parse_tanggal(v) -> Optional[date]:
    """'17 Agustus 2026', '17-08-2026', '17/8/26' -> date."""
    if _kosong(v):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip().lower().replace(",", " ")
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"^(" + "|".join(_HARI) + r")\s+", "", s)  # 'Senin, 17 Agustus 2026'
    s = re.sub(r"[ t]\d{1,2}:\d{2}(:\d{2})?$", "", s)  # '2026-08-17 00:00:00'
    d = m = y = None
    r = re.fullmatch(r"(\d{1,2})[ ./-]([a-z]+)\.?[ ./-](\d{2}|\d{4})", s)
    if r and r.group(2) in BULAN:
        d, m, y = int(r.group(1)), BULAN[r.group(2)], int(r.group(3))
    else:
        r = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|\d{4})", s)
        if r:
            d, m, y = int(r.group(1)), int(r.group(2)), int(r.group(3))
        else:
            r = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
            if r:
                y, m, d = int(r.group(1)), int(r.group(2)), int(r.group(3))
    if d is None or m is None or y is None:
        return None
    if y < 100:
        y += 2000 if y < 50 else 1900
    try:
        return date(y, m, d)
    except ValueError:
        return None


def normalize_telepon(v) -> Optional[str]:
    """'0812-3456-7890' -> '+6281234567890'. None bila tidak valid."""
    if _kosong(v):
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)  # 6281234567890.0 dari Excel: '.0' jangan jadi digit ekstra
    s = re.sub(r"\(\s*0\s*\)", "", str(v))  # '+62 (0)812-...' -> '+62 812-...'
    s = re.sub(r"[^\d+]", "", s)
    if s.startswith("+62"):
        s = s[3:]
    elif s.startswith("62"):
        s = s[2:]
    elif s.startswith("0"):
        s = s[1:]
    else:
        return None
    if not s.isdigit() or not s.startswith("8") or not 9 <= len(s) <= 12:
        return None
    return "+62" + s


def validate_nik(v) -> bool:
    """Cek struktur NIK 16 digit: kode provinsi, tanggal lahir (+40 untuk perempuan)."""
    if _kosong(v):
        return False
    s = re.sub(r"\D", "", str(v))
    if len(s) != 16 or s[:2] not in PROVINSI or s[2:6] == "0000":
        return False
    if s[4:6] == "00" or s[12:16] == "0000":
        return False  # kode kecamatan 00 / nomor urut 0000 tidak pernah diterbitkan
    hari, bulan, tahun = int(s[6:8]), int(s[8:10]), int(s[10:12])
    if hari > 40:
        hari -= 40
    try:
        date(2000 + tahun, bulan, hari)
    except ValueError:
        return False
    return True


def normalize_provinsi(v, cutoff: float = 0.8) -> Optional[str]:
    """'jabar', 'Jawa barat ', 'D.I. Yogyakarta' -> nama baku."""
    if _kosong(v):
        return None
    s = re.sub(r"^(provinsi|propinsi|prov\.?|prop\.?)\s+", "", str(v).strip().lower())
    s = re.sub(r"\s+", " ", s)
    if s in _ALIAS_PROVINSI:
        return _ALIAS_PROVINSI[s]
    baku = {p.lower(): p for p in PROVINSI.values()}
    if s in baku:
        return baku[s]
    cocok = difflib.get_close_matches(s, list(baku), n=1, cutoff=cutoff)
    if not cocok:
        return None
    kandidat = cocok[0]
    # Tolak cocok yang kata kuncinya beda: 'jawa selatan' jangan jadi 'Papua Selatan'.
    # Setiap kata masukan harus mirip salah satu kata pada nama kandidat.
    for kata in s.split():
        if not any(
            kata == k or difflib.SequenceMatcher(None, kata, k).ratio() >= 0.8
            for k in kandidat.split()
        ):
            return None
    return baku[kandidat]


def info_nik(v) -> Optional[dict]:
    """Uraikan NIK yang strukturnya valid. None bila tidak valid.

    Hanya isi yang tertanam di NIK: kode provinsi, tanggal lahir
    (tanpa abad, hanya 2 digit tahun), dan jenis kelamin.
    """
    if not validate_nik(v):
        return None
    s = re.sub(r"\D", "", str(v))
    hari = int(s[6:8])
    perempuan = hari > 40
    return {
        "kode_provinsi": s[:2],
        "provinsi": PROVINSI[s[:2]],
        "hari": hari - 40 if perempuan else hari,
        "bulan": int(s[8:10]),
        "tahun2": int(s[10:12]),
        "jenis_kelamin": "P" if perempuan else "L",
    }


def validate_npwp(v) -> bool:
    """Cek struktur NPWP: 15 digit (format lama) atau 16 digit (format baru)."""
    if _kosong(v):
        return False
    s = re.sub(r"[.\-\s]", "", str(v))
    if not s.isdigit():
        return False
    if len(s) == 15:
        return set(s) != {"0"}
    if len(s) == 16:
        return validate_nik(s) or (s[0] == "0" and set(s[1:]) != {"0"})
    return False


def normalize_npwp(v) -> Optional[str]:
    """'012345678901234' -> '01.234.567.8-901.234'. 16 digit dikembalikan apa adanya."""
    if not validate_npwp(v):
        return None
    s = re.sub(r"[.\-\s]", "", str(v))
    if len(s) == 16:
        return s
    return f"{s[:2]}.{s[2:5]}.{s[5:8]}.{s[8]}-{s[9:12]}.{s[12:]}"


_PLAT = re.compile(r"([A-Z]{1,2})(\d{1,4})([A-Z]{0,3})")


def normalize_plat(v) -> Optional[str]:
    """'b1234abc' / 'B-1234-ABC' -> 'B 1234 ABC'. None bila bentuknya tidak cocok."""
    if _kosong(v):
        return None
    s = unicodedata.normalize("NFKC", str(v))  # digit/huruf full-width -> ASCII
    s = re.sub(r"[\s.\-]", "", s).upper()
    m = _PLAT.fullmatch(s)
    if not m:
        return None
    return " ".join(p for p in m.groups() if p)


def validate_plat(v) -> bool:
    return normalize_plat(v) is not None


def normalize_jk(v) -> Optional[str]:
    """'Laki-laki' / 'pria' / 'L' -> 'L' ; 'Perempuan' / 'wanita' / 'P' -> 'P'."""
    if _kosong(v):
        return None
    s = re.sub(r"[\s\-_.]", "", str(v)).lower()
    if s in {"l", "lk", "laki", "lakilaki", "lelaki", "pria", "m", "male"}:
        return "L"
    if s in {"p", "pr", "perempuan", "wanita", "f", "female"}:
        return "P"
    return None


def samarkan_nik(v) -> str:
    """'3273011503850004' -> '327301******0004'."""
    s = re.sub(r"\D", "", str(v))
    if len(s) == 16:
        return s[:6] + "******" + s[-4:]
    return samarkan_nilai(v)


def samarkan_nilai(v) -> str:
    """Sembunyikan bagian tengah nilai: '081234567890' -> '08********90'."""
    s = str(v)
    if len(s) < 6:
        return "*" * len(s)
    return s[:2] + "*" * (len(s) - 4) + s[-2:]


# --- API untuk UI -------------------------------------------------------

def check_one(kind: str, value) -> dict:
    """Periksa satu nilai. ``kind`` salah satu dari KINDS.

    Mengembalikan dict: {valid, jenis, nilai, penjelasan, detail,
    nilai_bersih}. ``nilai_bersih`` adalah hasil normalisasi gaya
    --bersihkan (mis. +62, tanggal ISO, NPWP berformat) atau None.
    NIK ditampilkan tersamarkan di ``nilai`` demi privasi.
    """
    if kind not in KINDS:
        raise ValueError(f"jenis tidak dikenal: {kind!r} (pilih: {', '.join(KINDS)})")
    nilai_asli = "" if value is None else str(value)
    hasil = {"valid": False, "jenis": kind, "nilai": nilai_asli,
             "penjelasan": "", "detail": {}, "nilai_bersih": None}

    if kind == "nik":
        if _kosong(value):
            hasil["penjelasan"] = "NIK kosong — isi dulu 16 digit angka."
            return hasil
        info = info_nik(value)
        if info is None:
            hasil["penjelasan"] = (
                "NIK tidak valid. NIK harus 16 digit, kode provinsi "
                "harus ada di daftar, dan tanggal lahir di dalamnya "
                "harus tanggal yang ada di kalender."
            )
            return hasil
        jk = "Perempuan" if info["jenis_kelamin"] == "P" else "Laki-laki"
        hasil.update({
            "valid": True,
            "nilai": samarkan_nik(value),
            "penjelasan": (
                f"NIK valid. Provinsi: {info['provinsi']}, lahir "
                f"{info['hari']:02d}-{info['bulan']:02d}-xx{info['tahun2']:02d} "
                f"(tahun 2 digit, abad tidak bisa dipastikan dari NIK), "
                f"jenis kelamin: {jk}."
            ),
            "detail": info,
        })
        return hasil

    if kind == "npwp":
        if _kosong(value):
            hasil["penjelasan"] = "NPWP kosong — isi dulu 15 atau 16 digit angka."
            return hasil
        if not validate_npwp(value):
            hasil["penjelasan"] = (
                "NPWP tidak valid. Harus 15 digit (format lama) atau "
                "16 digit (format baru), bukan angka nol semua."
            )
            return hasil
        bersih = normalize_npwp(value)
        hasil.update({
            "valid": True,
            "nilai": samarkan_nilai(nilai_asli),
            "penjelasan": "NPWP valid (format " + ("baru, 16 digit" if len(re.sub(r"[.\-\s]", "", nilai_asli)) == 16 else "lama, 15 digit") + ").",
            "nilai_bersih": bersih,
            "detail": {"format": bersih},
        })
        return hasil

    if kind == "hp":
        if _kosong(value):
            hasil["penjelasan"] = "Nomor HP kosong — isi dulu, mis. 0812-3456-7890."
            return hasil
        bersih = normalize_telepon(value)
        if bersih is None:
            hasil["penjelasan"] = (
                "Nomor HP tidak valid. Pakai awalan 08, +62, atau 62, "
                "lanjut angka 8, total 9-12 digit setelah kode negara."
            )
            return hasil
        hasil.update({
            "valid": True,
            "penjelasan": "Nomor HP valid, sudah dinormalisasi ke format +62.",
            "nilai_bersih": bersih,
            "detail": {"format_plus62": bersih},
        })
        return hasil

    if kind == "tanggal":
        if _kosong(value):
            hasil["penjelasan"] = "Tanggal kosong — isi dulu, mis. 17 Agustus 2026."
            return hasil
        tgl = parse_tanggal(value)
        if tgl is None:
            hasil["penjelasan"] = (
                "Tanggal tidak bisa dibaca. Coba format 17-08-2026, "
                "17/08/2026, atau 17 Agustus 2026."
            )
            return hasil
        hasil.update({
            "valid": True,
            "penjelasan": f"Tanggal valid: {tgl.day} {tgl.strftime('%B')} {tgl.year}.",
            "nilai_bersih": tgl.isoformat(),
            "detail": {"iso": tgl.isoformat()},
        })
        return hasil

    if kind == "plat":
        if _kosong(value):
            hasil["penjelasan"] = "Plat kosong — isi dulu, mis. B 1234 ABC."
            return hasil
        bersih = normalize_plat(value)
        if bersih is None:
            hasil["penjelasan"] = (
                "Plat tidak cocok polanya. Contoh yang benar: B 1234 ABC, "
                "D 4321, AB 123 CD."
            )
            return hasil
        hasil.update({
            "valid": True,
            "penjelasan": "Plat cocok pola nomor kendaraan Indonesia.",
            "nilai_bersih": bersih,
            "detail": {"format": bersih},
        })
        return hasil

    if kind == "provinsi":
        if _kosong(value):
            hasil["penjelasan"] = "Provinsi kosong — isi dulu nama provinsinya."
            return hasil
        bersih = normalize_provinsi(value)
        if bersih is None:
            hasil["penjelasan"] = (
                "Nama provinsi tidak dikenali. Coba nama baku, mis. "
                "Jawa Barat, atau singkatannya, mis. Jabar."
            )
            return hasil
        hasil.update({
            "valid": True,
            "penjelasan": f"Provinsi dikenali: {bersih}.",
            "nilai_bersih": bersih,
            "detail": {"nama_baku": bersih},
        })
        return hasil

    return hasil  # tidak terjangkau


def check_nik_consistency(nik, tanggal_lahir=None, jenis_kelamin=None) -> dict:
    """Bandingkan isi NIK dengan tanggal lahir dan/atau jenis kelamin.

    Sama seperti ``cek_konsistensi`` di paket asli, tapi untuk satu
    baris dan tanpa pandas. Abad sengaja diabaikan: tanggal lahir
    dibandingkan sebagai (hari, bulan, tahun % 100) saja.

    Mengembalikan {valid_nik, cocok_tanggal, cocok_jk, masalah, penjelasan}.
    ``cocok_*`` bernilai None bila pembandingnya kosong/tidak bisa dibaca.
    """
    info = info_nik(nik)
    if info is None:
        return {
            "valid_nik": False,
            "cocok_tanggal": None,
            "cocok_jk": None,
            "masalah": ["nik_tidak_valid"],
            "penjelasan": "NIK-nya sendiri tidak valid, jadi konsistensi tidak bisa dicek.",
        }
    masalah = []
    cocok_tanggal = None
    cocok_jk = None
    tgl = parse_tanggal(tanggal_lahir) if tanggal_lahir not in (None, "") else None
    if tgl is not None:
        cocok_tanggal = (tgl.day, tgl.month, tgl.year % 100) == (
            info["hari"], info["bulan"], info["tahun2"]
        )
        if not cocok_tanggal:
            masalah.append("nik_tanggal_lahir")
    gender = normalize_jk(jenis_kelamin) if jenis_kelamin not in (None, "") else None
    if gender is not None:
        cocok_jk = gender == info["jenis_kelamin"]
        if not cocok_jk:
            masalah.append("nik_jenis_kelamin")
    if not masalah:
        penjelasan = "Cocok dengan isi NIK."
        if tgl is None and gender is None:
            penjelasan = "NIK valid, tapi tidak ada tanggal lahir / jenis kelamin untuk dibandingkan."
    else:
        bagian = []
        if "nik_tanggal_lahir" in masalah:
            bagian.append(
                "tanggal lahir tidak cocok: menurut NIK "
                f"{info['hari']:02d}-{info['bulan']:02d}-xx{info['tahun2']:02d}"
            )
        if "nik_jenis_kelamin" in masalah:
            bagian.append(
                "jenis kelamin tidak cocok: menurut NIK "
                + ("Perempuan" if info["jenis_kelamin"] == "P" else "Laki-laki")
            )
        penjelasan = "Tidak cocok — " + "; ".join(bagian) + "."
    return {
        "valid_nik": True,
        "cocok_tanggal": cocok_tanggal,
        "cocok_jk": cocok_jk,
        "masalah": masalah,
        "penjelasan": penjelasan,
    }


def score_value(kind: str, value) -> int:
    """Skor kualitas 0-100 untuk satu nilai: 100 bila valid, 0 bila tidak.

    Versi sederhana dari skor per kolom di ``profiler.profil`` —
    untuk UI v1 yang hanya memeriksa satu nilai. Nilai kosong = 0.
    """
    if _kosong(value):
        return 0
    return 100 if check_one(kind, value)["valid"] else 0
