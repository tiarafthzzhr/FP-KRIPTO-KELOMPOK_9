"""Koneksi database: SQLite di laptop, Postgres di Vercel.

Perintah SQL ditulis sekali dengan tanda tanya (?) dan dipakai untuk keduanya.
"""

import sqlite3
from contextlib import contextmanager

SKEMA = """
CREATE TABLE IF NOT EXISTS kunci (          -- daftar kunci publik tepercaya
    kid          TEXT PRIMARY KEY,
    publik_pem   TEXT NOT NULL,
    dibuat_pada  TEXT NOT NULL,
    dicabut_pada TEXT
);
CREATE TABLE IF NOT EXISTS kunci_privat (   -- hanya dipakai saat online, isinya terenkripsi
    kid TEXT PRIMARY KEY,
    pem TEXT NOT NULL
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
CREATE TABLE IF NOT EXISTS salah_pin (      -- pembatas percobaan login
    ip       TEXT PRIMARY KEY,
    jumlah   INTEGER NOT NULL,
    terakhir BIGINT NOT NULL
);
"""


class SQLite:
    """Tiap perintah langsung tersimpan, kecuali di antara mulai() dan COMMIT."""

    def __init__(self, berkas):
        self.db = sqlite3.connect(berkas, timeout=10, isolation_level=None)
        self.db.row_factory = sqlite3.Row

    def execute(self, sql, data=()):
        return self.db.execute(sql, data)

    def mulai(self):
        self.db.execute("BEGIN IMMEDIATE")

    def buat_tabel(self):
        self.db.executescript(SKEMA)


class Postgres:
    def __init__(self, url):
        import psycopg  # hanya dibutuhkan saat online
        from psycopg.rows import dict_row

        # prepare_threshold=None: aman untuk koneksi lewat pooler.
        self.db = psycopg.connect(
            url, autocommit=True, row_factory=dict_row, prepare_threshold=None, connect_timeout=10
        )

    def execute(self, sql, data=()):
        return self.db.execute(sql.replace("?", "%s"), data)

    def mulai(self):
        self.db.execute("BEGIN")
        # Antre jika ada transaksi lain, sama seperti BEGIN IMMEDIATE di SQLite.
        self.db.execute("SELECT pg_advisory_xact_lock(20261218)")

    def buat_tabel(self):
        self.mulai()
        self.db.execute(SKEMA)
        self.db.execute("COMMIT")


@contextmanager
def buka(kelas, alamat):
    koneksi = kelas(alamat)
    try:
        yield koneksi
    finally:
        koneksi.db.close()  # transaksi yang belum COMMIT otomatis dibatalkan
