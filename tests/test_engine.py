"""Tes mesin kualitasid-app (stdlib-only).

Semua NIK di sini DUMMY SINTETIS untuk tes — kode provinsi 32
(Jawa Barat), tanggal lahir fiktif, nomor urut 0004. Bukan NIK
orang sungguhan. Pola diambil dari tes paket asli
(skor-repo-cek/kualitasid/tests/test_parsers.py &
test_konsistensi.py).
"""
from datetime import date

import pytest

from engine import (
    KINDS,
    check_nik_consistency,
    check_one,
    info_nik,
    normalize_plat,
    normalize_provinsi,
    normalize_telepon,
    parse_rupiah,
    parse_tanggal,
    samarkan_nik,
    score_value,
    validate_nik,
    validate_npwp,
)

# NIK dummy: 32 73 01 | 15 03 85 | 0004  -> L, lahir 15-03-85, Jawa Barat
NIK_L = "3273011503850004"
# Perempuan: hari + 40 -> 55
NIK_P = "3273015503850004"


# --- NIK ---------------------------------------------------------------

def test_nik_valid_laki():
    assert validate_nik(NIK_L)
    info = info_nik(NIK_L)
    assert info == {
        "kode_provinsi": "32", "provinsi": "Jawa Barat",
        "hari": 15, "bulan": 3, "tahun2": 85, "jenis_kelamin": "L",
    }


def test_nik_valid_perempuan():
    assert validate_nik(NIK_P)
    info = info_nik(NIK_P)
    assert info["hari"] == 15 and info["jenis_kelamin"] == "P"


def test_nik_invalid():
    assert not validate_nik("327301150385000")      # 15 digit, kurang satu
    assert not validate_nik("32730115038500044")    # 17 digit
    assert not validate_nik("9973011503850004")     # kode provinsi 99 tidak ada
    assert not validate_nik("3273013202850004")     # tanggal 32 tidak ada
    assert not validate_nik("3273013102850004")     # 31 Februari tidak ada
    assert not validate_nik("3273001503850004")     # kode kecamatan 00
    assert not validate_nik("3273011503850000")     # nomor urut 0000
    assert not validate_nik("123")
    assert not validate_nik("")
    assert not validate_nik(None)
    assert info_nik("123") is None


def test_nik_disamarkan():
    assert samarkan_nik(NIK_L) == "327301******0004"


def test_check_one_nik():
    r = check_one("nik", NIK_L)
    assert r["valid"] is True
    assert r["jenis"] == "nik"
    assert r["nilai"] == "327301******0004"  # tersamarkan, bukan NIK utuh
    assert "Jawa Barat" in r["penjelasan"]
    assert "15-03-xx85" in r["penjelasan"]
    r2 = check_one("nik", "123")
    assert r2["valid"] is False
    assert "16 digit" in r2["penjelasan"]


def test_check_one_kind_tidak_dikenal():
    with pytest.raises(ValueError):
        check_one("email", "a@b.c")


# --- Konsistensi NIK ----------------------------------------------------

def test_konsistensi_cocok():
    r = check_nik_consistency(NIK_L, "15 Maret 1985", "Laki-laki")
    assert r["valid_nik"] is True
    assert r["cocok_tanggal"] is True
    assert r["cocok_jk"] is True
    assert r["masalah"] == []


def test_konsistensi_abad_diabaikan():
    # Tahun 1985 vs 2085: abad tidak bisa dipastikan dari NIK,
    # jadi keduanya cocok selama (hari, bulan, tahun % 100) sama.
    r = check_nik_consistency(NIK_L, "15-03-2085", "L")
    assert r["cocok_tanggal"] is True


def test_konsistensi_tanggal_tidak_cocok():
    r = check_nik_consistency(NIK_L, "16-03-1985", "Laki-laki")
    assert r["cocok_tanggal"] is False
    assert "nik_tanggal_lahir" in r["masalah"]


def test_konsistensi_jk_tidak_cocok():
    r = check_nik_consistency(NIK_P, "15 Maret 1985", "Laki-laki")
    assert r["cocok_jk"] is False
    assert "nik_jenis_kelamin" in r["masalah"]


def test_konsistensi_nik_tidak_valid():
    r = check_nik_consistency("123", "15-03-1985", "L")
    assert r["valid_nik"] is False
    assert r["masalah"] == ["nik_tidak_valid"]


