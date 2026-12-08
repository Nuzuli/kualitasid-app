"""Uji asap headless untuk UI KualitasID (Kivy).

Meniru sosmed-scanner-app/tests/smoke_ui.py. Jalankan dari folder
proyek dengan:

    xvfb-run -a python tests/smoke_ui.py

PELAJARAN v0.1.1 aplikasi Scanner: py_compile TIDAK menangkap
kesalahan tipe properti Kivy — mis. background_down diisi tuple
warna padahal properti itu StringProperty (jalur gambar) — dan
aplikasi crash total saat dibuka di HP. Hanya tes ini yang
menangkapnya, jadi tes ini WAJIB lolos sebelum perubahan UI apa
pun dirilis.
"""
import os
import sys
import traceback

sys.path.insert(0, os.getcwd())
from kivy.config import Config
Config.set("graphics", "headless", "1")

try:
    import main as m
    app = m.KualitasIDApp()
    root = app.build()
    print("BUILD OK")

    # Pemeriksaan NIK valid (dummy sintetis, Jawa Barat).
    app.value_input.text = "3273011503850004"
    app._on_check(None)
    assert "VALID" in app.result_label.text, app.result_label.text
    assert "Jawa Barat" in app.result_label.text, app.result_label.text
    assert "327301******0004" in app.result_label.text, app.result_label.text
    print("NIK VALID OK:", app.result_label.text.splitlines()[0])

    # Pemeriksaan NIK tidak valid.
    app.value_input.text = "123"
    app._on_check(None)
    assert "TIDAK VALID" in app.result_label.text, app.result_label.text
    print("NIK INVALID OK:", app.result_label.text.splitlines()[0])

    # Ganti jenis ke HP, lalu periksa normalisasi +62.
    app._on_kind_changed(app.kind_spinner, "No. HP")
    assert app.kind == "hp"
    assert app.value_input.hint_text.startswith("Masukkan nomor HP")
    app.value_input.text = "0812-3456-7890"
    app._on_check(None)
    assert "VALID" in app.result_label.text, app.result_label.text
    assert "+6281234567890" in app.result_label.text, app.result_label.text
    print("HP OK:", app.result_label.text.splitlines()[1])

    # Input kosong tidak crash.
    app.value_input.text = "   "
    app._on_check(None)
    assert "Isi dulu" in app.result_label.text, app.result_label.text
    print("KOSONG OK")
except Exception:
    traceback.print_exc()
    print("SMOKE FAIL")
    sys.exit(1)
print("SMOKE OK")
