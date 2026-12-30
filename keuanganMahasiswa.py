"""Sistem Manajemen Keuangan Bulanan Mahasiswa - GUI Tkinter + Database SQLite"""
import calendar
import csv
import os
import sqlite3
import tkinter as tk
from abc import ABC, abstractmethod
from datetime import date, datetime, timedelta
from tkinter import ttk, messagebox, filedialog

KATEGORI = ["Makan", "Kos", "Kuota", "Hiburan", "Lainnya"]
SUMBER_DANA = ["Orang Tua", "Beasiswa", "Freelance"]
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
DB_DEFAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "keuangan.db")


# =====================================================================
#  FUNGSI BANTU (tanggal & format)
# =====================================================================
def hari_ini() -> date:
    return date.today()


def fmt_tgl(d: date) -> str:
    return f"{d.day:02d} {BULAN[d.month - 1]} {d.year}"


def label_periode(p) -> str:
    return f"{fmt_tgl(p[0])} - {fmt_tgl(p[1])}"


def parse_tanggal(teks: str) -> date:
    try:
        return datetime.strptime(teks.strip(), "%d-%m-%Y").date()
    except ValueError:
        raise ValueError("Format tanggal harus DD-MM-YYYY (contoh: 25-12-2026)!")


def parse_tgl_ganti(teks: str) -> int:
    try:
        return int(teks.strip())
    except ValueError:
        raise ValueError("Tanggal pergantian bulan harus berupa angka 1-31!")


def parse_nominal(teks: str) -> float:
    """Menerima format Indonesia: 1.500.000 atau 1500000 atau 1500,50"""
    bersih = teks.strip().replace("Rp", "").replace(" ", "")
    bersih = bersih.replace(".", "").replace(",", ".")
    try:
        return float(bersih)
    except ValueError:
        raise ValueError("Nominal harus berupa angka!")


def rupiah(x: float) -> str:
    return f"Rp{x:,.0f}".replace(",", ".")


def nominal_teks(x: float) -> str:
    """Nominal untuk diisikan kembali ke kolom input (bisa dibaca parse_nominal)."""
    return f"{x:.0f}" if float(x).is_integer() else f"{x:.2f}".replace(".", ",")


# =====================================================================
#  MODEL (OOP): Abstraction, Encapsulation, Inheritance, Polymorphism
# =====================================================================
class IKontrolAnggaran(ABC):
    @abstractmethod
    def cek_status_keuangan(self) -> str:
        pass


class Transaksi(ABC):
    _total_transaksi = 0  # static: jumlah objek transaksi yang dibuat

    def __init__(self, id_transaksi: str, nominal: float, keterangan: str, tanggal: date = None):
        self.__id_transaksi = id_transaksi
        self.__nominal = 0.0
        self.nominal = nominal  # lewat setter (validasi)
        self.__keterangan = keterangan
        tanggal = tanggal or hari_ini()
        if tanggal > hari_ini():
            raise ValueError("Tanggal transaksi tidak boleh di masa depan!")
        self.__tanggal = tanggal
        Transaksi._total_transaksi += 1

    @property
    def id_transaksi(self) -> str:
        return self.__id_transaksi

    @property
    def nominal(self) -> float:
        return self.__nominal

    @nominal.setter
    def nominal(self, nilai: float):
        if nilai < 0:
            raise ValueError("Nominal tidak boleh negatif!")
        self.__nominal = nilai

    @property
    def keterangan(self) -> str:
        return self.__keterangan

    @property
    def tanggal(self) -> date:
        return self.__tanggal

    def perbarui(self, nominal: float, keterangan: str, tanggal: date):
        """Mengubah data transaksi. Semua input divalidasi dulu sebelum disimpan."""
        if nominal < 0:
            raise ValueError("Nominal tidak boleh negatif!")
        if tanggal > hari_ini():
            raise ValueError("Tanggal transaksi tidak boleh di masa depan!")
        self.__nominal = nominal
        self.__keterangan = keterangan
        self.__tanggal = tanggal

    @classmethod
    def total_transaksi(cls) -> int:
        return cls._total_transaksi

    @abstractmethod
    def get_detail(self) -> str:
        """Sumber dana (pemasukan) atau kategori (pengeluaran)."""
        pass

    @abstractmethod
    def set_detail(self, nilai: str):
        pass

    @abstractmethod
    def hitung_dampak_saldo(self) -> float:
        pass

    @abstractmethod
    def get_info(self) -> str:
        pass


class Pemasukan(Transaksi):
    def __init__(self, id_transaksi, nominal, keterangan, sumber_dana, tanggal=None):
        super().__init__(id_transaksi, nominal, keterangan, tanggal)
        self.__sumber_dana = sumber_dana

    @property
    def sumber_dana(self) -> str:
        return self.__sumber_dana

    def get_detail(self) -> str:
        return self.__sumber_dana

    def set_detail(self, nilai: str):
        if not nilai:
            raise ValueError("Sumber dana tidak boleh kosong!")
        self.__sumber_dana = nilai

    def hitung_dampak_saldo(self) -> float:
        return self.nominal

    def get_info(self) -> str:
        return (f"[{self.id_transaksi}] {fmt_tgl(self.tanggal)} | PEMASUKAN | +{rupiah(self.nominal)} | "
                f"Sumber: {self.__sumber_dana} | {self.keterangan}")


