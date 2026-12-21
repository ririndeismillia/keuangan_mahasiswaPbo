"""Sistem Manajemen Keuangan Bulanan Mahasiswa - versi GUI (Tkinter)"""
import tkinter as tk
from tkinter import ttk, messagebox
from abc import ABC, abstractmethod

KATEGORI = ["Makan", "Kos", "Kuota", "Hiburan"]
SUMBER_DANA = ["Orang Tua", "Beasiswa", "Freelance"]


# =====================================================================
#  MODEL (OOP): Abstraction, Encapsulation, Inheritance, Polymorphism
# =====================================================================
class IKontrolAnggaran(ABC):
    @abstractmethod
    def cek_status_keuangan(self) -> str:
        pass


class Transaksi(ABC):
    _total_transaksi = 0

    def __init__(self, id_transaksi: str, nominal: float, keterangan: str):
        self.__id_transaksi = id_transaksi
        self.__nominal = 0.0
        self.nominal = nominal  # lewat setter (validasi)
        self.__keterangan = keterangan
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

    @classmethod
    def total_transaksi(cls) -> int:
        return cls._total_transaksi

    @classmethod
    def buat_id_baru(cls) -> str:
        return f"TRX-{cls._total_transaksi + 1}"

    @abstractmethod
    def hitung_dampak_saldo(self) -> float:
        pass

    @abstractmethod
    def get_info(self) -> str:
        pass


class Pemasukan(Transaksi):
    def __init__(self, id_transaksi, nominal, keterangan, sumber_dana):
        super().__init__(id_transaksi, nominal, keterangan)
        self.__sumber_dana = sumber_dana

    @property
    def sumber_dana(self) -> str:
        return self.__sumber_dana

    def hitung_dampak_saldo(self) -> float:
        return self.nominal

    def get_info(self) -> str:
        return (f"[{self.id_transaksi}] PEMASUKAN | +Rp{self.nominal:,.0f} | "
                f"Sumber: {self.__sumber_dana} | {self.keterangan}")


class Pengeluaran(Transaksi):
    def __init__(self, id_transaksi, nominal, keterangan, kategori):
        super().__init__(id_transaksi, nominal, keterangan)
        self.__kategori = kategori

    @property
    def kategori(self) -> str:
        return self.__kategori

    def hitung_dampak_saldo(self) -> float:
        return -self.nominal

    def get_info(self) -> str:
        return (f"[{self.id_transaksi}] PENGELUARAN | -Rp{self.nominal:,.0f} | "
                f"Kategori: {self.__kategori} | {self.keterangan}")


class Dompet(IKontrolAnggaran):
    def __init__(self, nama_mahasiswa: str, batas_pengeluaran_bulanan: float):
        if not nama_mahasiswa:
            raise ValueError("Nama mahasiswa tidak boleh kosong!")
        if batas_pengeluaran_bulanan < 0:
            raise ValueError("Batas pengeluaran tidak boleh negatif!")
        self.__nama = nama_mahasiswa
        self.__saldo = 0.0
        self.__batas = batas_pengeluaran_bulanan
        self.__daftar_transaksi: list[Transaksi] = []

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
    def daftar_transaksi(self) -> list:
        return list(self.__daftar_transaksi)  # salinan, tidak bisa diubah dari luar

    def tambah_transaksi(self, t: Transaksi):
        dampak = t.hitung_dampak_saldo()  # polymorphism
        if self.__saldo + dampak < 0:
            sisa = f"{self.__saldo:,.0f}".replace(",", ".")
            raise RuntimeError(f"Saldo tidak mencukupi! Sisa saldo: Rp{sisa}")
        self.__daftar_transaksi.append(t)
        self.__saldo += dampak

    def hitung_total_pengeluaran(self) -> float:
        return sum(t.nominal for t in self.__daftar_transaksi if isinstance(t, Pengeluaran))

    def cek_status_keuangan(self) -> str:
        total = self.hitung_total_pengeluaran()
        if total > self.__batas:
            return "BAHAYA: Pengeluaran sudah MELEBIHI batas bulanan!"
        if self.__batas > 0 and total >= 0.8 * self.__batas:
            return "PERINGATAN: Pengeluaran sudah mencapai 80% atau lebih dari batas bulanan!"
        return "AMAN: Pengeluaran masih terkendali."

    # Pengganti overloading: perilaku dibedakan dari tipe argumen
    def cari_transaksi(self, kriteria) -> list:
        if isinstance(kriteria, str):
            return [t for t in self.__daftar_transaksi
                    if isinstance(t, Pengeluaran) and t.kategori.lower() == kriteria.lower()]
        if isinstance(kriteria, (int, float)):
            return [t for t in self.__daftar_transaksi if t.nominal >= kriteria]
        raise TypeError("Kriteria harus berupa kategori (str) atau nominal (angka)")


