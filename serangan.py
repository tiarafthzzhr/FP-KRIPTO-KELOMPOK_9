"""Simulasi serangan untuk halaman web.

Semua simulasi memakai fungsi pemeriksaan yang sama dengan petugas, di dalam
transaksi yang selalu dibatalkan. Jadi data asli tidak berubah.
"""

import tiket

CONTOH = {"nama": "Budi Santoso", "acara": "Konser Kampus", "kategori": "Reguler"}


def langkah(judul, token, hasil):
    payload, _, tanda_tangan = tiket.urai_token(token)
    return {
        "judul": judul, "data": payload, "tanda_tangan": tanda_tangan.hex(),
        "token": token, "hasil": hasil,
    }


def ubah_kategori(periksa, kid, privat, tanggal):
    asli = tiket.buat_payload(kid, tanggal=tanggal, **CONTOH)
    token_asli = tiket.buat_token(asli, privat)
    # Penyerang mengganti isi, lalu menempelkan kembali tanda tangan lama.
    isi_baru = tiket.bagian_bertanda_tangan({**asli, "kat": "VIP"})
    token_ubahan = isi_baru + "." + token_asli.split(".")[2]
    return [
        # Yang palsu diperiksa dulu supaya penolakannya bukan karena "sudah dipakai".
        ("Sesudah diubah penyerang", token_ubahan, periksa(token_ubahan)),
        ("Sebelum: tiket asli", token_asli, periksa(token_asli)),
    ][::-1]


def kunci_pemalsu(periksa, kid, privat, tanggal):
    asli = tiket.buat_payload(kid, tanggal=tanggal, **CONTOH)
    token_asli = tiket.buat_token(asli, privat)
    pemalsu = tiket.buat_kunci_privat()
    mengaku = tiket.buat_token(asli, pemalsu)
    kid_pemalsu = tiket.id_kunci(pemalsu.public_key())
    jujur = tiket.buat_token({**asli, "kid": kid_pemalsu}, pemalsu)
    hasil = [
        ("Palsu: memakai ID kunci panitia", mengaku, periksa(mengaku)),
        ("Palsu: memakai ID kunci pemalsu", jujur, periksa(jujur)),
    ]
    return [("Pembanding: tiket asli", token_asli, periksa(token_asli)), *hasil]


def pakai_dua_kali(periksa, kid, privat, tanggal):
    token = tiket.buat_token(tiket.buat_payload(kid, tanggal=tanggal, **CONTOH), privat)
    return [
        ("Scan pertama", token, periksa(token)),
        ("Scan kedua, QR yang sama", token, periksa(token)),
    ]


DAFTAR = {
    "ubah": (
        ubah_kategori,
        "Tanda tangan lama dibuat untuk isi yang lama. Begitu kategori berubah, hash-nya "
        "berubah, sehingga titik hasil verifikasi tidak lagi cocok dengan r.",
    ),
    "pemalsu": (
        kunci_pemalsu,
        "Pemalsu bisa membuat tanda tangan, tetapi bukan dengan kunci privat panitia. "
        "Sistem hanya percaya pada kunci publik di daftarnya sendiri, bukan yang dibawa QR.",
    ),
    "ulang": (
        pakai_dua_kali,
        "Tanda tangan tiket salinan tetap sah karena isinya sama persis. Yang "
        "menghentikannya adalah catatan pemakaian di database, bukan ECDSA.",
    ),
}


def jalankan(sistem, jenis, hari_ini):
    fungsi, penjelasan = DAFTAR[jenis]
    with sistem.koneksi() as db:
        db.execute("BEGIN IMMEDIATE")
        try:
            kid, privat = sistem.kunci_privat_aktif(db)
            semua = fungsi(
                lambda token: sistem.periksa(token, hari_ini, db), kid, privat, hari_ini.isoformat()
            )
        finally:
            db.execute("ROLLBACK")
    return {"penjelasan": penjelasan, "langkah": [langkah(*x) for x in semua]}
