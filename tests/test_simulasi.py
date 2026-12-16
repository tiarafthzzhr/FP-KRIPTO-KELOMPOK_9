import pytest

import ecc_manual as ecc
import tiket
from simulasi import banding_rsa, ecdlp, nonce_berulang


def test_nonce_berulang_membocorkan_kunci():
    h = nonce_berulang.jalankan()
    assert h["kunci_cocok"] and h["nonce_cocok"] and h["palsu_lolos"]


def test_nonce_berbeda_tidak_bisa_dipulihkan():
    d, _ = ecc.buat_kunci(ecc.P256)
    p = tiket.buat_payload("K1", "A", "B", "VIP", "2026-12-18")
    with pytest.raises(ValueError):
        nonce_berulang.pulihkan_kunci(*(nonce_berulang.token_dengan_nonce(p, d, None) for _ in range(2)))


@pytest.mark.parametrize("kurva", ecdlp.KURVA_KECIL, ids=lambda k: k.nama)
def test_kurva_kecil_sah(kurva):
    assert (4 * kurva.a**3 + 27 * kurva.b**2) % kurva.p != 0
    assert ecc.di_kurva(kurva, kurva.G)
    assert ecc.kali(kurva, kurva.n, kurva.G) is ecc.O
    for x in (kurva.p, kurva.n):
        assert all(x % i for i in range(2, int(x**0.5) + 1))  # prima


def test_brute_force_menemukan_k():
    kurva = ecdlp.KURVA_KECIL[1]
    assert ecdlp.cari_k(kurva, ecc.kali(kurva, 777, kurva.G)) == 777


def test_pembanding_rsa_berjalan():
    h = banding_rsa.jalankan(1, 2, 2)
    assert h["rsa_3072"]["tanda_tangan_byte"] == 384
    assert h["ecdsa_p256"]["tanda_tangan_byte"] == 64
