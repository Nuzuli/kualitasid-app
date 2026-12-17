"""Uji asap headless untuk UI KualitasID (Kivy).

Meniru sosmed-scanner-app/tests/smoke_ui.py. Jalankan dari folder
proyek dengan:

    xvfb-run -a venv/bin/python tests/smoke_ui.py

PELAJARAN v0.1.1 aplikasi Scanner: py_compile TIDAK menangkap
kesalahan tipe properti Kivy — mis. background_down diisi tuple
warna padahal properti itu StringProperty (jalur gambar) — dan
aplikasi crash total saat dibuka di HP. Hanya tes ini yang
menangkapnya, jadi tes ini WAJIB lolos sebelum perubahan UI apa
pun dirilis.

Sejak v0.1.2 tes ini juga menguji riwayat cek: entri tersimpan
lokal dengan nilai TERSAMAR (nilai asli dummy TIDAK boleh ada di
file JSON), tampilan riwayat, hapus riwayat dua ketuk sampai
file-nya benar-benar hilang, dan screenshot headless ukuran HP.
"""
import json
import os
import sys
import tempfile
import traceback

sys.path.insert(0, os.getcwd())
_tmpdir = tempfile.mkdtemp(prefix="kualitasid-smoke-")
_history_path = os.path.join(_tmpdir, "riwayat.json")
os.environ["KUALITASID_HISTORY_PATH"] = _history_path

from kivy.config import Config
Config.set("graphics", "headless", "1")
Config.set("graphics", "width", "420")
Config.set("graphics", "height", "800")

