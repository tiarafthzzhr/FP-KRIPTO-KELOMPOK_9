"""Format token tiket dan tanda tangan ECDSA P-256 + SHA-256 (library `cryptography`).

Token: TK1.<payload JSON base64url>.<tanda tangan base64url>
Yang ditandatangani adalah persis byte teks "TK1.<payload>".
"""

import base64
import binascii
import hashlib
import json
import secrets
from datetime import date

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import (
    decode_dss_signature,
    encode_dss_signature,
)

AWALAN = "TK1"
VERSI = 1
KATEGORI = ("Reguler", "VIP")
PANJANG_TOKEN_MAKS = 1500
PANJANG_NAMA_MAKS = 60
PANJANG_ACARA_MAKS = 80

# Nama field dibuat pendek supaya QR tidak terlalu padat.
FIELD = {"v": int, "kid": str, "id": str, "nama": str, "acara": str, "kat": str, "tgl": str}


class FormatSalah(ValueError):
    """Token tidak mengikuti format TK1."""


# -------------------------------------------------------------------- base64url

def b64_encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64_decode(teks):
    try:
        data = base64.b64decode(teks + "=" * (-len(teks) % 4), altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as e:
        raise FormatSalah("base64url tidak sah") from e
    if b64_encode(data) != teks:  # satu data hanya boleh punya satu penulisan
        raise FormatSalah("base64url tidak baku")
    return data


# ------------------------------------------------------------------------ kunci

def buat_kunci_privat():
    return ec.generate_private_key(ec.SECP256R1())


def kunci_publik_pem(kunci_publik):
    return kunci_publik.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("ascii")


def id_kunci(kunci_publik):
    """ID kunci = 8 digit heksadesimal pertama SHA-256 dari kunci publik."""
    der = kunci_publik.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return "K" + hashlib.sha256(der).hexdigest()[:8].upper()


# ---------------------------------------------------------------- tanda tangan

def tanda_tangani(kunci_privat, pesan):
    """Tanda tangan 64 byte r||s. Library menghasilkan DER, jadi dikonversi."""
    r, s = decode_dss_signature(kunci_privat.sign(pesan, ec.ECDSA(hashes.SHA256())))
    return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def tanda_tangan_sah(kunci_publik, pesan, tanda_tangan):
    if len(tanda_tangan) != 64:
        return False
    der = encode_dss_signature(
        int.from_bytes(tanda_tangan[:32], "big"), int.from_bytes(tanda_tangan[32:], "big")
    )
    try:
        kunci_publik.verify(der, pesan, ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


# ------------------------------------------------------------------------ token

def buat_payload(kid, nama, acara, kategori, tanggal):
    payload = {
        "v": VERSI,
        "kid": kid,
        "id": secrets.token_hex(16),
        "nama": nama.strip(),
        "acara": acara.strip(),
        "kat": kategori,
        "tgl": tanggal,
    }
    periksa_payload(payload)
    return payload


def periksa_payload(p):
    if not isinstance(p, dict) or set(p) != set(FIELD):
        raise FormatSalah("isi tiket tidak lengkap atau berlebih")
    if any(type(p[nama]) is not tipe for nama, tipe in FIELD.items()):
        raise FormatSalah("tipe data isi tiket salah")
    if not all(p[f].isprintable() for f in ("kid", "nama", "acara")):
        raise FormatSalah("isi tiket memuat karakter yang tidak didukung")
    if p["v"] != VERSI:
        raise FormatSalah("versi tiket tidak didukung")
    if not 1 <= len(p["nama"]) <= PANJANG_NAMA_MAKS:
        raise FormatSalah(f"nama harus 1-{PANJANG_NAMA_MAKS} karakter")
    if not 1 <= len(p["acara"]) <= PANJANG_ACARA_MAKS:
        raise FormatSalah(f"nama acara harus 1-{PANJANG_ACARA_MAKS} karakter")
    if p["kat"] not in KATEGORI:
        raise FormatSalah("kategori tidak dikenal")
    if len(p["id"]) != 32 or any(c not in "0123456789abcdef" for c in p["id"]):
        raise FormatSalah("ID tiket tidak sah")
    try:
        if date.fromisoformat(p["tgl"]).isoformat() != p["tgl"]:
            raise ValueError
    except ValueError as e:
        raise FormatSalah("tanggal tidak sah") from e


def bagian_bertanda_tangan(payload):
    teks = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return f"{AWALAN}.{b64_encode(teks.encode('utf-8'))}"


def buat_token(payload, kunci_privat):
    isi = bagian_bertanda_tangan(payload)
    return f"{isi}.{b64_encode(tanda_tangani(kunci_privat, isi.encode('ascii')))}"


def urai_token(token):
    """Kembalikan (payload, byte yang ditandatangani, tanda tangan).

    Isinya BELUM dipercaya sampai tanda tangannya diverifikasi.
    """
    if not isinstance(token, str) or len(token) > PANJANG_TOKEN_MAKS or not token.isascii():
        raise FormatSalah("bukan token tiket")
    bagian = token.split(".")
    if len(bagian) != 3 or bagian[0] != AWALAN:
        raise FormatSalah("bukan token TK1")
    tanda_tangan = b64_decode(bagian[2])
    if len(tanda_tangan) != 64:
        raise FormatSalah("panjang tanda tangan bukan 64 byte")
    try:
        payload = json.loads(b64_decode(bagian[1]).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as e:
        raise FormatSalah("isi tiket bukan JSON") from e
    periksa_payload(payload)
    return payload, f"{bagian[0]}.{bagian[1]}".encode("ascii"), tanda_tangan
