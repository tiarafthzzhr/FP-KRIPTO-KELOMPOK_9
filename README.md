# Sistem Tiket Digital Anti-Pemalsuan dengan ECDSA dan QR Code

Final Project Kriptografi, Kelompok 9.

Panitia menandatangani tiket dengan ECDSA P-256, yaitu tanda tangan digital berbasis kurva eliptik (ECC). Petugas memindai QR, lalu sistem memeriksa tanda tangan, tanggal, dan status pemakaiannya.

| Anggota | NIM | Bagian |
|---|---|---|
| [Nama 1] | [NIM] | Masalah dan dasar ECC |
| [Nama 2] | [NIM] | ECDSA dan aplikasi |
| [Nama 3] | [NIM] | Keamanan dan pengujian |

![Simulasi mengubah tiket Reguler menjadi VIP](laporan/screenshot/4-simulasi-ubah-vip.png)

## Cara kerja

```mermaid
flowchart LR
    A[Panitia mengisi data tiket] --> B[Ditandatangani dengan kunci privat]
    B --> C[Data dan tanda tangan menjadi QR]
    C --> D[Petugas memindai QR]
    D --> E{Semua pemeriksaan lolos?}
    E -- Ya --> F[DITERIMA dan ditandai sudah dipakai]
    E -- Tidak --> G[DITOLAK beserta alasannya]
```

Sistem memeriksa tiket dengan urutan ini:

1. **Format**: token lengkap dan tidak rusak.
2. **Kunci**: ID kunci ada di daftar tepercaya dan belum dicabut.
3. **Tanda tangan**: cocok dengan kunci publik panitia.
4. **Tanggal**: hari ini adalah tanggal acaranya.
5. **Pemakaian**: tiket belum pernah dipakai.

Isi QR: `TK1.<data tiket base64url>.<tanda tangan base64url>`. Kunci publik tidak ditaruh di QR, karena pemalsu bisa memasukkan kuncinya sendiri.

ECDSA menjaga keaslian tiket. Pemakaian ulang dicegah oleh database, karena salinan QR memiliki tanda tangan yang sama sahnya.

## Menjalankan di Windows

Perlu Python 3.10 atau lebih baru. Internet hanya dibutuhkan saat mengunduh proyek dan memasang library pertama kali.

1. Unduh proyek lewat **Code > Download ZIP**, lalu ekstrak. Bisa juga dengan `git clone`.
2. Klik dua kali `jalankan.bat`.
3. Buka <http://127.0.0.1:5000>.

Cara manual lewat PowerShell di folder proyek:

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app.py
```

| Peran | PIN bawaan | Variabel untuk menggantinya |
|---|---|---|
| Panitia | 123456 | `PIN_PANITIA` |
| Petugas | 654321 | `PIN_PETUGAS` |

PIN bawaan hanya untuk demo. Contoh menggantinya: `$env:PIN_PANITIA = "908172"` sebelum menjalankan `app.py`.

### Membuka dari HP

HP dan laptop harus berada di jaringan Wi-Fi yang sama.

```powershell
.venv\Scripts\python app.py --lan --https
```

Buka `https://<IP laptop>:5000` di HP (cek IP dengan `ipconfig`), lalu lanjutkan melewati peringatan sertifikat. Peringatan muncul karena sertifikatnya sementara. Jika Windows Firewall bertanya, izinkan akses jaringan privat. Jika kamera tetap tidak bisa dibuka, pakai **Unggah gambar QR**.

## Tes dan simulasi

```powershell
.venv\Scripts\python -m pytest -v                    # semua skenario
.venv\Scripts\python ecc_manual.py                   # perhitungan kurva di slide
.venv\Scripts\python -m simulasi.nonce_berulang      # nonce sama, kunci privat bocor
.venv\Scripts\python -m simulasi.ecdlp               # brute force ECDLP
.venv\Scripts\python -m simulasi.banding_rsa         # ECDSA P-256 dan RSA-3072
```

