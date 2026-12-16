"""ECC dan ECDSA yang ditulis dari nol.

PERINGATAN: modul ini HANYA UNTUK PEMBELAJARAN. Waktu eksekusinya bergantung
pada nilai rahasia (tidak constant-time), sehingga kunci privat bisa bocor lewat
pengukuran waktu. Aplikasi tiket memakai library `cryptography`, bukan modul ini.

Titik ditulis sebagai tuple (x, y). Titik di tak hingga O ditulis sebagai None.

Jalankan `python ecc_manual.py` untuk melihat contoh perhitungan kurva di slide.
"""

import hashlib
import secrets
from dataclasses import dataclass

O = None  # titik di tak hingga, elemen netral grup


@dataclass(frozen=True)
class Kurva:
    """Kurva y^2 = x^3 + ax + b mod p, titik basis G, dan orde n (nG = O)."""

    nama: str
    p: int
    a: int
    b: int
    G: tuple
    n: int


# Kurva contoh di slide ECC Bagian 2: y^2 = x^3 + x + 6 mod 11.
# p = 11 tetapi orde P = (2,4) adalah n = 13, jadi p dan n memang berbeda.
KURVA_SLIDE = Kurva("slide mod 11", p=11, a=1, b=6, G=(2, 4), n=13)

# Parameter standar NIST P-256 (secp256r1), sumber: FIPS 186 / SP 800-186.
P256 = Kurva(
    "P-256",
    p=0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF,
    a=-3,
    b=0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B,
    G=(
        0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
        0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5,
    ),
    n=0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551,
)


# ---------------------------------------------------------------- operasi titik

def di_kurva(kurva, P):
    """Benar jika P = O atau P memenuhi y^2 = x^3 + ax + b (mod p)."""
    if P is O:
        return True
    x, y = P
    return (y * y - (x**3 + kurva.a * x + kurva.b)) % kurva.p == 0


def negasi(kurva, P):
    """-P = (x, -y mod p), yaitu pencerminan terhadap sumbu x."""
    return O if P is O else (P[0], -P[1] % kurva.p)


def gandakan(kurva, P):
    """Penggandaan titik: R = 2P."""
    if P is O or P[1] == 0:
        return O  # garis singgung vertikal, jadi 2P = O
    x, y = P
    # m = (3x^2 + a) / (2y) mod p. "Dibagi" artinya dikali invers modulo p.
    m = (3 * x * x + kurva.a) * pow(2 * y, -1, kurva.p) % kurva.p
    xr = (m * m - 2 * x) % kurva.p      # xr = m^2 - 2xp
    yr = (m * (x - xr) - y) % kurva.p   # yr = m(xp - xr) - yp
    return (xr, yr)


def tambah(kurva, P, Q):
    """Penjumlahan titik: R = P + Q."""
    if P is O:
        return Q  # O + Q = Q
    if Q is O:
        return P  # P + O = P
    if P == Q:
        return gandakan(kurva, P)
    (xp, yp), (xq, yq) = P, Q
    if xp == xq:
        return O  # Q = -P, jadi P + (-P) = O
    # m = (yp - yq) / (xp - xq) mod p
    m = (yp - yq) * pow(xp - xq, -1, kurva.p) % kurva.p
    xr = (m * m - xp - xq) % kurva.p     # xr = m^2 - xp - xq
    yr = (m * (xp - xr) - yp) % kurva.p  # yr = m(xp - xr) - yp
    return (xr, yr)


def kali(kurva, k, P):
    """Perkalian titik kP dengan double-and-add.

    Bit k dibaca dari kiri. Setiap bit: gandakan. Jika bitnya 1: tambah P.
    Contoh di slide: 23 = 10111b, jadi 23P = 2(2(2(2P) + P) + P) + P.
    Jumlah langkahnya sekitar log2(k), bukan k.
    """
    hasil = O
    for bit in bin(k)[2:]:
        hasil = gandakan(kurva, hasil)
        if bit == "1":  # percabangan ini membuat waktunya tidak konstan
            hasil = tambah(kurva, hasil, P)
    return hasil