def test_konsistensi_tanpa_pembanding():
    r = check_nik_consistency(NIK_L)
    assert r["valid_nik"] is True
    assert r["cocok_tanggal"] is None
    assert r["cocok_jk"] is None
    assert r["masalah"] == []


# --- NPWP ---------------------------------------------------------------

def test_npwp():
    assert validate_npwp("01.234.567.8-901.234")
    assert validate_npwp("012345678901234")
    assert validate_npwp(NIK_L)  # format baru = NIK
    assert validate_npwp("0012345678901234")  # 16 digit badan usaha
    assert not validate_npwp("000000000000000")
    assert not validate_npwp("12345")
    assert not validate_npwp("abcdefghijklmno")
    r = check_one("npwp", "012345678901234")
    assert r["valid"] is True
    assert r["nilai_bersih"] == "01.234.567.8-901.234"


# --- Telepon ------------------------------------------------------------

def test_telepon():
    assert normalize_telepon("0812-3456-7890") == "+6281234567890"
    assert normalize_telepon("+62 812 3456 7890") == "+6281234567890"
    assert normalize_telepon("6281234567890") == "+6281234567890"
    assert normalize_telepon("+62 (0)812-3456-7890") == "+6281234567890"
    assert normalize_telepon("12345") is None
    assert normalize_telepon("0712345678") is None  # bukan awalan 8
    r = check_one("hp", "0812-3456-7890")
    assert r["valid"] is True
    assert r["nilai_bersih"] == "+6281234567890"


# --- Tanggal ------------------------------------------------------------

def test_tanggal():
    assert parse_tanggal("17 Agustus 2026") == date(2026, 8, 17)
    assert parse_tanggal("17/8/26") == date(2026, 8, 17)
    assert parse_tanggal("2026-08-17") == date(2026, 8, 17)
    assert parse_tanggal("Senin, 17 Agustus 2026") == date(2026, 8, 17)
    assert parse_tanggal("31 Februari 2026") is None
    r = check_one("tanggal", "17 Agustus 2026")
    assert r["valid"] is True
    assert r["nilai_bersih"] == "2026-08-17"


# --- Rupiah (normalisasi gaya --bersihkan) ------------------------------

def test_rupiah():
    assert parse_rupiah("Rp 1.500.000,50") == 1500000.5
    assert parse_rupiah("1,5 jt") == 1_500_000
    assert parse_rupiah("500rb") == 500_000
    assert parse_rupiah("abc") is None


# --- Plat ---------------------------------------------------------------

def test_plat():
    assert normalize_plat("b1234abc") == "B 1234 ABC"
    assert normalize_plat("AB-123-CD") == "AB 123 CD"
    assert normalize_plat("D 4321") == "D 4321"
    assert normalize_plat("1234") is None
    assert normalize_plat("ABC 123 D") is None
    r = check_one("plat", "b1234abc")
    assert r["valid"] is True
    assert r["nilai_bersih"] == "B 1234 ABC"


# --- Provinsi -----------------------------------------------------------

def test_provinsi():
    assert normalize_provinsi("jabar") == "Jawa Barat"
    assert normalize_provinsi("Jawa barat ") == "Jawa Barat"
    assert normalize_provinsi("Provinsi Jawa Tengah") == "Jawa Tengah"
    assert normalize_provinsi("Jawa Brat") == "Jawa Barat"
    assert normalize_provinsi("Mars") is None
    assert normalize_provinsi("Jawa Selatan") is None  # jangan jadi Papua Selatan
    r = check_one("provinsi", "jabar")
    assert r["valid"] is True
    assert r["nilai_bersih"] == "Jawa Barat"


# --- Skor ---------------------------------------------------------------

def test_score_value():
    assert score_value("nik", NIK_L) == 100
    assert score_value("nik", "123") == 0
    assert score_value("hp", "081234567890") == 100
    assert score_value("hp", "") == 0
    assert score_value("provinsi", "Mars") == 0


def test_semua_kind_punya_label():
    assert set(KINDS) == {"nik", "npwp", "hp", "tanggal", "plat", "provinsi"}
    for k in KINDS:
        r = check_one(k, "")
        assert r["jenis"] == k and r["valid"] is False