# =====================================================================
#  GUI (Tkinter)
# =====================================================================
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


class AplikasiKeuangan(tk.Tk):
    WARNA = {"AMAN": "#2e7d32", "PERINGATAN": "#ef6c00", "BAHAYA": "#c62828"}

    def __init__(self):
        super().__init__()
        self.title("Manajemen Keuangan Bulanan Mahasiswa")
        self.geometry("900x620")
        self.minsize(820, 560)
        self.dompet = None
        self.frame_aktif = None
        ttk.Style(self).theme_use("clam")
        self.tampil_setup()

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
        ttk.Button(box, text="Mulai", command=self.buat_dompet).grid(row=3, column=0, columnspan=2, pady=(15, 0), sticky="ew")
        self.e_nama.focus()
        self.bind("<Return>", lambda e: self.buat_dompet() if self.dompet is None else None)
        self.ganti_frame(f)

    def buat_dompet(self):
        try:
            self.dompet = Dompet(self.e_nama.get().strip(), parse_nominal(self.e_batas.get()))
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return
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
        self.lbl_status = tk.Label(atas, font=("Segoe UI", 10, "bold"), fg="white", anchor="w", padx=8, pady=4)
        self.lbl_status.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.progress = ttk.Progressbar(atas, maximum=100)
        self.progress.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(8, 0))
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

        cari = ttk.LabelFrame(kanan, text=" Cari Transaksi ", padding=8)
        cari.pack(fill="x")
        self.cb_mode = ttk.Combobox(cari, values=["Kategori pengeluaran", "Nominal minimal"],
                                    state="readonly", width=20)
        self.cb_mode.current(0)
        self.cb_mode.grid(row=0, column=0, padx=(0, 6))
        self.cb_mode.bind("<<ComboboxSelected>>", self.ganti_mode_cari)
        self.cb_nilai = ttk.Combobox(cari, values=KATEGORI, state="readonly", width=18)
        self.cb_nilai.current(0)
        self.cb_nilai.grid(row=0, column=1, padx=(0, 6))
        ttk.Button(cari, text="Cari", command=self.cari).grid(row=0, column=2, padx=(0, 6))
        ttk.Button(cari, text="Tampilkan Semua", command=self.refresh).grid(row=0, column=3)

        self.lbl_hasil = ttk.Label(kanan, text="Riwayat transaksi", font=("Segoe UI", 10, "bold"))
        self.lbl_hasil.pack(anchor="w", pady=(10, 3))

        kolom = ("id", "jenis", "nominal", "detail", "ket")
        tabel = ttk.Frame(kanan)
        tabel.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tabel, columns=kolom, show="headings")
        for k, judul, lebar in [("id", "ID", 60), ("jenis", "Jenis", 85), ("nominal", "Nominal", 110),
                                ("detail", "Kategori/Sumber", 115), ("ket", "Keterangan", 160)]:
            self.tree.heading(k, text=judul)
            self.tree.column(k, width=lebar, anchor="e" if k == "nominal" else "w")
        sb = ttk.Scrollbar(tabel, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("masuk", foreground="#2e7d32")
        self.tree.tag_configure("keluar", foreground="#c62828")

        self.ganti_frame(f)
        self.refresh()

    def buat_tab_pemasukan(self, parent):
        t = ttk.Frame(parent, padding=15)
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
            nominal = parse_nominal(self.in_nominal.get())
            t = Pemasukan(Transaksi.buat_id_baru(), nominal, self.in_ket.get().strip(), self.in_sumber.get())
            self.dompet.tambah_transaksi(t)
        except (ValueError, RuntimeError) as e:
            messagebox.showerror("Error", str(e))
            return
        self.in_nominal.delete(0, "end")
        self.in_ket.delete(0, "end")
        self.refresh()

    def simpan_pengeluaran(self):
        try:
            nominal = parse_nominal(self.out_nominal.get())
            t = Pengeluaran(Transaksi.buat_id_baru(), nominal, self.out_ket.get().strip(), self.out_kat.get())
            self.dompet.tambah_transaksi(t)
        except (ValueError, RuntimeError) as e:
            messagebox.showerror("Error", str(e))
            return
        self.out_nominal.delete(0, "end")
        self.out_ket.delete(0, "end")
        self.refresh()
        # use case include: cek status & peringatan batas anggaran
        status = self.dompet.cek_status_keuangan()
        if not status.startswith("AMAN"):
            messagebox.showwarning("Peringatan Anggaran", status)

    def ganti_mode_cari(self, _=None):
        if self.cb_mode.current() == 0:
            self.cb_nilai.config(values=KATEGORI, state="readonly")
            self.cb_nilai.current(0)
        else:
            self.cb_nilai.config(values=[], state="normal")
            self.cb_nilai.set("")

    def cari(self):
        try:
            if self.cb_mode.current() == 0:
                hasil = self.dompet.cari_transaksi(self.cb_nilai.get())
                judul = f"Hasil pencarian kategori: {self.cb_nilai.get()}"
            else:
                minimal = parse_nominal(self.cb_nilai.get())
                hasil = self.dompet.cari_transaksi(minimal)
                judul = f"Transaksi dengan nominal >= {rupiah(minimal)}"
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return
        self.isi_tabel(hasil)
        self.lbl_hasil.config(text=f"{judul} ({len(hasil)} ditemukan)")
        if not hasil:
            messagebox.showinfo("Pencarian", "Transaksi tidak ditemukan.")

    # ---------------- Tampilan ----------------
    def isi_tabel(self, daftar):
        self.tree.delete(*self.tree.get_children())
        for t in daftar:
            if isinstance(t, Pemasukan):
                baris = (t.id_transaksi, "Pemasukan", "+" + rupiah(t.nominal), t.sumber_dana, t.keterangan)
                tag = "masuk"
            else:
                baris = (t.id_transaksi, "Pengeluaran", "-" + rupiah(t.nominal), t.kategori, t.keterangan)
                tag = "keluar"
            self.tree.insert("", "end", values=baris, tags=(tag,))

    def refresh(self):
        d = self.dompet
        self.lbl_saldo.config(text=f"Sisa saldo: {rupiah(d.saldo)}")
        self.lbl_keluar.config(text=f"Total pengeluaran: {rupiah(d.hitung_total_pengeluaran())}")
        self.lbl_batas.config(text=f"Batas bulanan: {rupiah(d.batas_pengeluaran_bulanan)}")
        status = d.cek_status_keuangan()
        self.lbl_status.config(text=status, bg=self.WARNA[status.split(":")[0]])
        batas = d.batas_pengeluaran_bulanan
        self.progress["value"] = min(100, d.hitung_total_pengeluaran() / batas * 100) if batas > 0 else 0
        self.isi_tabel(d.daftar_transaksi)
        riwayat = d.daftar_transaksi
        self.lbl_hasil.config(text="Riwayat transaksi" if riwayat else "Riwayat transaksi (belum ada transaksi)")


if __name__ == "__main__":
    AplikasiKeuangan().mainloop()