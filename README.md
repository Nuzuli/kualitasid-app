# KualitasID — Aplikasi Android (v1)

Aplikasi pemeriksa data Indonesia di HP, dari paket PyPI
**kualitasid v0.3.1** (github.com/Nuzuli/kualitasid). Semua
pemeriksaan berjalan **100% lokal di HP, tanpa internet**:
NIK, NPWP, nomor HP, tanggal, plat nomor, dan provinsi.

> **v1 hanya memeriksa SATU nilai per ketukan.** Upload file CSV
> (profil massal seperti di paket PyPI) BELUM dibangun — menunggu
> keputusan Joni soal cakupan v1. Mesinnya (`engine.py`) sudah
> mendukung semua jenis cek, jadi CSV tinggal ditambah UI-nya saja.

## Yang dicek (perilaku sama persis dengan paket PyPI)

- **NIK** — 16 digit; tanggal lahir di dalamnya (hari +40 untuk
  perempuan); abad sengaja ambigu: cek konsistensi NIK vs tanggal
  lahir hanya membandingkan (hari, bulan, tahun 2 digit).
- **NPWP** — 15 digit (format lama) atau 16 digit (format baru).
- **No. HP** — dinormalisasi ke format +62.
- **Tanggal** — format Indonesia: `17 Agustus 2026`, `17-08-2026`,
  `17/8/26`, `2026-08-17`.
- **Plat nomor** — pola Indonesia, mis. `B 1234 ABC`.
- **Provinsi** — nama baku + singkatan, mis. `jabar` → Jawa Barat.
- Normalisasi gaya `--bersihkan`: telepon → +62, tanggal → ISO,
  rupiah → angka (fungsi `parse_rupiah` di `engine.py`).

NIK yang ditampilkan di layar selalu **tersamarkan**
(`327301******0004`).

## Riwayat cek (v0.1.2)

Setiap cek disimpan sebagai riwayat **hanya di HP ini** (folder
data privat aplikasi, `riwayat.json`). Yang disimpan cuma jenis
cek, nilai **tersamar** (maksimal 2 karakter awal + `***` + 2
karakter akhir, mis. NIK dummy `32***04`; nilai pendek disamarkan
lebih ketat), skor, status, dan waktu cek. **Nilai asli tidak
pernah disimpan.** Tombol **Riwayat** menampilkan 20 cek terakhir,
tombol **Hapus Riwayat** menghapus seluruh riwayat dari HP kapan
saja (dua ketuk untuk konfirmasi). Fitur ini tidak menambah izin
apa pun dan aplikasi tetap tanpa internet.

## Struktur proyek

| File | Isi |
|---|---|
| `engine.py` | Mesin pemeriksa, stdlib-only, bisa diimpor tanpa Kivy |
| `history.py` | Riwayat cek lokal tersamar, stdlib-only, tanpa Kivy |
| `main.py` | UI Kivy (Indonesia, portrait, satu nilai per cek) |
| `tests/test_engine.py` | Tes pytest untuk mesin |
| `tests/smoke_ui.py` | Uji asap headless Kivy (WAJIB lolos sebelum rilis UI) |
| `buildozer.spec` | Konfigurasi build Android (tanpa izin INTERNET) |
| `icon.png` | Ikon sementara (disalin dari Sosmed Scanner) |

## Menjalankan tes mesin

```bash
python3 -m venv venv
source venv/bin/activate
pip install pytest
python3 -m pytest tests/test_engine.py -v
```

## Uji asap UI (headless)

```bash
pip install kivy
xvfb-run -a python tests/smoke_ui.py
```

Pelajaran dari Sosmed Scanner v0.1.1: `background_down` adalah
StringProperty (jalur gambar) — JANGAN PERNAH diisi tuple warna,
aplikasi crash saat dibuka. `py_compile` tidak menangkapnya, hanya
uji asap ini yang menangkapnya.

## Langkah ke HP (nanti, sama seperti Sosmed Scanner)

1. Buat repo GitHub baru (mis. `Nuzuli/kualitasid-app`).
2. Upload proyek ini, tambah workflow GitHub Actions Buildozer
   (salin pola dari repo `sosmed-scanner-app`).
3. Build APK (arm64-v8a + armeabi-v7a), unduh dari halaman Actions.
4. Pasang di HP, verifikasi dengan NIK dummy + nomor HP sendiri.
5. Baru setelah itu promosi (Threads / Dev.to / X) dan update
   listing SideProjectors.

## Build AAB untuk Play Store

Play Store hanya menerima format **AAB** (Android App Bundle),
bukan APK. Jalurnya sudah disiapkan:

- `buildozer.spec` memakai `android.release_artifact = aab`
  (hanya berlaku untuk build release; APK debug tidak berubah).
- Workflow **Build AAB (Play Store)** (`.github/workflows/build-aab.yml`)
  hanya jalan manual dari tab Actions → *Run workflow*. Hasilnya
  muncul sebagai artifact `kualitasid-aab` di halaman run.
- AAB untuk Play Console wajib **ditandatangani** dengan kunci
  unggah (keystore `.jks`). Kuncinya disimpan sebagai GitHub
  Secrets (`KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`,
  `KEY_PASSWORD`) — tidak pernah sebagai file di repo. Tanpa
  secret itu, build tetap jalan tetapi AAB-nya tanpa tanda tangan
  (hanya untuk uji jalur build, tidak bisa diunggah ke Play).

## Catatan

- Semua NIK di tes adalah **dummy sintetis** (kode provinsi 32
  Jawa Barat, tanggal fiktif) — bukan NIK orang sungguhan.
- Versi: 0.1.2.