class Pengeluaran(Transaksi):
    def __init__(self, id_transaksi, nominal, keterangan, kategori, tanggal=None):
        super().__init__(id_transaksi, nominal, keterangan, tanggal)
        self.__kategori = kategori

    @property
    def kategori(self) -> str:
        return self.__kategori

    def get_detail(self) -> str:
        return self.__kategori

    def set_detail(self, nilai: str):
        if not nilai:
            raise ValueError("Kategori tidak boleh kosong!")
        self.__kategori = nilai

    def hitung_dampak_saldo(self) -> float:
        return -self.nominal

    def get_info(self) -> str:
        return (f"[{self.id_transaksi}] {fmt_tgl(self.tanggal)} | PENGELUARAN | -{rupiah(self.nominal)} | "
                f"Kategori: {self.__kategori} | {self.keterangan}")


class Dompet(IKontrolAnggaran):
    def __init__(self, nama_mahasiswa: str, batas_pengeluaran_bulanan: float, tanggal_ganti_bulan: int = 1):
        if not nama_mahasiswa:
            raise ValueError("Nama mahasiswa tidak boleh kosong!")
        self.__nama = nama_mahasiswa
        self.__saldo = 0.0
        self.__daftar_transaksi: list[Transaksi] = []
        self.__batas = 0.0
        self.__tgl_ganti = 1
        self.ubah_pengaturan(batas_pengeluaran_bulanan, tanggal_ganti_bulan)

    # ----- getter -----
    @property
    def nama_mahasiswa(self) -> str:
        return self.__nama

    @property
    def saldo(self) -> float:
        return self.__saldo

    @property
    def batas_pengeluaran_bulanan(self) -> float:
        return self.__batas

    @property
    def tanggal_ganti_bulan(self) -> int:
        return self.__tgl_ganti

    @property
    def daftar_transaksi(self) -> list:
        return list(self.__daftar_transaksi)  # salinan, tidak bisa diubah dari luar

    # ----- pengaturan (tervalidasi) -----
    def ubah_pengaturan(self, batas: float, tanggal_ganti_bulan: int):
        if batas < 0:
            raise ValueError("Batas pengeluaran tidak boleh negatif!")
        if not 1 <= tanggal_ganti_bulan <= 31:
            raise ValueError("Tanggal pergantian bulan harus antara 1 sampai 31!")
        self.__batas = batas
        self.__tgl_ganti = tanggal_ganti_bulan

    # ----- periode bulanan -----
    def _mulai_bulan(self, tahun: int, bulan: int, geser: int = 0) -> date:
        """Tanggal pergantian bulan pada bulan (tahun, bulan) yang digeser `geser` bulan.
        Jika bulan itu lebih pendek dari tanggal pergantian (mis. 31 di bulan April
        atau Februari), dipakai hari terakhir bulan tersebut."""
        idx = tahun * 12 + (bulan - 1) + geser
        t, b = idx // 12, idx % 12 + 1
        hari = min(self.__tgl_ganti, calendar.monthrange(t, b)[1])
        return date(t, b, hari)

    def hitung_periode(self, tgl: date):
        """Periode (mulai, akhir) yang memuat tanggal `tgl`."""
        mulai = self._mulai_bulan(tgl.year, tgl.month)
        if tgl < mulai:
            mulai = self._mulai_bulan(tgl.year, tgl.month, -1)
        akhir = self._mulai_bulan(mulai.year, mulai.month, 1) - timedelta(days=1)
        return mulai, akhir

    def periode_saat_ini(self):
        return self.hitung_periode(hari_ini())

    def daftar_periode(self) -> list:
        """Semua periode yang punya transaksi + periode berjalan (terbaru lebih dulu)."""
        mulai = {self.hitung_periode(t.tanggal)[0] for t in self.__daftar_transaksi}
        mulai.add(self.periode_saat_ini()[0])
        return [self.hitung_periode(m) for m in sorted(mulai, reverse=True)]

    def transaksi_periode(self, periode=None) -> list:
        """periode=None -> semua transaksi."""
        if periode is None:
            return list(self.__daftar_transaksi)
        return [t for t in self.__daftar_transaksi if periode[0] <= t.tanggal <= periode[1]]

    # ----- transaksi -----
    def tambah_transaksi(self, t: Transaksi):
        dampak = t.hitung_dampak_saldo()  # polymorphism
        if self.__saldo + dampak < 0:
            raise RuntimeError(f"Saldo tidak mencukupi! Sisa saldo: {rupiah(self.__saldo)}")
        self.__daftar_transaksi.append(t)
        self.__saldo += dampak

    def pulihkan_transaksi(self, t: Transaksi):
        """Dipakai saat memuat dari database: transaksi sudah pernah tervalidasi."""
        self.__daftar_transaksi.append(t)
        self.__saldo += t.hitung_dampak_saldo()

    def cari_by_id(self, id_transaksi: str) -> Transaksi:
        for t in self.__daftar_transaksi:
            if t.id_transaksi == id_transaksi:
                return t
        raise ValueError("Transaksi tidak ditemukan.")

    def hapus_transaksi(self, id_transaksi: str):
        t = self.cari_by_id(id_transaksi)
        saldo_baru = self.__saldo - t.hitung_dampak_saldo()
        if round(saldo_baru, 2) < 0:
            raise RuntimeError("Transaksi tidak dapat dihapus karena saldo akan menjadi negatif "
                               f"({rupiah(saldo_baru)})!")
        self.__daftar_transaksi.remove(t)
        self.__saldo = saldo_baru

    def ubah_transaksi(self, id_transaksi: str, nominal: float, keterangan: str,
                       tanggal: date, detail: str) -> Transaksi:
        t = self.cari_by_id(id_transaksi)
        lama = (t.nominal, t.keterangan, t.tanggal)
        detail_lama = t.get_detail()
        dampak_lama = t.hitung_dampak_saldo()
        t.perbarui(nominal, keterangan, tanggal)  # validasi
        try:
            t.set_detail(detail)
        except ValueError:
            t.perbarui(*lama)
            raise
        saldo_baru = self.__saldo - dampak_lama + t.hitung_dampak_saldo()
        if round(saldo_baru, 2) < 0:
            t.perbarui(*lama)
            t.set_detail(detail_lama)
            raise RuntimeError("Perubahan ditolak karena saldo akan menjadi negatif "
                               f"({rupiah(saldo_baru)})!")
        self.__saldo = saldo_baru
        return t

    def hitung_total_pengeluaran(self, periode=None) -> float:
        """periode=None -> periode berjalan."""
        periode = periode or self.periode_saat_ini()
        return sum(t.nominal for t in self.transaksi_periode(periode) if isinstance(t, Pengeluaran))

    def cek_status_keuangan(self) -> str:
        total = self.hitung_total_pengeluaran()
        if total > self.__batas:
            return "BAHAYA: Pengeluaran sudah MELEBIHI batas bulanan!"
        if self.__batas > 0 and total >= 0.8 * self.__batas:
            return "PERINGATAN: Pengeluaran sudah mencapai 80% atau lebih dari batas bulanan!"
        return "AMAN: Pengeluaran masih terkendali."

    # Pengganti overloading: perilaku dibedakan dari tipe argumen
    def cari_transaksi(self, kriteria, periode=None) -> list:
        sumber = self.transaksi_periode(periode)
        if isinstance(kriteria, str):
            return [t for t in sumber
                    if isinstance(t, Pengeluaran) and t.kategori.lower() == kriteria.lower()]
        if isinstance(kriteria, (int, float)):
            return [t for t in sumber if t.nominal >= kriteria]
        raise TypeError("Kriteria harus berupa kategori (str) atau nominal (angka)")


