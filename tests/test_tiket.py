"""Semua skenario pemeriksaan tiket."""

import json
import threading
from datetime import timedelta

import pytest
from conftest import HARI_INI

import serangan
import tiket
from ecc_manual import P256


def tempel(payload, token):
    """Ganti isi tiket, tanda tangan lama dipertahankan."""
    return tiket.bagian_bertanda_tangan(payload) + "." + token.split(".")[2]


def test_tiket_asli_diterima(sistem, token):
    h = sistem.periksa(token, HARI_INI)
    assert h["diterima"] and h["kode"] == "OK"
    assert h["tiket"]["nama"] == "Budi Santoso"


@pytest.mark.parametrize("field, nilai", [
    ("kat", "VIP"), ("nama", "Orang Lain"), ("acara", "Acara Lain"),
    ("tgl", "2026-12-19"), ("id", "0" * 32),
])
def test_data_diubah_ditolak(sistem, token, field, nilai):
    payload = tiket.urai_token(token)[0]
    h = sistem.periksa(tempel({**payload, field: nilai}, token), HARI_INI)
    assert h["kode"] == "TANDA_TANGAN"
    assert h["tiket"] is None  # data palsu tidak ikut ditampilkan


def test_setiap_bit_tanda_tangan_berpengaruh(sistem, token):
    isi, ttd = token.rsplit(".", 1)
    asli = tiket.b64_decode(ttd)
    for i in range(512):
        ubah = bytearray(asli)
        ubah[i // 8] ^= 1 << (i % 8)
        assert sistem.periksa(f"{isi}.{tiket.b64_encode(bytes(ubah))}", HARI_INI)["kode"] == "TANDA_TANGAN"


def test_kunci_pemalsu_mengaku_panitia(sistem, token):
    palsu = tiket.buat_token(tiket.urai_token(token)[0], tiket.buat_kunci_privat())
    assert sistem.periksa(palsu, HARI_INI)["kode"] == "TANDA_TANGAN"


def test_kunci_pemalsu_dengan_id_sendiri(sistem, token):
    pemalsu = tiket.buat_kunci_privat()
    payload = {**tiket.urai_token(token)[0], "kid": tiket.id_kunci(pemalsu.public_key())}
    assert sistem.periksa(tiket.buat_token(payload, pemalsu), HARI_INI)["kode"] == "KUNCI_TIDAK_DIKENAL"


def test_kunci_dicabut(sistem, token):
    kid_lama = tiket.urai_token(token)[0]["kid"]
    sistem.ganti_kunci()
    assert sistem.periksa(token, HARI_INI)["kode"] == "KUNCI_DICABUT"
    with sistem.koneksi() as db:
        assert sistem.baca_pem(db, kid_lama) is None  # kunci privat lama ikut dihapus
    _, baru = sistem.terbitkan("Ani", "Konser", "VIP", HARI_INI.isoformat())
    assert sistem.periksa(baru, HARI_INI)["diterima"]


def test_tiket_kedaluwarsa(sistem, token):
    assert sistem.periksa(token, HARI_INI + timedelta(days=1))["kode"] == "KEDALUWARSA"


def test_tiket_belum_berlaku_tidak_ikut_hangus(sistem, token):
    assert sistem.periksa(token, HARI_INI - timedelta(days=1))["kode"] == "BELUM_BERLAKU"
    assert sistem.periksa(token, HARI_INI)["diterima"]


def test_tiket_dipakai_dua_kali(sistem, token):
    assert sistem.periksa(token, HARI_INI)["diterima"]
    assert sistem.periksa(token, HARI_INI)["kode"] == "SUDAH_DIPAKAI"


def test_dua_puluh_scan_bersamaan_hanya_satu_diterima(sistem, token):
    mulai, hasil = threading.Barrier(20), []

    def scan():
        mulai.wait()
        hasil.append(sistem.periksa(token, HARI_INI)["kode"])

    utas = [threading.Thread(target=scan) for _ in range(20)]
    [u.start() for u in utas]
    [u.join() for u in utas]
    assert sorted(hasil) == ["OK"] + ["SUDAH_DIPAKAI"] * 19


def test_malleability_tidak_memberi_tiket_kedua(sistem, token):
    """(r, n-s) juga sah secara matematis, tetapi ID tiketnya tetap sama."""
    isi, ttd = token.rsplit(".", 1)
    ttd = tiket.b64_decode(ttd)
    s = int.from_bytes(ttd[32:], "big")
    kembaran = f"{isi}.{tiket.b64_encode(ttd[:32] + (P256.n - s).to_bytes(32, 'big'))}"
    assert kembaran != token
    assert sistem.periksa(kembaran, HARI_INI)["diterima"]
    assert sistem.periksa(token, HARI_INI)["kode"] == "SUDAH_DIPAKAI"


def test_urutan_pemeriksaan(sistem, token):
    besok = HARI_INI + timedelta(days=1)
    sistem.periksa(token, HARI_INI)
    assert sistem.periksa(token, besok)["kode"] == "KEDALUWARSA"     # tanggal sebelum pemakaian
    ubahan = tempel({**tiket.urai_token(token)[0], "kat": "VIP"}, token)
    assert sistem.periksa(ubahan, besok)["kode"] == "TANDA_TANGAN"   # tanda tangan sebelum tanggal
    sistem.ganti_kunci()
    assert sistem.periksa(ubahan, besok)["kode"] == "KUNCI_DICABUT"  # kunci sebelum tanda tangan


def test_token_rusak(sistem, token):
    awal, isi, ttd = token.split(".")
    payload = tiket.urai_token(token)[0]
    b64 = lambda teks: tiket.b64_encode(teks.encode())  # noqa: E731
    rusak = [
        None, 123, "", "halo", "https://example.com", "TK1..", token[:-1], token + "A", token + "=",
        token + ".x", f"TK2.{isi}.{ttd}", f"{awal}.{isi}", f"{awal}.{isi}!.{ttd}", f"{awal}.{isi}.{ttd[:-4]}",
        token.replace("TK1", "ＴＫ1"), "A" * 5000,
        f"TK1.{b64('bukan json')}.{ttd}", f"TK1.{b64('[]')}.{ttd}", f"TK1.{b64('{}')}.{ttd}",
        f"TK1.{b64('[' * 1000)}.{ttd}", f"TK1.{tiket.b64_encode(bytes([255, 254]))}.{ttd}",
    ]
    for ubah in [{"v": 2}, {"v": True}, {"kat": "VVIP"}, {"tgl": "18-12-2026"}, {"tgl": "2026-02-30"},
                 {"nama": ""}, {"nama": 5}, {"id": "xyz"}, {"tambahan": 1}, {"kid": "K\x00"}]:
        rusak.append(tempel({**payload, **ubah}, token))
    # Penyerang bisa menulis escape JSON \ud800 (bukan karakter sah) langsung di isi token.
    surogat = json.dumps({**payload, "nama": "\ud800"}, separators=(",", ":"))
    rusak.append(f"TK1.{b64(surogat)}.{ttd}")
    for t in rusak:
        assert sistem.periksa(t, HARI_INI)["kode"] == "FORMAT", t
    assert sistem.periksa(token, HARI_INI)["diterima"]


def test_nama_dengan_huruf_khusus(sistem):
    _, t = sistem.terbitkan("  Zoë 'Nur' <b>山田</b> ", "Acara & Musik", "VIP", HARI_INI.isoformat())
    assert sistem.periksa(t, HARI_INI)["tiket"]["nama"] == "Zoë 'Nur' <b>山田</b>"


def test_simulasi_web_tidak_mengubah_data(sistem):
    harapan = {
        "ubah": ["OK", "TANDA_TANGAN"],
        "pemalsu": ["OK", "TANDA_TANGAN", "KUNCI_TIDAK_DIKENAL"],
        "ulang": ["OK", "SUDAH_DIPAKAI"],
    }
    for jenis, kode in harapan.items():
        h = serangan.jalankan(sistem, jenis, HARI_INI)
        assert [x["hasil"]["kode"] for x in h["langkah"]] == kode
    with sistem.koneksi() as db:
        assert db.execute("SELECT * FROM pemakaian").fetchall() == []
