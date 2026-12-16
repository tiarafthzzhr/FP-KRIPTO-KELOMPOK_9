"""ECC manual: cocok dengan slide dan dengan library `cryptography`."""

import pytest
from cryptography.hazmat.primitives.asymmetric import ec

import ecc_manual as ecc
import tiket
from ecc_manual import KURVA_SLIDE as K, O, P256


def test_tabel_kP_sama_dengan_slide():
    tabel = [(2, 4), (5, 9), (8, 8), (10, 9), (3, 5), (7, 2), (7, 9), (3, 6),
             (10, 2), (8, 3), (5, 2), (2, 7), O]
    assert [ecc.kali(K, k, K.G) for k in range(1, 14)] == tabel


def test_contoh_penjumlahan_di_slide():
    assert ecc.tambah(K, (2, 4), (5, 9)) == (8, 8)
    assert ecc.gandakan(K, (2, 4)) == (5, 9)


def test_contoh_ecdh_di_slide():
    kurva = ecc.Kurva("slide mod 5", p=5, a=2, b=1, G=(0, 1), n=7)
    PA, PB = ecc.kali(kurva, 2, kurva.G), ecc.kali(kurva, 3, kurva.G)
    assert (PA, PB) == ((1, 3), (3, 3))
    assert ecc.kali(kurva, 2, PB) == ecc.kali(kurva, 3, PA) == (0, 4)


def test_aksioma_grup():
    titik = [ecc.kali(K, k, K.G) for k in range(13)]
    for P in titik:
        assert ecc.di_kurva(K, P)
        assert ecc.tambah(K, P, O) == ecc.tambah(K, O, P) == P
        assert ecc.tambah(K, P, ecc.negasi(K, P)) is O
        for Q in titik:
            assert ecc.tambah(K, P, Q) == ecc.tambah(K, Q, P)
            for R in titik:
                assert ecc.tambah(K, ecc.tambah(K, P, Q), R) == ecc.tambah(K, P, ecc.tambah(K, Q, R))


def test_titik_dengan_y_nol():
    kurva = ecc.Kurva("y nol", p=11, a=-1, b=0, G=(1, 0), n=2)  # y^2 = x^3 - x
    assert ecc.gandakan(kurva, (1, 0)) is O


def test_kG_sama_dengan_library():
    daftar = [1, 2, 3, P256.n - 1] + [ecc.skalar_acak(P256) for _ in range(20)]
    for d in daftar:
        q = ec.derive_private_key(d, ec.SECP256R1()).public_key().public_numbers()
        assert ecc.kali(P256, d, P256.G) == (q.x, q.y)
    assert ecc.kali(P256, P256.n, P256.G) is O


def test_tanda_tangan_manual_lolos_di_library():
    for i in range(10):
        d, Q = ecc.buat_kunci(P256)
        pesan = f"pesan {i}".encode()
        r, s = ecc.tanda_tangani(P256, d, pesan)
        publik = ec.EllipticCurvePublicNumbers(*Q, ec.SECP256R1()).public_key()
        ttd = r.to_bytes(32, "big") + s.to_bytes(32, "big")
        assert tiket.tanda_tangan_sah(publik, pesan, ttd)
        assert not tiket.tanda_tangan_sah(publik, pesan + b"!", ttd)


def test_tanda_tangan_library_lolos_di_manual():
    for i in range(10):
        privat = tiket.buat_kunci_privat()
        q = privat.public_key().public_numbers()
        pesan = f"pesan {i}".encode()
        ttd = tiket.tanda_tangani(privat, pesan)
        rs = int.from_bytes(ttd[:32], "big"), int.from_bytes(ttd[32:], "big")
        assert ecc.verifikasi(P256, (q.x, q.y), pesan, rs)
        assert not ecc.verifikasi(P256, (q.x, q.y), pesan + b"!", rs)


def test_contoh_ecdsa_mini_di_laporan():
    assert ecc.hash_ke_bilangan(K, b"TIKET-1") == 8
    assert ecc.tanda_tangani(K, 7, b"TIKET-1", k=3) == (8, 4)
    assert ecc.verifikasi(K, (7, 9), b"TIKET-1", (8, 4))


@pytest.mark.parametrize("rs", [(0, 1), (1, 0), (P256.n, 1), (1, P256.n), (-1, 1)])
def test_r_s_di_luar_rentang_ditolak(rs):
    assert not ecc.verifikasi(P256, P256.G, b"x", rs)


def test_kunci_publik_tidak_sah_ditolak():
    d, (x, y) = ecc.buat_kunci(P256)
    rs = ecc.tanda_tangani(P256, d, b"x")
    assert not ecc.verifikasi(P256, (x, y + 1), b"x", rs)
    assert not ecc.verifikasi(P256, O, b"x", rs)