# =====================================================================
#  DATABASE (SQLite)
# =====================================================================
class DatabaseKeuangan:
    def __init__(self, path: str = DB_DEFAULT):
        self.conn = sqlite3.connect(path)
        self.conn.execute("""CREATE TABLE IF NOT EXISTS dompet (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            nama TEXT NOT NULL,
            batas REAL NOT NULL,
            tanggal_ganti_bulan INTEGER NOT NULL,
            periode_terakhir TEXT)""")
        self.conn.execute("""CREATE TABLE IF NOT EXISTS transaksi (
            id_transaksi TEXT PRIMARY KEY,
            jenis TEXT NOT NULL CHECK (jenis IN ('MASUK', 'KELUAR')),
            nominal REAL NOT NULL CHECK (nominal >= 0),
            keterangan TEXT,
            detail TEXT,
            tanggal TEXT NOT NULL)""")
        self.conn.commit()

    def simpan_dompet(self, d: Dompet, periode_terakhir: date = None):
        mulai = (periode_terakhir or d.periode_saat_ini()[0]).isoformat()
        with self.conn:
            self.conn.execute(
                """INSERT INTO dompet (id, nama, batas, tanggal_ganti_bulan, periode_terakhir)
                   VALUES (1, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET nama=excluded.nama, batas=excluded.batas,
                   tanggal_ganti_bulan=excluded.tanggal_ganti_bulan,
                   periode_terakhir=excluded.periode_terakhir""",
                (d.nama_mahasiswa, d.batas_pengeluaran_bulanan, d.tanggal_ganti_bulan, mulai))

    def simpan_transaksi(self, t: Transaksi):
        jenis = "MASUK" if isinstance(t, Pemasukan) else "KELUAR"
        detail = t.get_detail()
        with self.conn:
            self.conn.execute(
                "INSERT INTO transaksi VALUES (?, ?, ?, ?, ?, ?)",
                (t.id_transaksi, jenis, t.nominal, t.keterangan, detail, t.tanggal.isoformat()))

    def perbarui_transaksi(self, t: Transaksi):
        with self.conn:
            self.conn.execute(
                "UPDATE transaksi SET nominal=?, keterangan=?, detail=?, tanggal=? WHERE id_transaksi=?",
                (t.nominal, t.keterangan, t.get_detail(), t.tanggal.isoformat(), t.id_transaksi))

    def hapus_transaksi(self, id_transaksi: str):
        with self.conn:
            self.conn.execute("DELETE FROM transaksi WHERE id_transaksi = ?", (id_transaksi,))

    def id_baru(self) -> str:
        n = self.conn.execute(
            "SELECT COALESCE(MAX(CAST(SUBSTR(id_transaksi, 5) AS INTEGER)), 0) + 1 FROM transaksi").fetchone()[0]
        return f"TRX-{n}"

    def muat(self):
        """Mengembalikan (Dompet, periode_terakhir) atau (None, None) bila belum ada data."""
        row = self.conn.execute(
            "SELECT nama, batas, tanggal_ganti_bulan, periode_terakhir FROM dompet WHERE id = 1").fetchone()
        if row is None:
            return None, None
        dompet = Dompet(row[0], row[1], row[2])
        for id_t, jenis, nominal, ket, detail, tgl in self.conn.execute(
                "SELECT id_transaksi, jenis, nominal, keterangan, detail, tanggal FROM transaksi ORDER BY rowid"):
            tanggal = date.fromisoformat(tgl)
            if jenis == "MASUK":
                t = Pemasukan(id_t, nominal, ket, detail, tanggal)
            else:
                t = Pengeluaran(id_t, nominal, ket, detail, tanggal)
            dompet.pulihkan_transaksi(t)
        return dompet, row[3]

    def hapus_semua(self):
        with self.conn:
            self.conn.execute("DELETE FROM transaksi")
            self.conn.execute("DELETE FROM dompet")

    def tutup(self):
        self.conn.close()


