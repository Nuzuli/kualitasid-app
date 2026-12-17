"""Riwayat cek KualitasID — tersimpan lokal, nilai selalu tersamar.

Stdlib-only, bisa diimpor tanpa Kivy (seperti engine.py).

PRIVASI (penting): file riwayat TIDAK PERNAH menyimpan nilai asli.
Yang disimpan hanya: jenis cek, nilai TERSAMAR (maksimal 2 karakter
awal + "***" + 2 karakter akhir; nilai pendek disamarkan lebih
ketat), skor, status, dan waktu cek. File JSON-nya tinggal di
folder data privat aplikasi (user_data_dir) di HP pengguna —
tidak ada jaringan, tidak ada izin tambahan, dan pengguna bisa
menghapus seluruh riwayat kapan saja dari tombol Hapus Riwayat.

Tanda samaran memakai "***" (ASCII), bukan "•••": font bawaan HP
kelas bawah belum tentu punya glyph bullet dan bisa menampilkannya
sebagai kotak kosong (pelajaran yang sama dengan simbol
centang/silang di main.py).
"""

from __future__ import annotations

import json
import os
from datetime import datetime

# Batas entri yang disimpan di file; UI menampilkan 20 terbaru.
MAX_ENTRIES = 50
DISPLAY_ENTRIES = 20


def mask_value(value) -> str:
    """Samarkan nilai untuk riwayat. Contoh dummy:

    '3273011503850004' (NIK dummy) -> '32***04'
    '0812-3456-7890'               -> '08***90'
    'B 1234 ABC'                   -> 'B ***BC'  (spasi tepi dibuang)
    'Jabar'                        -> 'J***r'
    '123'                          -> '***'
    """
    s = "" if value is None else str(value).strip()
    if len(s) <= 4:
        return "***"
    if len(s) <= 8:
        # Nilai pendek: 2+2 karakter akan membocorkan hampir semuanya.
        return s[:1] + "***" + s[-1:]
    return s[:2] + "***" + s[-2:]


class HistoryStore:
    """Simpan/baca/hapus riwayat cek di satu file JSON lokal."""

    def __init__(self, path: str):
        self.path = path

    def load(self) -> list:
        """Baca entri (terbaru dulu). File rusak/hilang -> daftar kosong,
        aplikasi tidak boleh crash gara-gara riwayat."""
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return []
        if not isinstance(data, list):
            return []
        # Hanya terima entri berbentuk dict dengan kunci yang dikenal,
        # supaya file yang diubah tangan tidak bisa menyusupkan isi lain.
        entries = []
        for item in data:
            if isinstance(item, dict):
                entries.append({
                    "jenis": str(item.get("jenis", "")),
                    "nilai_tersamar": str(item.get("nilai_tersamar", "***")),
                    "skor": item.get("skor", 0),
                    "status": str(item.get("status", "")),
                    "waktu": str(item.get("waktu", "")),
                })
        return entries[:MAX_ENTRIES]

    def add(self, kind: str, value, score: int, status: str,
            when: datetime | None = None) -> dict:
        """Tambah satu entri. Nilai asli TIDAK disimpan — hanya samaran."""
        entry = {
            "jenis": kind,
            "nilai_tersamar": mask_value(value),
            "skor": int(score),
            "status": status,
            "waktu": (when or datetime.now()).isoformat(timespec="seconds"),
        }
        entries = [entry] + self.load()
        self._save(entries[:MAX_ENTRIES])
        return entry

    def clear(self) -> None:
        """Hapus seluruh riwayat: file-nya dihapus, bukan dikosongkan."""
        try:
            os.remove(self.path)
        except FileNotFoundError:
            pass

    def _save(self, entries: list) -> None:
        folder = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(folder, exist_ok=True)
        # Tulis ke file sementara lalu ganti, supaya file riwayat tidak
        # rusak setengah tertulis kalau aplikasi mati di tengah simpan.
        tmp_path = self.path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=1)
        os.replace(tmp_path, self.path)


def format_entry(entry: dict, label: str) -> str:
    """Satu baris riwayat untuk ditampilkan, mis.:
    '17-12-2026 09:30 - NIK 32***04 - VALID (skor 100/100)'
    """
    waktu = entry.get("waktu", "")
    try:
        waktu_tampil = datetime.fromisoformat(waktu).strftime("%d-%m-%Y %H:%M")
    except (ValueError, TypeError):
        waktu_tampil = waktu
    return (
        f"{waktu_tampil} - {label} {entry.get('nilai_tersamar', '***')} "
        f"- {entry.get('status', '')} (skor {entry.get('skor', 0)}/100)"
    )
