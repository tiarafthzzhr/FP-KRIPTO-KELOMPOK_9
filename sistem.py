"""Penyimpanan (SQLite + file kunci) dan pemeriksaan tiket di pintu masuk."""

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

from cryptography.hazmat.primitives import serialization

import tiket

SKEMA = """
CREATE TABLE IF NOT EXISTS kunci (          -- daftar kunci publik tepercaya
    kid          TEXT PRIMARY KEY,
    publik_pem   TEXT NOT NULL,
    dibuat_pada  TEXT NOT NULL,
    dicabut_pada TEXT
);
CREATE TABLE IF NOT EXISTS tiket (          -- arsip tiket yang dibuat panitia
    id          TEXT PRIMARY KEY,
    nama        TEXT NOT NULL,
    acara       TEXT NOT NULL,
    kategori    TEXT NOT NULL,
    tanggal     TEXT NOT NULL,
    kid         TEXT NOT NULL REFERENCES kunci(kid),
    token       TEXT NOT NULL,
    dibuat_pada TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pemakaian (      -- PRIMARY KEY membuat penandaan atomik
    id_tiket     TEXT PRIMARY KEY,
    dipakai_pada TEXT NOT NULL
);
"""


def sekarang():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Sistem:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder_kunci = self.folder / "kunci_privat"
        self.folder_kunci.mkdir(parents=True, exist_ok=True)
        with self.koneksi() as db:
            db.executescript(SKEMA)
            belum_ada_kunci = self.kunci_aktif(db) is None
        if belum_ada_kunci:
            self.ganti_kunci()

    @contextmanager
    def koneksi(self):
        # isolation_level=None: tiap perintah langsung tersimpan, kecuali BEGIN.
        db = sqlite3.connect(self.folder / "tiket.db", timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            yield db
        finally:
            db.close()  # transaksi yang belum COMMIT otomatis dibatalkan

    # ---------------------------------------------------------------- kunci

    def kunci_aktif(self, db):
        return db.execute("SELECT * FROM kunci WHERE dicabut_pada IS NULL").fetchone()

    def kunci_privat_aktif(self, db):
        kid = self.kunci_aktif(db)["kid"]
        pem = (self.folder_kunci / f"{kid}.pem").read_bytes()
        return kid, serialization.load_pem_private_key(pem, password=None)

    def ganti_kunci(self):
        """Cabut kunci aktif dan buat kunci baru. Tiket dari kunci lama jadi ditolak."""
        privat = tiket.buat_kunci_privat()
        publik = privat.public_key()
        kid = tiket.id_kunci(publik)
        (self.folder_kunci / f"{kid}.pem").write_bytes(
            privat.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        with self.koneksi() as db:
            db.execute("BEGIN IMMEDIATE")
            lama = self.kunci_aktif(db)
            db.execute("UPDATE kunci SET dicabut_pada = ? WHERE dicabut_pada IS NULL", (sekarang(),))
            db.execute(
                "INSERT INTO kunci VALUES (?, ?, ?, NULL)",
                (kid, tiket.kunci_publik_pem(publik), sekarang()),
            )
            db.execute("COMMIT")
        if lama:  # kunci privat yang dicabut tidak diperlukan lagi
            (self.folder_kunci / f"{lama['kid']}.pem").unlink(missing_ok=True)
        return kid

    def daftar_kunci(self):
        with self.koneksi() as db:
            return db.execute("SELECT * FROM kunci ORDER BY rowid DESC").fetchall()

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
            return db.execute(sql + " ORDER BY t.rowid DESC").fetchall()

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
        hari_ini = (hari_ini or date.today()).isoformat()  # format ISO bisa dibandingkan
        if payload["tgl"] < hari_ini:
            return hasil("KEDALUWARSA", f"Tiket kedaluwarsa. Acaranya tanggal {payload['tgl']}.", payload)
        if payload["tgl"] > hari_ini:
            return hasil("BELUM_BERLAKU", f"Belum waktunya. Acaranya tanggal {payload['tgl']}.", payload)

        # 5. Sudah dipakai? Satu perintah INSERT ini memeriksa sekaligus menandai.
        #    Dua scan bersamaan: PRIMARY KEY memastikan hanya satu yang berhasil.
        baris = db.execute(
            "INSERT OR IGNORE INTO pemakaian VALUES (?, ?)", (payload["id"], sekarang())
        ).rowcount
        if baris == 0:
            waktu = db.execute(
                "SELECT dipakai_pada FROM pemakaian WHERE id_tiket = ?", (payload["id"],)
            ).fetchone()[0]
            return hasil("SUDAH_DIPAKAI", f"Tiket sudah dipakai pada {waktu}.", payload)
        return hasil("OK", "Tiket asli dan belum pernah dipakai.", payload)


def hasil(kode, alasan, payload=None):
    """`payload` hanya diisi jika tanda tangannya sudah terbukti sah."""
    return {"diterima": kode == "OK", "kode": kode, "alasan": alasan, "tiket": payload}