# =====================================================================
#  GUI (Tkinter)
# =====================================================================
class AplikasiKeuangan(tk.Tk):
    WARNA = {"AMAN": "#2e7d32", "PERINGATAN": "#ef6c00", "BAHAYA": "#c62828"}

    def __init__(self, db_path: str = DB_DEFAULT):
        super().__init__()
        self.title("Manajemen Keuangan Bulanan Mahasiswa")
        self.geometry("1000x680")
        self.minsize(900, 600)
        self.frame_aktif = None
        self.periode_map = {}
        ttk.Style(self).theme_use("clam")
        self.protocol("WM_DELETE_WINDOW", self.tutup)

        self.db = DatabaseKeuangan(db_path)
        self.dompet, periode_terakhir = self.db.muat()
        if self.dompet is None:
            self.tampil_setup()
        else:
            self.tampil_utama()
            sekarang = self.dompet.periode_saat_ini()[0].isoformat()
            if periode_terakhir != sekarang:
                self.db.simpan_dompet(self.dompet)
                self.after(300, self.info_periode_baru)

    def tutup(self):
        self.db.tutup()
        self.destroy()

    def info_periode_baru(self):
        messagebox.showinfo(
            "Periode Baru",
            f"Periode anggaran baru dimulai:\n{label_periode(self.dompet.periode_saat_ini())}\n\n"
            "Total pengeluaran periode ini dihitung dari Rp0. Sisa saldo tetap dibawa.")

    def ganti_frame(self, frame):
        if self.frame_aktif is not None:
            self.frame_aktif.destroy()
        self.frame_aktif = frame
        frame.pack(fill="both", expand=True)

    # ---------------- Layar 1: inisialisasi dompet (KF-01) ----------------
    def tampil_setup(self):
        f = ttk.Frame(self, padding=40)
        box = ttk.LabelFrame(f, text=" Inisialisasi Dompet ", padding=25)
        box.place(relx=0.5, rely=0.45, anchor="center")

        ttk.Label(box, text="Sistem Manajemen Keuangan\nBulanan Mahasiswa",
                  font=("Segoe UI", 15, "bold"), justify="center").grid(row=0, column=0, columnspan=2, pady=(0, 15))
        ttk.Label(box, text="Nama mahasiswa").grid(row=1, column=0, sticky="w", pady=5)
        self.e_nama = ttk.Entry(box, width=30)
        self.e_nama.grid(row=1, column=1, pady=5, padx=(10, 0))
        ttk.Label(box, text="Batas pengeluaran bulanan (Rp)").grid(row=2, column=0, sticky="w", pady=5)
        self.e_batas = ttk.Entry(box, width=30)
        self.e_batas.grid(row=2, column=1, pady=5, padx=(10, 0))
        ttk.Label(box, text="Tanggal pergantian bulan (1-31)").grid(row=3, column=0, sticky="w", pady=5)
        self.sp_tgl = ttk.Spinbox(box, from_=1, to=31, width=8)
        self.sp_tgl.set(1)
        self.sp_tgl.grid(row=3, column=1, pady=5, padx=(10, 0), sticky="w")
        ttk.Label(box, text="Contoh: isi 25 jika uang bulanan masuk tiap tanggal 25.\n"
                            "Periode anggaran berjalan dari tanggal tersebut sampai sehari sebelum\n"
                            "tanggal yang sama di bulan berikutnya. Jika bulan itu lebih pendek\n"
                            "(mis. tanggal 31 di bulan April), dipakai hari terakhir bulan tersebut.",
                  foreground="#555555", justify="left").grid(row=4, column=0, columnspan=2, sticky="w", pady=(0, 5))
        ttk.Button(box, text="Mulai", command=self.buat_dompet).grid(row=5, column=0, columnspan=2, pady=(10, 0), sticky="ew")
        self.e_nama.focus()
        self.bind("<Return>", lambda e: self.buat_dompet() if self.dompet is None else None)
        self.ganti_frame(f)

    def buat_dompet(self):
        try:
            d = Dompet(self.e_nama.get().strip(), parse_nominal(self.e_batas.get()),
                       parse_tgl_ganti(self.sp_tgl.get()))
            self.db.simpan_dompet(d)
        except (ValueError, sqlite3.Error) as e:
            messagebox.showerror("Error", str(e))
            return
        self.dompet = d
        self.unbind("<Return>")
        self.tampil_utama()

    # ---------------- Layar 2: menu utama ----------------
    def tampil_utama(self):
        f = ttk.Frame(self, padding=10)

        # --- Ringkasan & status anggaran (KF-04) ---
        atas = ttk.LabelFrame(f, text=f" Dompet: {self.dompet.nama_mahasiswa} ", padding=10)
        atas.pack(fill="x")
        self.lbl_saldo = ttk.Label(atas, font=("Segoe UI", 11, "bold"))
        self.lbl_keluar = ttk.Label(atas, font=("Segoe UI", 10))
        self.lbl_batas = ttk.Label(atas, font=("Segoe UI", 10))
        self.lbl_saldo.grid(row=0, column=0, padx=(0, 25), sticky="w")
        self.lbl_keluar.grid(row=0, column=1, padx=(0, 25), sticky="w")
        self.lbl_batas.grid(row=0, column=2, sticky="w")

        self.lbl_periode = ttk.Label(atas, font=("Segoe UI", 10), foreground="#1565c0")
        self.lbl_periode.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        tombol = ttk.Frame(atas)
        tombol.grid(row=1, column=2, sticky="e", pady=(6, 0))
        ttk.Button(tombol, text="Pengaturan", command=self.buka_pengaturan).pack(side="left", padx=(0, 6))
        ttk.Button(tombol, text="Reset Data", command=self.reset_data).pack(side="left")

        self.lbl_status = tk.Label(atas, font=("Segoe UI", 10, "bold"), fg="white", anchor="w", padx=8, pady=4)
        self.lbl_status.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.progress = ttk.Progressbar(atas, maximum=100)
        self.progress.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        atas.columnconfigure(2, weight=1)

        tengah = ttk.Frame(f)
        tengah.pack(fill="both", expand=True, pady=(10, 0))

        # --- Form input (KF-02, KF-03) ---
        kiri = ttk.Notebook(tengah, width=290)
        kiri.pack(side="left", fill="y", padx=(0, 10))
        kiri.add(self.buat_tab_pemasukan(kiri), text="Catat Pemasukan")
        kiri.add(self.buat_tab_pengeluaran(kiri), text="Catat Pengeluaran")

        # --- Riwayat & pencarian (KF-05, KF-06) ---
        kanan = ttk.Frame(tengah)
        kanan.pack(side="left", fill="both", expand=True)

        baris_periode = ttk.Frame(kanan)
        baris_periode.pack(fill="x", pady=(0, 6))
        ttk.Label(baris_periode, text="Periode:").pack(side="left")
        self.cb_periode = ttk.Combobox(baris_periode, state="readonly", width=34)
        self.cb_periode.pack(side="left", padx=(6, 0))
        self.cb_periode.bind("<<ComboboxSelected>>", lambda e: self.refresh())

        cari = ttk.LabelFrame(kanan, text=" Cari Transaksi (pada periode terpilih) ", padding=8)
        cari.pack(fill="x")
        self.cb_mode = ttk.Combobox(cari, values=["Kategori pengeluaran", "Nominal minimal"],
                                    state="readonly", width=20)
        self.cb_mode.current(0)
        self.cb_mode.grid(row=0, column=0, padx=(0, 6))
        self.cb_mode.bind("<<ComboboxSelected>>", self.ganti_mode_cari)
        self.cb_nilai = ttk.Combobox(cari, values=KATEGORI, state="readonly", width=16)
        self.cb_nilai.current(0)
        self.cb_nilai.grid(row=0, column=1, padx=(0, 6))
        ttk.Button(cari, text="Cari", command=self.cari).grid(row=0, column=2, padx=(0, 6))
        ttk.Button(cari, text="Reset Pencarian", command=self.refresh).grid(row=0, column=3)

        self.lbl_hasil = ttk.Label(kanan, text="Riwayat transaksi", font=("Segoe UI", 10, "bold"))
        self.lbl_hasil.pack(anchor="w", pady=(10, 3))

        aksi = ttk.Frame(kanan)
        aksi.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(aksi, text="Edit Terpilih", command=self.edit_terpilih).pack(side="left", padx=(0, 6))
        ttk.Button(aksi, text="Hapus Terpilih", command=self.hapus_terpilih).pack(side="left", padx=(0, 10))
        ttk.Label(aksi, text="(klik dua kali pada baris untuk mengedit)",
                  foreground="#777777").pack(side="left")
        ttk.Button(aksi, text="Ekspor ke CSV", command=self.ekspor_csv).pack(side="right")

        kolom = ("tanggal", "id", "jenis", "nominal", "detail", "ket")
        tabel = ttk.Frame(kanan)
        tabel.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tabel, columns=kolom, show="headings")
        for k, judul, lebar in [("tanggal", "Tanggal", 90), ("id", "ID", 55), ("jenis", "Jenis", 85),
                                ("nominal", "Nominal", 105), ("detail", "Kategori/Sumber", 105),
                                ("ket", "Keterangan", 140)]:
            self.tree.heading(k, text=judul)
            self.tree.column(k, width=lebar, anchor="e" if k == "nominal" else "w")
        sb = ttk.Scrollbar(tabel, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("masuk", foreground="#2e7d32")
        self.tree.tag_configure("keluar", foreground="#c62828")
        self.tree.bind("<Double-1>", lambda e: self.edit_terpilih())
        self.tree.bind("<Delete>", lambda e: self.hapus_terpilih())

        self.ganti_frame(f)
        self.refresh()

    def _isi_tanggal_hari_ini(self, entry):
        entry.delete(0, "end")
        entry.insert(0, hari_ini().strftime("%d-%m-%Y"))

    def buat_tab_pemasukan(self, parent):
        t = ttk.Frame(parent, padding=15)
        ttk.Label(t, text="Tanggal (DD-MM-YYYY)").pack(anchor="w")
        self.in_tgl = ttk.Entry(t)
        self._isi_tanggal_hari_ini(self.in_tgl)
        self.in_tgl.pack(fill="x", pady=(0, 10))
        ttk.Label(t, text="Nominal (Rp)").pack(anchor="w")
        self.in_nominal = ttk.Entry(t)
        self.in_nominal.pack(fill="x", pady=(0, 10))
        ttk.Label(t, text="Sumber dana").pack(anchor="w")
        self.in_sumber = ttk.Combobox(t, values=SUMBER_DANA, state="readonly")
        self.in_sumber.current(0)
        self.in_sumber.pack(fill="x", pady=(0, 10))
        ttk.Label(t, text="Keterangan").pack(anchor="w")
        self.in_ket = ttk.Entry(t)
        self.in_ket.pack(fill="x", pady=(0, 15))
        ttk.Button(t, text="Simpan Pemasukan", command=self.simpan_pemasukan).pack(fill="x")
        return t

    def buat_tab_pengeluaran(self, parent):
        t = ttk.Frame(parent, padding=15)
        ttk.Label(t, text="Tanggal (DD-MM-YYYY)").pack(anchor="w")
        self.out_tgl = ttk.Entry(t)
        self._isi_tanggal_hari_ini(self.out_tgl)
        self.out_tgl.pack(fill="x", pady=(0, 10))
        ttk.Label(t, text="Nominal (Rp)").pack(anchor="w")
        self.out_nominal = ttk.Entry(t)
        self.out_nominal.pack(fill="x", pady=(0, 10))
        ttk.Label(t, text="Kategori").pack(anchor="w")
        self.out_kat = ttk.Combobox(t, values=KATEGORI, state="readonly")
        self.out_kat.current(0)
        self.out_kat.pack(fill="x", pady=(0, 10))
        ttk.Label(t, text="Keterangan").pack(anchor="w")
        self.out_ket = ttk.Entry(t)
        self.out_ket.pack(fill="x", pady=(0, 15))
        ttk.Button(t, text="Simpan Pengeluaran", command=self.simpan_pengeluaran).pack(fill="x")
        return t

    # ---------------- Aksi ----------------
    def simpan_pemasukan(self):
        try:
            t = Pemasukan(self.db.id_baru(), parse_nominal(self.in_nominal.get()),
                          self.in_ket.get().strip(), self.in_sumber.get(),
                          parse_tanggal(self.in_tgl.get()))
            self.dompet.tambah_transaksi(t)
            self.db.simpan_transaksi(t)
        except (ValueError, RuntimeError, sqlite3.Error) as e:
            messagebox.showerror("Error", str(e))
            return
        self.in_nominal.delete(0, "end")
        self.in_ket.delete(0, "end")
        self._isi_tanggal_hari_ini(self.in_tgl)
        self.refresh()

    def simpan_pengeluaran(self):
        try:
            t = Pengeluaran(self.db.id_baru(), parse_nominal(self.out_nominal.get()),
                            self.out_ket.get().strip(), self.out_kat.get(),
                            parse_tanggal(self.out_tgl.get()))
            self.dompet.tambah_transaksi(t)
            self.db.simpan_transaksi(t)
        except (ValueError, RuntimeError, sqlite3.Error) as e:
            messagebox.showerror("Error", str(e))
            return
        self.out_nominal.delete(0, "end")
        self.out_ket.delete(0, "end")
        self._isi_tanggal_hari_ini(self.out_tgl)
        self.refresh()
        # use case include: cek status & peringatan (hanya jika transaksi di periode berjalan)
        mulai, akhir = self.dompet.periode_saat_ini()
        status = self.dompet.cek_status_keuangan()
        if mulai <= t.tanggal <= akhir and not status.startswith("AMAN"):
            messagebox.showwarning("Peringatan Anggaran", status)

    def ganti_mode_cari(self, _=None):
        if self.cb_mode.current() == 0:
            self.cb_nilai.config(values=KATEGORI, state="readonly")
            self.cb_nilai.current(0)
        else:
            self.cb_nilai.config(values=[], state="normal")
            self.cb_nilai.set("")

    def periode_dipilih(self):
        return self.periode_map.get(self.cb_periode.get())

    def cari(self):
        periode = self.periode_dipilih()
        try:
            if self.cb_mode.current() == 0:
                hasil = self.dompet.cari_transaksi(self.cb_nilai.get(), periode)
                judul = f"Hasil pencarian kategori: {self.cb_nilai.get()}"
            else:
                minimal = parse_nominal(self.cb_nilai.get())
                hasil = self.dompet.cari_transaksi(minimal, periode)
                judul = f"Transaksi dengan nominal >= {rupiah(minimal)}"
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return
        self.isi_tabel(hasil)
        self.lbl_hasil.config(text=f"{judul} ({len(hasil)} ditemukan)")
        if not hasil:
            messagebox.showinfo("Pencarian", "Transaksi tidak ditemukan.")

    # ---------------- Edit, hapus, ekspor ----------------
    def _transaksi_terpilih(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Pilih Transaksi", "Pilih satu transaksi pada tabel terlebih dahulu.")
            return None
        try:
            return self.dompet.cari_by_id(sel[0])
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return None

    def edit_terpilih(self):
        t = self._transaksi_terpilih()
        if t is not None:
            self.buka_edit(t)

    def buka_edit(self, t):
        pemasukan = isinstance(t, Pemasukan)
        w = tk.Toplevel(self)
        w.title(f"Edit {t.id_transaksi}")
        w.resizable(False, False)
        w.transient(self)
        box = ttk.Frame(w, padding=20)
        box.pack()
        ttk.Label(box, text=f"{'Pemasukan' if pemasukan else 'Pengeluaran'} {t.id_transaksi}",
                  font=("Segoe UI", 11, "bold")).grid(row=0, column=0, columnspan=2, pady=(0, 10))

        ttk.Label(box, text="Tanggal (DD-MM-YYYY)").grid(row=1, column=0, sticky="w", pady=4)
        e_tgl = ttk.Entry(box, width=26)
        e_tgl.insert(0, t.tanggal.strftime("%d-%m-%Y"))
        e_tgl.grid(row=1, column=1, padx=(10, 0))

        ttk.Label(box, text="Nominal (Rp)").grid(row=2, column=0, sticky="w", pady=4)
        e_nom = ttk.Entry(box, width=26)
        e_nom.insert(0, nominal_teks(t.nominal))
        e_nom.grid(row=2, column=1, padx=(10, 0))

        pilihan = list(SUMBER_DANA if pemasukan else KATEGORI)
        if t.get_detail() not in pilihan:
            pilihan.append(t.get_detail())
        ttk.Label(box, text="Sumber dana" if pemasukan else "Kategori").grid(row=3, column=0, sticky="w", pady=4)
        cb = ttk.Combobox(box, values=pilihan, state="readonly", width=23)
        cb.set(t.get_detail())
        cb.grid(row=3, column=1, padx=(10, 0))

        ttk.Label(box, text="Keterangan").grid(row=4, column=0, sticky="w", pady=4)
        e_ket = ttk.Entry(box, width=26)
        e_ket.insert(0, t.keterangan or "")
        e_ket.grid(row=4, column=1, padx=(10, 0))

        ttk.Button(box, text="Simpan Perubahan",
                   command=lambda: self.simpan_edit(t.id_transaksi, e_tgl.get(), e_nom.get(),
                                                    cb.get(), e_ket.get(), w)
                   ).grid(row=5, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        w.grab_set()

    def simpan_edit(self, id_transaksi, tgl_teks, nominal_teks_, detail, ket, dialog=None):
        try:
            t = self.dompet.ubah_transaksi(id_transaksi, parse_nominal(nominal_teks_), ket.strip(),
                                           parse_tanggal(tgl_teks), detail)
            self.db.perbarui_transaksi(t)
        except (ValueError, RuntimeError, sqlite3.Error) as e:
            messagebox.showerror("Error", str(e))
            return
        if dialog is not None:
            dialog.destroy()
        self.refresh()

    def hapus_terpilih(self):
        t = self._transaksi_terpilih()
        if t is None:
            return
        if not messagebox.askyesno("Hapus Transaksi", f"Hapus transaksi berikut?\n\n{t.get_info()}"):
            return
        try:
            self.dompet.hapus_transaksi(t.id_transaksi)
            self.db.hapus_transaksi(t.id_transaksi)
        except (ValueError, RuntimeError, sqlite3.Error) as e:
            messagebox.showerror("Error", str(e))
            return
        self.refresh()

    def ekspor_csv(self, path: str = None):
        """Menyimpan seluruh transaksi ke file CSV (bisa dibuka di Excel)."""
        if path is None:
            path = filedialog.asksaveasfilename(
                title="Simpan data transaksi", defaultextension=".csv",
                filetypes=[("File CSV", "*.csv")], initialfile=f"transaksi_{hari_ini().isoformat()}.csv")
            if not path:
                return
        daftar = sorted(self.dompet.daftar_transaksi, key=lambda x: x.tanggal)
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(["ID", "Tanggal", "Jenis", "Nominal", "Kategori/Sumber", "Keterangan"])
                for t in daftar:
                    nom = int(t.nominal) if float(t.nominal).is_integer() else t.nominal
                    w.writerow([t.id_transaksi, t.tanggal.isoformat(),
                                "Pemasukan" if isinstance(t, Pemasukan) else "Pengeluaran",
                                nom, t.get_detail(), t.keterangan])
        except OSError as e:
            messagebox.showerror("Error", f"Gagal menyimpan file: {e}")
            return
        messagebox.showinfo("Ekspor Berhasil", f"{len(daftar)} transaksi disimpan ke:\n{path}")

    # ---------------- Pengaturan & reset ----------------
    def buka_pengaturan(self):
        w = tk.Toplevel(self)
        w.title("Pengaturan")
        w.resizable(False, False)
        w.transient(self)
        box = ttk.Frame(w, padding=20)
        box.pack()
        ttk.Label(box, text="Batas pengeluaran bulanan (Rp)").grid(row=0, column=0, sticky="w", pady=5)
        e_batas = ttk.Entry(box, width=22)
        e_batas.insert(0, f"{self.dompet.batas_pengeluaran_bulanan:.0f}")
        e_batas.grid(row=0, column=1, padx=(10, 0))
        ttk.Label(box, text="Tanggal pergantian bulan (1-31)").grid(row=1, column=0, sticky="w", pady=5)
        sp = ttk.Spinbox(box, from_=1, to=31, width=8)
        sp.set(self.dompet.tanggal_ganti_bulan)
        sp.grid(row=1, column=1, padx=(10, 0), sticky="w")
        ttk.Button(box, text="Simpan",
                   command=lambda: self.simpan_pengaturan(e_batas.get(), sp.get(), w)
                   ).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        w.grab_set()

    def simpan_pengaturan(self, batas_teks, tgl_teks, dialog=None):
        try:
            self.dompet.ubah_pengaturan(parse_nominal(batas_teks), parse_tgl_ganti(tgl_teks))
            self.db.simpan_dompet(self.dompet)
        except (ValueError, sqlite3.Error) as e:
            messagebox.showerror("Error", str(e))
            return
        if dialog is not None:
            dialog.destroy()
        self.cb_periode.set("")  # kembali ke periode berjalan
        self.refresh()

    def reset_data(self):
        if not messagebox.askyesno("Reset Data",
                                   "Semua data dompet dan transaksi akan dihapus permanen.\nLanjutkan?"):
            return
        try:
            self.db.hapus_semua()
        except sqlite3.Error as e:
            messagebox.showerror("Error", str(e))
            return
        Transaksi._total_transaksi = 0
        self.dompet = None
        self.tampil_setup()

    # ---------------- Tampilan ----------------
    def isi_tabel(self, daftar):
        self.tree.delete(*self.tree.get_children())
        # terbaru di atas: urutan masuk dibalik, lalu diurutkan stabil menurut tanggal
        for t in sorted(reversed(daftar), key=lambda x: x.tanggal, reverse=True):
            if isinstance(t, Pemasukan):
                baris = (fmt_tgl(t.tanggal), t.id_transaksi, "Pemasukan", "+" + rupiah(t.nominal),
                         t.sumber_dana, t.keterangan)
                tag = "masuk"
            else:
                baris = (fmt_tgl(t.tanggal), t.id_transaksi, "Pengeluaran", "-" + rupiah(t.nominal),
                         t.kategori, t.keterangan)
                tag = "keluar"
            self.tree.insert("", "end", iid=t.id_transaksi, values=baris, tags=(tag,))

    def refresh(self):
        d = self.dompet
        sekarang = d.periode_saat_ini()

        # filter periode
        self.periode_map = {label_periode(p): p for p in d.daftar_periode()}
        self.periode_map["Semua periode"] = None
        self.cb_periode.config(values=list(self.periode_map.keys()))
        if self.cb_periode.get() not in self.periode_map:
            self.cb_periode.set(label_periode(sekarang))

        # ringkasan periode berjalan
        total_keluar = d.hitung_total_pengeluaran()
        sisa_hari = (sekarang[1] - hari_ini()).days + 1
        self.lbl_saldo.config(text=f"Sisa saldo: {rupiah(d.saldo)}")
        self.lbl_keluar.config(text=f"Pengeluaran periode ini: {rupiah(total_keluar)}")
        self.lbl_batas.config(text=f"Batas bulanan: {rupiah(d.batas_pengeluaran_bulanan)}")
        self.lbl_periode.config(
            text=f"Periode berjalan: {label_periode(sekarang)}  (pergantian bulan tiap tanggal "
                 f"{d.tanggal_ganti_bulan}, sisa {sisa_hari} hari)")
        status = d.cek_status_keuangan()
        self.lbl_status.config(text=status, bg=self.WARNA[status.split(":")[0]])
        batas = d.batas_pengeluaran_bulanan
        self.progress["value"] = min(100, total_keluar / batas * 100) if batas > 0 else 0

        # tabel riwayat sesuai periode terpilih
        riwayat = d.transaksi_periode(self.periode_dipilih())
        self.isi_tabel(riwayat)
        info = f"Riwayat transaksi: {self.cb_periode.get()}"
        self.lbl_hasil.config(text=info if riwayat else info + " (belum ada transaksi)")


if __name__ == "__main__":
    AplikasiKeuangan().mainloop()
