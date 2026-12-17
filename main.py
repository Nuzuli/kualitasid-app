"""KualitasID — aplikasi Android (Kivy), v1.

Antarmuka berbahasa Indonesia: pilih jenis data, ketik nilainya,
ketuk "Periksa", lalu hasil valid/tidak valid beserta penjelasannya
muncul. Semua pemeriksaan berjalan lokal di HP (mesin stdlib-only
di engine.py) — tidak ada jaringan sama sekali.

Riwayat cek (v0.1.2): setiap cek disimpan LOKAL di folder data
privat aplikasi (user_data_dir/riwayat.json) dengan nilai yang
sudah TERSAMAR (history.py) — nilai asli tidak pernah disimpan.
Tombol Riwayat menampilkan 20 cek terakhir; Hapus Riwayat
menghapus file-nya (dua ketuk: ketuk pertama meminta konfirmasi).
Tidak ada izin baru dan tetap tanpa INTERNET.

Struktur UI meniru Sosmed Scanner v0.1.3 (main.py 272 baris):
tata letak tegak, palet teal/hijau, tanpa simbol centang/silang
(font bawaan HP kelas bawah tidak punya glyph itu dan
menampilkannya sebagai kotak kosong — terlihat di screenshot A02s,
6 Des 2026). Semua teks UI bebas emoji untuk alasan yang sama.

PELAJARAN v0.1.1 (crash saat dibuka): JANGAN PERNAH mengisi
background_down dengan tuple warna — properti itu StringProperty
(jalur gambar). background_down diisi "" saja; warna keadaan
ditekan tidak dipakai. py_compile TIDAK menangkap kesalahan ini;
hanya uji asap headless (tests/smoke_ui.py) yang menangkapnya.
"""

import os

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

from engine import KINDS, LABEL_KIND, check_one, score_value
from history import DISPLAY_ENTRIES, HistoryStore, format_entry

# --- Palet warna (angka 0-1, format Kivy) ------------------------------
TEAL = (0.0, 0.55, 0.50, 1)        # tombol Periksa
GREEN = (0.13, 0.47, 0.24, 1)      # hasil "Valid"
ROW_GREY = (0.17, 0.17, 0.19, 1)   # panel hasil netral
ROW_RED = (0.48, 0.16, 0.12, 1)    # hasil "Tidak valid"
TEXT_WHITE = (1, 1, 1, 1)
TEXT_DIM = (0.72, 0.72, 0.76, 1)


