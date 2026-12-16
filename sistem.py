"""Penyimpanan kunci dan tiket, serta pemeriksaan tiket di pintu masuk."""

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization

import basisdata
import tiket

WIB = timezone(timedelta(hours=7))  # server Vercel memakai UTC, jadi zona waktu ditetapkan


def sekarang():
    return datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S")


def tanggal_hari_ini():
    return datetime.now(WIB).date()


class Sistem:
    """Tanpa `url_db`: SQLite dan file PEM di `folder` (laptop).

    Dengan `url_db`: Postgres. Kunci privat disimpan di database dalam keadaan
    terenkripsi dengan `sandi_kunci`, yang berada di luar database.
    """

    def __init__(self, folder=None, url_db=None, sandi_kunci=None):
        self.sandi_kunci = sandi_kunci.encode() if url_db else None
        if url_db:
            self.koneksi = lambda: basisdata.buka(basisdata.Postgres, url_db)
        else:
            self.folder_kunci = Path(folder) / "kunci_privat"
            self.folder_kunci.mkdir(parents=True, exist_ok=True)
            self.koneksi = lambda: basisdata.buka(basisdata.SQLite, Path(folder) / "tiket.db")
        with self.koneksi() as db:
            db.buat_tabel()
        self.ganti_kunci(hanya_jika_kosong=True)

    # ---------------------------------------------------------------- kunci

    def kunci_aktif(self, db):
        return db.execute("SELECT * FROM kunci WHERE dicabut_pada IS NULL").fetchone()

    def baca_pem(self, db, kid):
        if self.sandi_kunci:
            baris = db.execute("SELECT pem FROM kunci_privat WHERE kid = ?", (kid,)).fetchone()
            return baris and baris["pem"].encode()
        berkas = self.folder_kunci / f"{kid}.pem"
        return berkas.read_bytes() if berkas.exists() else None

    def simpan_pem(self, db, kid, privat):
        enkripsi = (
            serialization.BestAvailableEncryption(self.sandi_kunci)
            if self.sandi_kunci else serialization.NoEncryption()
        )
        pem = privat.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, enkripsi
        )
        if self.sandi_kunci:
            db.execute("INSERT INTO kunci_privat VALUES (?, ?)", (kid, pem.decode()))
        else:
            (self.folder_kunci / f"{kid}.pem").write_bytes(pem)

    def hapus_pem(self, db, kid):
        if self.sandi_kunci:
            db.execute("DELETE FROM kunci_privat WHERE kid = ?", (kid,))
        else:
            (self.folder_kunci / f"{kid}.pem").unlink(missing_ok=True)

    def kunci_privat_aktif(self, db):
        kid = self.kunci_aktif(db)["kid"]
        return kid, serialization.load_pem_private_key(self.baca_pem(db, kid), self.sandi_kunci)

    def ganti_kunci(self, hanya_jika_kosong=False):
        """Cabut kunci aktif dan buat kunci baru. Tiket dari kunci lama jadi ditolak."""
        privat = tiket.buat_kunci_privat()
        publik = privat.public_key()
        kid = tiket.id_kunci(publik)
        with self.koneksi() as db:
            db.mulai()
            lama = self.kunci_aktif(db)
            if lama and hanya_jika_kosong:
                return lama["kid"]
            self.simpan_pem(db, kid, privat)
            db.execute("UPDATE kunci SET dicabut_pada = ? WHERE dicabut_pada IS NULL", (sekarang(),))
            db.execute(
                "INSERT INTO kunci VALUES (?, ?, ?, NULL)",
                (kid, tiket.kunci_publik_pem(publik), sekarang()),
            )
            if lama and self.sandi_kunci:
                self.hapus_pem(db, lama["kid"])
            db.execute("COMMIT")
            if lama and not self.sandi_kunci:  # file dihapus setelah database pasti tersimpan
                self.hapus_pem(db, lama["kid"])
        return kid

    # ---------------------------------------------------------------- login

    def login_diblokir(self, ip, maks, lama_blokir):
        with self.koneksi() as db:
            return db.execute(
                "SELECT 1 AS ada FROM salah_pin WHERE ip = ? AND jumlah >= ? AND terakhir > ?",
                (ip, maks, int(time.time()) - lama_blokir),
            ).fetchone() is not None

    def catat_pin_salah(self, ip, lama_blokir):
        kini = int(time.time())
        with self.koneksi() as db:
            db.execute(
                """INSERT INTO salah_pin VALUES (?, 1, ?) ON CONFLICT (ip) DO UPDATE SET
                   jumlah = CASE WHEN salah_pin.terakhir > ? THEN salah_pin.jumlah + 1 ELSE 1 END,
                   terakhir = excluded.terakhir""",
                (ip, kini, kini - lama_blokir),
            )

    def hapus_pin_salah(self, ip):
        with self.koneksi() as db:
            db.execute("DELETE FROM salah_pin WHERE ip = ?", (ip,))

    # --------------------------------------------------------------- daftar

    def daftar_kunci(self):
        with self.koneksi() as db:
            return db.execute(
                "SELECT * FROM kunci ORDER BY dibuat_pada DESC, dicabut_pada IS NULL DESC"
            ).fetchall()

    # ---------------------------------------------------------------- tiket

    def terbitkan(self, nama, acara, kategori, tanggal):
        with self.koneksi() as db:
            kid, privat = self.kunci_privat_aktif(db)
            p = tiket.buat_payload(kid, nama, acara, kategori, tanggal)
            token = tiket.buat_token(p, privat)
            db.execute(
                "INSERT INTO tiket VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (p["id"], p["nama"], p["acara"], p["kat"], p["tgl"], kid, token, sekarang()),
            )
        return p["id"], token

    def daftar_tiket(self, id_tiket=None):
        sql = """SELECT t.*, p.dipakai_pada, k.dicabut_pada FROM tiket t
                 JOIN kunci k ON k.kid = t.kid
                 LEFT JOIN pemakaian p ON p.id_tiket = t.id"""
        with self.koneksi() as db:
            if id_tiket is not None:
                return db.execute(sql + " WHERE t.id = ?", (id_tiket,)).fetchone()
            return db.execute(sql + " ORDER BY t.dibuat_pada DESC").fetchall()

    # ---------------------------------------------------------- pemeriksaan

    def periksa(self, token, hari_ini=None, db=None):
        """Periksa tiket. Jika diterima, tiket langsung ditandai sudah dipakai.

        Urutan: format, kunci, tanda tangan, tanggal acara, sudah dipakai.
        """
        if db is None:
            with self.koneksi() as db:
                return self.periksa(token, hari_ini, db)

        # 1. Format
        try:
            payload, pesan, tanda_tangan = tiket.urai_token(token)
        except tiket.FormatSalah as e:
            return hasil("FORMAT", f"Format tiket salah: {e}.")

        # 2. Kunci publik diambil dari daftar tepercaya, bukan dari QR
        kunci = db.execute("SELECT * FROM kunci WHERE kid = ?", (payload["kid"],)).fetchone()
        if kunci is None:
            return hasil("KUNCI_TIDAK_DIKENAL", "Kunci penanda tangan tidak dikenal sistem.")
        if kunci["dicabut_pada"]:
            return hasil("KUNCI_DICABUT", "Kunci penanda tangan tiket ini sudah dicabut.")

        # 3. Tanda tangan ECDSA
        publik = serialization.load_pem_public_key(kunci["publik_pem"].encode())
        if not tiket.tanda_tangan_sah(publik, pesan, tanda_tangan):
            return hasil("TANDA_TANGAN", "Tanda tangan tidak sah. Tiket palsu atau datanya diubah.")

        # Mulai di sini isi tiket terbukti dibuat oleh panitia.
        # 4. Tanggal acara
        hari_ini = (hari_ini or tanggal_hari_ini()).isoformat()  # format ISO bisa dibandingkan
        if payload["tgl"] < hari_ini:
            return hasil("KEDALUWARSA", f"Tiket kedaluwarsa. Acaranya tanggal {payload['tgl']}.", payload)
        if payload["tgl"] > hari_ini:
            return hasil("BELUM_BERLAKU", f"Belum waktunya. Acaranya tanggal {payload['tgl']}.", payload)

        # 5. Sudah dipakai? Satu perintah INSERT ini memeriksa sekaligus menandai.
        #    Dua scan bersamaan: PRIMARY KEY memastikan hanya satu yang berhasil.
        baris = db.execute(
            "INSERT INTO pemakaian VALUES (?, ?) ON CONFLICT DO NOTHING", (payload["id"], sekarang())
        ).rowcount
        if baris == 0:
            waktu = db.execute(
                "SELECT dipakai_pada FROM pemakaian WHERE id_tiket = ?", (payload["id"],)
            ).fetchone()["dipakai_pada"]
            return hasil("SUDAH_DIPAKAI", f"Tiket sudah dipakai pada {waktu}.", payload)
        return hasil("OK", "Tiket asli dan belum pernah dipakai.", payload)


def hasil(kode, alasan, payload=None):
    """`payload` hanya diisi jika tanda tangannya sudah terbukti sah."""
    return {"diterima": kode == "OK", "kode": kode, "alasan": alasan, "tiket": payload}