try:
    import history as hist
    import main as m

    # Penyamaran nilai riwayat (semua data dummy fiktif).
    assert hist.mask_value("3273011503850004") == "32***04"
    assert hist.mask_value("0812-3456-7890") == "08***90"
    assert hist.mask_value("Jabar") == "J***r"
    assert hist.mask_value("123") == "***"
    assert hist.mask_value("") == "***"
    print("SAMAR OK: 3273011503850004 -> 32***04")

    app = m.KualitasIDApp()
    root = app.build()
    print("BUILD OK")

    from kivy.base import EventLoop
    from kivy.core.window import Window
    Window.add_widget(root)
    for _ in range(10):
        EventLoop.idle()

    # Riwayat awal kosong.
    assert app.history.load() == []
    assert app.history_button.text == "Riwayat"

    # Pemeriksaan NIK valid (dummy sintetis, Jawa Barat).
    app.value_input.text = "3273011503850004"
    app.check_button.dispatch("on_release")
    assert "VALID" in app.result_label.text, app.result_label.text
    assert "Jawa Barat" in app.result_label.text, app.result_label.text
    assert "327301******0004" in app.result_label.text, app.result_label.text
    print("NIK VALID OK:", app.result_label.text.splitlines()[0])

    # Pemeriksaan NIK tidak valid.
    app.value_input.text = "123"
    app.check_button.dispatch("on_release")
    assert "TIDAK VALID" in app.result_label.text, app.result_label.text
    print("NIK INVALID OK:", app.result_label.text.splitlines()[0])

    # Ganti jenis ke HP, lalu periksa normalisasi +62.
    app._on_kind_changed(app.kind_spinner, "No. HP")
    assert app.kind == "hp"
    assert app.value_input.hint_text.startswith("Masukkan nomor HP")
    app.value_input.text = "0812-3456-7890"
    app.check_button.dispatch("on_release")
    assert "VALID" in app.result_label.text, app.result_label.text
    assert "+6281234567890" in app.result_label.text, app.result_label.text
    print("HP OK:", app.result_label.text.splitlines()[1])

    # Input kosong tidak crash dan TIDAK menambah riwayat.
    app.value_input.text = "   "
    app.check_button.dispatch("on_release")
    assert "Isi dulu" in app.result_label.text, app.result_label.text
    print("KOSONG OK")

    # --- Riwayat: 3 entri, nilai asli tidak ada di file JSON ---
    entries = app.history.load()
    assert len(entries) == 3, entries
    assert app.history_button.text == "Riwayat (3)", app.history_button.text
    # Terbaru dulu: HP, NIK tidak valid, NIK valid.
    assert entries[0]["jenis"] == "hp" and entries[0]["nilai_tersamar"] == "08***90"
    assert entries[0]["status"] == "VALID" and entries[0]["skor"] == 100
    assert entries[1]["nilai_tersamar"] == "***" and entries[1]["status"] == "TIDAK VALID"
    assert entries[2]["jenis"] == "nik" and entries[2]["nilai_tersamar"] == "32***04"
    assert all(e["waktu"] for e in entries), entries
    with open(_history_path, encoding="utf-8") as f:
        raw_json = f.read()
    for rahasia in ("3273011503850004", "7301150385", "0812-3456-7890",
                    "081234567890", "6281234567890", "3456-7890"):
        assert rahasia not in raw_json, f"nilai asli bocor ke riwayat: {rahasia}"
    json.loads(raw_json)  # file harus JSON yang sah
    print("RIWAYAT SIMPAN OK: 3 entri tersamar, nilai asli tidak di file")

    # --- Tampilan riwayat lewat tombolnya ---
    app.history_button.dispatch("on_release")
    for _ in range(10):
        EventLoop.idle()
    assert "Riwayat cek" in app.result_label.text, app.result_label.text
    assert "32***04" in app.result_label.text, app.result_label.text
    assert "08***90" in app.result_label.text, app.result_label.text
    assert "3273011503850004" not in app.result_label.text
    assert "hanya tersimpan di HP ini" in app.result_label.text
    print("RIWAYAT TAMPIL OK:")
    for line in app.result_label.text.splitlines():
        print("   ", line)

    # Screenshot headless ukuran HP dengan riwayat terbuka.
    shot = Window.screenshot(name="tests/screenshot-riwayat.png")
    # Kivy menyisipkan nomor urut (screenshot-riwayat0001.png);
    # normalkan ke nama tetap untuk verifikasi layout.
    if shot and os.path.basename(shot) != "screenshot-riwayat.png":
        os.replace(shot, "tests/screenshot-riwayat.png")
    assert os.path.isfile("tests/screenshot-riwayat.png")
    assert os.path.getsize("tests/screenshot-riwayat.png") > 5000
    print("SCREENSHOT OK: tests/screenshot-riwayat.png",
          os.path.getsize("tests/screenshot-riwayat.png"), "byte")

    # --- Hapus riwayat: dua ketuk, file benar-benar hilang ---
    app.clear_history_button.dispatch("on_release")
    assert app.clear_history_button.text == "Yakin hapus?"
    assert len(app.history.load()) == 3, "ketuk pertama tidak boleh menghapus"
    assert os.path.isfile(_history_path)
    app.clear_history_button.dispatch("on_release")
    assert app.history.load() == []
    assert not os.path.exists(_history_path), "file riwayat harus terhapus"
    assert app.history_button.text == "Riwayat"
    assert "sudah dihapus" in app.result_label.text, app.result_label.text
    print("HAPUS RIWAYAT OK: konfirmasi dua ketuk, file hilang")

    # Riwayat kosong ditampilkan dengan benar; hapus saat kosong aman.
    app.history_button.dispatch("on_release")
    assert "Belum ada riwayat" in app.result_label.text, app.result_label.text
    app.clear_history_button.dispatch("on_release")
    assert "sudah kosong" in app.result_label.text, app.result_label.text
    print("RIWAYAT KOSONG OK")

    # Cek lagi setelah hapus: riwayat mulai dari nol dan tetap jalan.
    app._on_kind_changed(app.kind_spinner, "Provinsi")
    app.value_input.text = "Jawa Barat"
    app.check_button.dispatch("on_release")
    assert "VALID" in app.result_label.text, app.result_label.text
    entries = app.history.load()
    assert len(entries) == 1 and entries[0]["nilai_tersamar"] == "Ja***at", entries
    print("CEK SETELAH HAPUS OK:", entries[0]["nilai_tersamar"])
except Exception:
    traceback.print_exc()
    print("SMOKE FAIL")
    sys.exit(1)
print("SMOKE OK")