class KualitasIDApp(App):
    title = "KualitasID"

    def build(self):
        # Riwayat lokal tersamar. Env var hanya untuk uji asap headless
        # (mengarahkan file ke folder sementara); di HP selalu
        # user_data_dir, folder privat aplikasi.
        history_path = os.environ.get("KUALITASID_HISTORY_PATH") or os.path.join(
            self.user_data_dir, "riwayat.json"
        )
        self.history = HistoryStore(history_path)
        self._clear_armed = False

        root = BoxLayout(orientation="vertical", padding=16, spacing=10)

        root.add_widget(
            Label(
                text="KualitasID",
                font_size="26sp",
                bold=True,
                color=TEXT_WHITE,
                size_hint_y=None,
                height="42dp",
            )
        )
        root.add_widget(
            Label(
                text="Periksa data Indonesia: NIK, NPWP, HP, tanggal, plat, provinsi",
                font_size="14sp",
                color=TEXT_DIM,
                size_hint_y=None,
                height="24dp",
            )
        )

        # Pemilih jenis data.
        self.kind_spinner = Spinner(
            text=LABEL_KIND["nik"],
            values=[LABEL_KIND[k] for k in KINDS],
            font_size="18sp",
            size_hint_y=None,
            height="52dp",
            background_normal="",
            background_color=ROW_GREY,
            background_down="",
        )
        self.kind_spinner.bind(text=self._on_kind_changed)
        root.add_widget(self.kind_spinner)
        self.kind = "nik"

        self.value_input = TextInput(
            hint_text="Masukkan NIK (16 digit)",
            multiline=False,
            font_size="18sp",
            size_hint_y=None,
            height="52dp",
        )
        root.add_widget(self.value_input)

        self.check_button = Button(
            text="Periksa",
            font_size="19sp",
            bold=True,
            color=TEXT_WHITE,
            background_normal="",
            background_color=TEAL,
            # background_down="" — properti ini hanya menerima str
            # (lihat catatan v0.1.1 di docstring atas); JANGAN diisi
            # tuple warna, aplikasi akan crash saat dibuka.
            background_down="",
            size_hint_y=None,
            height="56dp",
        )
        self.check_button.bind(on_release=self._on_check)
        root.add_widget(self.check_button)

        # Baris riwayat: lihat 20 cek terakhir / hapus semuanya.
        history_row = BoxLayout(
            orientation="horizontal", spacing=10, size_hint_y=None, height="48dp"
        )
        self.history_button = Button(
            text="Riwayat",
            font_size="16sp",
            color=TEXT_WHITE,
            background_normal="",
            background_color=ROW_GREY,
            background_down="",
        )
        self.history_button.bind(on_release=self._on_show_history)
        history_row.add_widget(self.history_button)
        self.clear_history_button = Button(
            text="Hapus Riwayat",
            font_size="16sp",
            color=TEXT_WHITE,
            background_normal="",
            background_color=ROW_RED,
            background_down="",
        )
        self.clear_history_button.bind(on_release=self._on_clear_history)
        history_row.add_widget(self.clear_history_button)
        root.add_widget(history_row)
        self._refresh_history_button()

        # Panel hasil yang bisa digulir (penjelasan bisa panjang).
        self.result_label = Label(
            text="",
            font_size="16sp",
            color=TEXT_WHITE,
            size_hint_y=None,
            halign="left",
            valign="top",
        )
        self.result_label.bind(
            width=lambda _i, w: setattr(self.result_label, "text_size", (w - 16, None)),
            texture_size=lambda _i, s: setattr(self.result_label, "height", s[1] + 16),
        )
        panel = BoxLayout(
            orientation="vertical",
            padding=8,
            spacing=0,
            size_hint_y=None,
        )
        panel.bind(minimum_height=panel.setter("height"))
        panel.add_widget(self.result_label)
        scroll = ScrollView()
        scroll.add_widget(panel)
        root.add_widget(scroll)

        root.add_widget(
            Label(
                text="Dicek di HP, tanpa internet. Riwayat tersamar.",
                font_size="13sp",
                color=TEXT_DIM,
                size_hint_y=None,
                height="20dp",
            )
        )

        return root

    # --- Logika ---------------------------------------------------------

    def _on_kind_changed(self, _spinner, text):
        for kind, label in LABEL_KIND.items():
            if label == text:
                self.kind = kind
                break
        hint = {
            "nik": "Masukkan NIK (16 digit)",
            "npwp": "Masukkan NPWP (15 atau 16 digit)",
            "hp": "Masukkan nomor HP, mis. 0812-3456-7890",
            "tanggal": "Masukkan tanggal, mis. 17 Agustus 2026",
            "plat": "Masukkan plat nomor, mis. B 1234 ABC",
            "provinsi": "Masukkan nama provinsi, mis. Jawa Barat",
        }[self.kind]
        self.value_input.hint_text = hint
        self.value_input.text = ""
        self.result_label.text = ""

    def _on_check(self, _instance):
        value = self.value_input.text.strip()
        if not value:
            self.result_label.text = "Isi dulu nilainya ya"
            return
        result = check_one(self.kind, value)
        skor = score_value(self.kind, value)
        status = "VALID" if result["valid"] else "TIDAK VALID"
        lines = [f"{LABEL_KIND[self.kind]}: {status}  (skor {skor}/100)"]
        lines.append(f"Nilai: {result['nilai']}")
        if result["nilai_bersih"]:
            lines.append(f"Hasil bersih: {result['nilai_bersih']}")
        lines.append("")
        lines.append(result["penjelasan"])
        self.result_label.text = "\n".join(lines)
        # Simpan ke riwayat lokal — history.py hanya menyimpan nilai
        # tersamar, nilai asli tidak pernah ditulis ke file.
        self._clear_armed = False
        self.clear_history_button.text = "Hapus Riwayat"
        try:
            self.history.add(self.kind, value, skor, status)
        except OSError:
            pass  # riwayat gagal simpan tidak boleh mengganggu hasil cek
        self._refresh_history_button()

    # --- Riwayat ----------------------------------------------------------

    def _refresh_history_button(self):
        count = len(self.history.load())
        self.history_button.text = f"Riwayat ({count})" if count else "Riwayat"

    def _on_show_history(self, _instance):
        self._clear_armed = False
        self.clear_history_button.text = "Hapus Riwayat"
        entries = self.history.load()[:DISPLAY_ENTRIES]
        lines = ["Riwayat cek (nilai tersamar, hanya tersimpan di HP ini)"]
        lines.append("")
        if not entries:
            lines.append("Belum ada riwayat. Lakukan cek dulu ya.")
        else:
            for i, entry in enumerate(entries, 1):
                label = LABEL_KIND.get(entry["jenis"], entry["jenis"])
                lines.append(f"{i}. {format_entry(entry, label)}")
            lines.append("")
            lines.append(
                "Nilai asli tidak pernah disimpan. "
                "Ketuk Hapus Riwayat untuk menghapus semuanya."
            )
        self.result_label.text = "\n".join(lines)

    def _on_clear_history(self, _instance):
        """Dua ketuk: ketuk pertama meminta konfirmasi, kedua menghapus."""
        if not self.history.load():
            self._clear_armed = False
            self.clear_history_button.text = "Hapus Riwayat"
            self.result_label.text = "Riwayat sudah kosong, tidak ada yang dihapus."
            return False
        if not self._clear_armed:
            self._clear_armed = True
            self.clear_history_button.text = "Yakin hapus?"
            self.result_label.text = (
                "Hapus semua riwayat cek dari HP ini?\n"
                "Ketuk tombol Yakin hapus? sekali lagi untuk menghapus."
            )
            return False
        self.history.clear()
        self._clear_armed = False
        self.clear_history_button.text = "Hapus Riwayat"
        self._refresh_history_button()
        self.result_label.text = "Riwayat sudah dihapus dari HP ini."
        return True


if __name__ == "__main__":
    KualitasIDApp().run()