Hasil simulasi ditulis ke folder `hasil` dan menjadi sumber angka di laporan. Menjalankan ulang simulasi akan menimpanya dengan angka komputer Anda.

## Isi proyek

| File | Isi |
|---|---|
| `ecc_manual.py` | ECC dan ECDSA dari nol, hanya untuk pembelajaran |
| `tiket.py` | Format token, tanda tangan, dan verifikasi dengan library |
| `sistem.py` | Database, kunci, dan urutan pemeriksaan tiket |
| `serangan.py` | Simulasi serangan di halaman web |
| `app.py` | Halaman web dan login |
| `simulasi/` | Simulasi di terminal |
| `tests/` | Tes pytest |
| `static/jsQR.js` | jsQR 1.4.0 (lisensi Apache 2.0), disimpan lokal |

Data tersimpan di folder `data`. Hapus folder itu untuk memulai dari awal. Kunci privat ada di `data/kunci_privat`, jangan dibagikan. Folder ini sudah dikecualikan dari Git.

## Pembagian penjelasan

Setiap orang menjelaskan satu bagian ECC, menunjukkan kodenya, dan melakukan satu demo.

### Orang 1: masalah dan dasar ECC

| | |
|---|---|
| **Jelaskan** | Mengapa QR biasa mudah dipalsukan, penjumlahan dan penggandaan titik, perkalian kP, kunci privat d dan kunci publik Q = dG, serta ECDLP |
| **Kode** | `tambah`, `gandakan`, `kali`, dan `buat_kunci` di `ecc_manual.py` |
| **Demo** | `ecc_manual.py` (tabel kP) dan `simulasi.ecdlp` |
| **Laporan** | Bab 1, bagian 2.1 sampai 2.3, dan 5.4 |

Poin utama: menghitung Q = dG cepat, tetapi mencari d dari Q sangat sulit. Nilai d dipilih dari [1, n-1], dengan n orde titik basis, bukan [1, p-1].

### Orang 2: ECDSA dan aplikasi

| | |
|---|---|
| **Jelaskan** | Rumus sign dan verify, alasan verifikasinya benar, format token, dan lima urutan pemeriksaan |
| **Kode** | `tanda_tangani` dan `verifikasi` di `ecc_manual.py`, `buat_token` di `tiket.py`, `periksa` di `sistem.py` |
| **Demo** | Buat tiket sebagai panitia, scan sebagai petugas, lalu scan ulang sampai ditolak |
| **Laporan** | Bagian 2.4 sampai 2.7 dan Bab 3 |

Poin utama: u1·G + u2·Q menghasilkan kembali titik R = kG, sehingga koordinat x-nya cocok dengan r. Petugas tidak perlu tahu kunci privat.

### Orang 3: keamanan dan pengujian

| | |
|---|---|
| **Jelaskan** | Pemalsuan, perubahan data, replay, nonce berulang, malleability, perbandingan dengan RSA, dan batasan sistem |
| **Kode** | `serangan.py`, `pulihkan_kunci` di `simulasi/nonce_berulang.py`, dan `tests/test_tiket.py` |
| **Demo** | Tiga tombol di halaman Simulasi, `simulasi.nonce_berulang`, dan pytest |
| **Laporan** | Bab 4, bagian 5.1 sampai 5.3, 5.5, dan Bab 6 |

Poin utama: ECDSA saja tidak cukup. Nonce tidak boleh berulang, dan pemakaian ulang harus dicegah dengan database.

## Batasan

- QR yang difoto orang lain tetap valid sampai salah satunya dipakai, sehingga nama perlu dicocokkan dengan identitas.
- Isi tiket ditandatangani, bukan dienkripsi, sehingga bisa dibaca siapa pun.
- Pencegahan tiket ganda membutuhkan database bersama di semua pintu masuk.
- Tiket hanya diterima pada tanggal acaranya. Untuk demo, buat tiket dengan tanggal hari ini.
- Mencabut kunci membuat semua tiket dari kunci itu ditolak, termasuk tiket yang asli.
