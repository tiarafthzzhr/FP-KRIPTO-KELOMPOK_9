"""Nonce ECDSA dipakai dua kali: kunci privat bisa dihitung dari dua tiket.

    s1 = k^-1 (z1 + r d)  dan  s2 = k^-1 (z2 + r d)   (mod n)
    s1 - s2 = k^-1 (z1 - z2)   =>   k = (z1 - z2) / (s1 - s2)
    d = (s1 k - z1) / r

Jalankan: python -m simulasi.nonce_berulang
"""

from datetime import date

from cryptography.hazmat.primitives.asymmetric import ec

import ecc_manual as ecc
import tiket
from simulasi import simpan

n = ecc.P256.n


def token_dengan_nonce(payload, d, k):
    """Penerbit yang ceroboh: menandatangani dengan nonce yang ditentukan."""
    isi = tiket.bagian_bertanda_tangan(payload)
    r, s = ecc.tanda_tangani(ecc.P256, d, isi.encode(), k)
    return f"{isi}.{tiket.b64_encode(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"


def pulihkan_kunci(token1, token2):
    """Hanya memakai isi dua QR. Kembalikan (d, k)."""
    data = []
    for token in (token1, token2):
        _, pesan, ttd = tiket.urai_token(token)
        z = ecc.hash_ke_bilangan(ecc.P256, pesan)
        data.append((z, int.from_bytes(ttd[:32], "big"), int.from_bytes(ttd[32:], "big")))
    (z1, r1, s1), (z2, r2, s2) = data
    if r1 != r2:
        raise ValueError("r berbeda, jadi nonce-nya tidak sama")
    k = (z1 - z2) * pow(s1 - s2, -1, n) % n
    d = (s1 * k - z1) * pow(r1, -1, n) % n
    return d, k


def jalankan():
    tanggal = date.today().isoformat()
    d, _ = ecc.buat_kunci(ecc.P256)
    publik = ec.derive_private_key(d, ec.SECP256R1()).public_key()
    kid = tiket.id_kunci(publik)

    k = ecc.skalar_acak(ecc.P256)
    token1 = token_dengan_nonce(tiket.buat_payload(kid, "Peserta A", "Konser", "Reguler", tanggal), d, k)
    token2 = token_dengan_nonce(tiket.buat_payload(kid, "Peserta B", "Konser", "Reguler", tanggal), d, k)

    d_pulih, k_pulih = pulihkan_kunci(token1, token2)
    privat_curian = ec.derive_private_key(d_pulih, ec.SECP256R1())
    palsu = tiket.buat_token(tiket.buat_payload(kid, "Penyusup", "Konser", "VIP", tanggal), privat_curian)
    payload, pesan, ttd = tiket.urai_token(palsu)
    return {
        "d_asli": f"{d:064x}", "d_pulih": f"{d_pulih:064x}",
        "r_sama": f"{int.from_bytes(tiket.urai_token(token1)[2][:32], 'big'):064x}",
        "kunci_cocok": d == d_pulih, "nonce_cocok": k == k_pulih,
        "tiket_palsu": payload, "palsu_lolos": tiket.tanda_tangan_sah(publik, pesan, ttd),
    }


if __name__ == "__main__":
    h = jalankan()
    print("Dua tiket ditandatangani dengan nonce k yang sama, sehingga r-nya sama:")
    print("  r            =", h["r_sama"])
    print("Kunci privat dihitung hanya dari dua token itu:")
    print("  d asli       =", h["d_asli"])
    print("  d dipulihkan =", h["d_pulih"])
    print("  cocok        =", h["kunci_cocok"])
    print("Tiket palsu:", h["tiket_palsu"]["nama"], "/", h["tiket_palsu"]["kat"])
    print("  lolos verifikasi tanda tangan =", h["palsu_lolos"])
    simpan("nonce_berulang", h)
