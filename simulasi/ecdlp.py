"""ECDLP: mencari k dari Q = kG dengan brute force pada kurva kecil.

Kasus terburuk dipakai (k = n - 1) supaya hasilnya bisa dibandingkan.
Jalankan: python -m simulasi.ecdlp
"""

import math
import time

import ecc_manual as ecc
from ecc_manual import Kurva
from simulasi import simpan

# Kurva acak berorde prima. Orde n dihitung dengan mencacah semua titiknya.
KURVA_KECIL = [
    Kurva("8 bit", p=251, a=240, b=158, G=(2, 12), n=269),
    Kurva("10 bit", p=983, a=407, b=288, G=(3, 246), n=953),
    Kurva("12 bit", p=3847, a=343, b=546, G=(3, 1255), n=3943),
    Kurva("14 bit", p=14621, a=12086, b=1086, G=(1, 5425), n=14657),
    Kurva("16 bit", p=55987, a=11081, b=43463, G=(1, 11750), n=55733),
    Kurva("18 bit", p=207653, a=7543, b=152311, G=(1, 27590), n=207661),
    Kurva("20 bit", p=818123, a=84660, b=198276, G=(1, 249146), n=818827),
    Kurva("22 bit", p=3281783, a=1883902, b=2475668, G=(2, 1600969), n=3282893),
]


def cari_k(kurva, Q):
    """Coba k = 1, 2, 3, ... sampai kG = Q."""
    k, titik = 1, kurva.G
    while titik != Q:
        k, titik = k + 1, ecc.tambah(kurva, titik, kurva.G)
    return k


def jalankan(daftar=KURVA_KECIL):
    for kurva in daftar:
        k = kurva.n - 1
        mulai = time.perf_counter()
        Q = ecc.kali(kurva, k, kurva.G)
        maju = time.perf_counter() - mulai
        mulai = time.perf_counter()
        ketemu = cari_k(kurva, Q)
        mundur = time.perf_counter() - mulai
        if ketemu != k:
            raise RuntimeError("brute force salah")
        yield {"kurva": kurva.nama, "p": kurva.p, "n": kurva.n, "k": k,
               "detik_hitung_kG": maju, "detik_cari_k": mundur}


if __name__ == "__main__":
    print(f"{'kurva':>7} {'n':>9} {'hitung kG (ms)':>15} {'cari k (detik)':>15}")
    baris = []
    for b in jalankan():
        baris.append(b)
        print(f"{b['kurva']:>7} {b['n']:>9} {b['detik_hitung_kG'] * 1000:>15.3f} {b['detik_cari_k']:>15.4f}")
    laju = baris[-1]["k"] / baris[-1]["detik_cari_k"]
    tahun = ecc.P256.n / laju / (365.25 * 86400)
    print(f"\nLaju brute force: {laju:,.0f} titik per detik")
    print(f"Perkiraan brute force P-256 dengan laju ini: sekitar 10^{math.log10(tahun):.0f} tahun")
    print("Catatan: serangan umum terbaik (Pollard rho) perlu sekitar akar(n), yaitu 2^128 langkah.")
    simpan("ecdlp", {"baris": baris, "titik_per_detik": laju, "log10_tahun_p256": math.log10(tahun)})