# ----------------------------------------------------------------------- ECDSA

def skalar_acak(kurva):
    """Bilangan acak dari [1, n-1]. Batasnya n (orde G), bukan p."""
    return secrets.randbelow(kurva.n - 1) + 1


def buat_kunci(kurva):
    """Kunci privat d dari [1, n-1] dan kunci publik Q = dG."""
    d = skalar_acak(kurva)
    return d, kali(kurva, d, kurva.G)


def hash_ke_bilangan(kurva, pesan):
    """z = SHA-256(pesan), diambil sebanyak bitlen(n) bit paling kiri."""
    z = int.from_bytes(hashlib.sha256(pesan).digest(), "big")
    return z >> max(0, 256 - kurva.n.bit_length())


def tanda_tangani(kurva, d, pesan, k=None):
    """Tanda tangan ECDSA (r, s).

    R = kG,  r = x_R mod n,  s = k^-1 (z + r d) mod n

    `k` (nonce) hanya boleh ditentukan untuk simulasi dan pengujian. Nonce harus
    rahasia, acak, dan tidak pernah dipakai dua kali.
    """
    z = hash_ke_bilangan(kurva, pesan)
    nonce_tetap = k is not None
    while True:
        if not nonce_tetap:
            k = skalar_acak(kurva)
        R = kali(kurva, k, kurva.G)
        r = 0 if R is O else R[0] % kurva.n
        s = pow(k, -1, kurva.n) * (z + r * d) % kurva.n
        if r != 0 and s != 0:
            return r, s
        if nonce_tetap:
            raise ValueError("Nonce ini menghasilkan r = 0 atau s = 0")


def verifikasi(kurva, Q, pesan, tanda_tangan):
    """Verifikasi ECDSA dengan kunci publik Q.

    w = s^-1,  u1 = z w,  u2 = r w,  X = u1 G + u2 Q,  sah jika x_X mod n = r

    Mengapa benar: s = k^-1 (z + r d), maka k = s^-1 (z + r d) = u1 + u2 d.
    Jadi X = u1 G + u2 (dG) = (u1 + u2 d) G = kG = R, dan x_X mod n = r.
    """
    r, s = tanda_tangan
    if not (1 <= r < kurva.n and 1 <= s < kurva.n):
        return False
    if Q is O or not di_kurva(kurva, Q) or kali(kurva, kurva.n, Q) is not O:
        return False  # kunci publik tidak sah
    z = hash_ke_bilangan(kurva, pesan)
    w = pow(s, -1, kurva.n)
    u1 = z * w % kurva.n
    u2 = r * w % kurva.n
    X = tambah(kurva, kali(kurva, u1, kurva.G), kali(kurva, u2, Q))
    return X is not O and X[0] % kurva.n == r


def demo():
    """Cetak contoh kecil yang bisa dihitung ulang dengan tangan."""
    K = KURVA_SLIDE
    print("Kurva y^2 = x^3 + x + 6 mod 11, P = (2,4), n = 13")
    for k in range(1, K.n + 1):
        titik = kali(K, k, K.G)
        print(f"  {k:2}P = {'O' if titik is O else titik}")

    d, k, pesan = 7, 3, b"TIKET-1"
    Q = kali(K, d, K.G)
    z = hash_ke_bilangan(K, pesan)
    r, s = tanda_tangani(K, d, pesan, k)
    w = pow(s, -1, K.n)
    u1, u2 = z * w % K.n, r * w % K.n
    X = tambah(K, kali(K, u1, K.G), kali(K, u2, Q))
    print(f"\nECDSA mini: d = {d}, Q = dG = {Q}, pesan = {pesan.decode()}, k = {k}")
    print(f"  z  = 4 bit pertama SHA-256 = {z}")
    print(f"  R  = kG = {kali(K, k, K.G)}, r = {r}, s = {s}")
    print(f"  w  = {w}, u1 = {u1}, u2 = {u2}")
    print(f"  X  = u1 G + u2 Q = {X}, x mod n = {X[0] % K.n}, sah = {verifikasi(K, Q, pesan, (r, s))}")


if __name__ == "__main__":
    demo()
