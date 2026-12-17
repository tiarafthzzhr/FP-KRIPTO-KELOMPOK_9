"""Perbandingan ECDSA P-256 dan RSA-3072 (PKCS#1 v1.5), keduanya dengan SHA-256.

Angka yang dilaporkan adalah median. Jalankan: python -m simulasi.banding_rsa
"""

import platform
import statistics
import time

import cryptography
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa

import tiket
from simulasi import simpan

PESAN = tiket.bagian_bertanda_tangan(
    tiket.buat_payload("K00000000", "Nama Peserta", "Konser Kampus", "Reguler", "2026-12-18")
).encode()


def median_ms(fungsi, ulangan):
    waktu = []
    for _ in range(ulangan):
        mulai = time.perf_counter_ns()
        fungsi()
        waktu.append(time.perf_counter_ns() - mulai)
    return statistics.median(waktu) / 1e6


def ukur(buat, argumen, ulang_kunci, ulang_operasi):
    privat = buat()
    publik = privat.public_key()
    ttd = privat.sign(PESAN, *argumen)
    return {
        "buat_kunci_ms": median_ms(buat, ulang_kunci),
        "sign_ms": median_ms(lambda: privat.sign(PESAN, *argumen), ulang_operasi),
        "verify_ms": median_ms(lambda: publik.verify(ttd, PESAN, *argumen), ulang_operasi),
        "kunci_publik_byte": len(publik.public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)),
        "kunci_privat_byte": len(privat.private_bytes(
            serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())),
    }, ttd


def jalankan(ulang_rsa=30, ulang_ec=1000, ulang_operasi=1000):
    ecdsa, _ = ukur(tiket.buat_kunci_privat, (ec.ECDSA(hashes.SHA256()),), ulang_ec, ulang_operasi)
    ecdsa["tanda_tangan_byte"] = 64  # r||s, format yang dipakai di tiket
    rsa3072, ttd = ukur(
        lambda: rsa.generate_private_key(65537, 3072), (padding.PKCS1v15(), hashes.SHA256()),
        ulang_rsa, ulang_operasi)
    rsa3072["tanda_tangan_byte"] = len(ttd)
    return {
        "ecdsa_p256": ecdsa, "rsa_3072": rsa3072,
        "ulangan": {"kunci_ecdsa": ulang_ec, "kunci_rsa": ulang_rsa, "sign_verify": ulang_operasi},
        "lingkungan": {"cpu": platform.processor(), "os": platform.platform(),
                       "python": platform.python_version(), "cryptography": cryptography.__version__},
    }


if __name__ == "__main__":
    h = jalankan()
    e, r = h["ecdsa_p256"], h["rsa_3072"]
    print(f"{'':<28}{'ECDSA P-256':>14}{'RSA-3072':>14}  lebih unggul")
    for kunci, nama in [
        ("buat_kunci_ms", "Buat kunci (ms)"), ("sign_ms", "Sign (ms)"), ("verify_ms", "Verify (ms)"),
        ("kunci_publik_byte", "Kunci publik DER (byte)"), ("kunci_privat_byte", "Kunci privat DER (byte)"),
        ("tanda_tangan_byte", "Tanda tangan (byte)"),
    ]:
        format_angka = ".4f" if kunci.endswith("ms") else "d"
        unggul, rasio = ("ECDSA", r[kunci] / e[kunci]) if e[kunci] < r[kunci] else ("RSA", e[kunci] / r[kunci])
        print(f"{nama:<28}{e[kunci]:>14{format_angka}}{r[kunci]:>14{format_angka}}  {unggul} ({rasio:.1f}x)")
    simpan("banding_rsa", h)
