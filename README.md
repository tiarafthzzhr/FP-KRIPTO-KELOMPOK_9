# Sistem Tiket Digital Anti-Pemalsuan dengan ECDSA dan QR Code

Final Project Kriptografi, Kelompok 9.

Panitia menandatangani tiket dengan ECDSA P-256, yaitu tanda tangan digital berbasis kurva eliptik (ECC). Petugas memindai QR, lalu sistem memeriksa tanda tangan, tanggal, dan status pemakaiannya.

**Web online:** <https://fp-kripto-kelompok-9.vercel.app>

| Anggota | NIM | Bagian |
|---|---|---|
| Tiara Fatimah Azzahra | 50272421090 | Masalah dan dasar ECC |
| Naila Cahyarani Idelia | 50272421063 | ECDSA dan aplikasi |
| Diva Aulia Rosa | 50272421003 | Keamanan dan pengujian |

**Daftar isi:** [Konsep](#konsep) · [Alur kerja](#alur-kerja) · [Cara kerja dengan foto](#cara-kerja-dengan-foto) · [Simulasi serangan](#simulasi-serangan) · [Cara kerja ECDSA](#cara-kerja-ecdsa) · [Menjalankan](#menjalankan-di-windows) · [Versi online](#versi-online) · [Pembagian penjelasan](#pembagian-penjelasan)

## Konsep

### Masalahnya

QR hanyalah cara menulis data. Jika isinya cuma "Peserta A, Reguler", siapa pun bisa membuat QR baru bertuliskan "Peserta A, VIP". Karena itu setiap tiket diberi tanda tangan digital.

![Perbandingan QR biasa dan QR dengan tanda tangan ECDSA](gambar/konsep-1-qr-biasa.png)

### Solusinya: sepasang kunci

| Kunci | Sifat | Kegunaan |
|---|---|---|
| Kunci privat | Rahasia, hanya untuk panitia | Menandatangani tiket |
| Kunci publik | Boleh diketahui siapa saja | Memeriksa tanda tangan |

Anggap kunci privat sebagai stempel yang hanya dimiliki panitia. Kunci publik adalah contoh cap untuk mengecek keasliannya. Bedanya, tanda tangan digital bergantung pada isi tiket, sehingga tidak bisa dipindahkan ke tiket lain.

![Alur membuat dan memeriksa tanda tangan](gambar/konsep-2-kunci.png)

Hash adalah sidik jari data. Pada contoh di atas, mengubah Reguler menjadi VIP menghasilkan hash yang sama sekali berbeda. Akibatnya, tanda tangan lama tidak cocok lagi.

### Isi QR

QR berisi satu token dengan tiga bagian yang dipisahkan titik: `TK1.<data tiket>.<tanda tangan>`.

![Tiga bagian token di dalam QR](gambar/konsep-3-token.png)

- Data tiket hanya dikodekan dengan base64url, **bukan dienkripsi**, jadi siapa pun bisa membacanya. Yang dijaga adalah keasliannya.
- QR hanya membawa **ID kunci**, bukan kunci publiknya. Kalau kunci publik diambil dari QR, pemalsu bisa memasukkan kuncinya sendiri.

### Pembagian tugas di dalam sistem

| Ancaman | Yang mencegah |
|---|---|
| Isi tiket diubah | Tanda tangan ECDSA |
| Tiket dibuat orang lain | Daftar kunci publik tepercaya |
| QR disalin lalu dipakai dua kali | Catatan pemakaian di database |
| Tiket dipakai oleh orang lain | Petugas mencocokkan nama dengan kartu identitas |

ECDSA tidak bisa mencegah pemakaian ulang, karena salinan QR memiliki tanda tangan yang sama sahnya. Itulah alasan sistem juga membutuhkan database.

## Alur kerja

Ada tiga pihak: **panitia** membuat tiket, **peserta** membawa QR, dan **petugas** memeriksanya di pintu masuk.

```mermaid
flowchart LR
    A[Panitia mengisi data tiket] --> B[Sistem menandatangani dengan kunci privat]
    B --> C[Token diubah menjadi QR]
    C --> D[Peserta membawa QR]
    D --> E[Petugas memindai QR]
    E --> F[Sistem melakukan 5 pemeriksaan]
    F --> G[DITERIMA atau DITOLAK]
```

Pemeriksaan berjalan berurutan dan berhenti di kegagalan pertama:

```mermaid
flowchart TD
    S[QR dipindai] --> A{1. Format benar?}
    A -- Tidak --> A1[DITOLAK: format salah]
    A -- Ya --> B{2. Kunci dikenal dan aktif?}
    B -- Tidak --> B1[DITOLAK: kunci tidak dikenal atau dicabut]
    B -- Ya --> C{3. Tanda tangan cocok?}
    C -- Tidak --> C1[DITOLAK: palsu atau diubah]
    C -- Ya --> D{4. Acaranya hari ini?}
    D -- Tidak --> D1[DITOLAK: belum waktunya atau kedaluwarsa]
    D -- Ya --> E{5. Belum pernah dipakai?}
    E -- Tidak --> E1[DITOLAK: sudah dipakai]
    E -- Ya --> F[DITERIMA dan ditandai sudah dipakai]
```

Tanda tangan diperiksa sebelum tanggal dan pemakaian, karena isi tiket baru boleh dipercaya setelah terbukti dibuat oleh panitia.

## Cara kerja dengan foto

Foto diambil dari aplikasi yang berjalan di laptop pada 17 Desember 2026. Nama peserta memakai label netral seperti "Peserta A".

### Bagian A: panitia membuat tiket

#### 1. Pilih peran

Halaman awal menyediakan tiga menu: Panitia, Petugas, dan Simulasi. Pilih **Panitia**.

![Halaman awal dengan menu Panitia, Petugas, dan Simulasi](gambar/01-beranda.png)

#### 2. Masuk dengan PIN

Panitia dan petugas memiliki PIN yang berbeda. Setelah lima kali salah, login diblokir selama satu menit.

![Halaman login panitia](gambar/02-login.png)

#### 3. Isi data tiket

Isi nama, acara, kategori, dan tanggal, lalu tekan **Buat tiket**.

<img src="gambar/03-isi-data.png" width="480" alt="Formulir pembuatan tiket yang sudah diisi">

Di balik layar, sistem:

1. Menambahkan ID tiket acak dan ID kunci.
2. Menghitung hash SHA-256 dari semua data itu.
3. Membuat tanda tangan ECDSA dengan kunci privat.
4. Menggabungkan data dan tanda tangan menjadi token, lalu mengubahnya menjadi QR.

#### 4. Tiket jadi

Halaman tiket menampilkan QR, data tiket, dan token di dalam QR. Tekan **Unduh QR** untuk menyimpannya.

![Tiket yang sudah jadi beserta QR dan token](gambar/04-tiket-jadi.png)

#### 5. Kirim QR ke peserta

Peserta cukup menyimpan gambar ini di HP atau mencetaknya.

<img src="gambar/05-qr-peserta.png" width="300" alt="Gambar QR yang dibawa peserta">

#### 6. Cek daftar tiket

Semua tiket tercatat di halaman panitia. Tiket Peserta B yang baru dibuat berstatus **Belum dipakai**.

![Daftar tiket sebelum acara](gambar/06-daftar-sebelum.png)

### Bagian B: petugas memeriksa tiket

#### 7. Buka halaman petugas

Petugas masuk dengan PIN petugas. Tiket bisa diperiksa lewat kamera, unggahan gambar QR, atau token yang ditempel.

![Halaman pemeriksaan tiket](gambar/07-petugas.png)

#### 8. Pindai QR

Di HP, tekan **Scan dengan kamera** dan arahkan ke QR. Hasilnya muncul otomatis. Pada foto ini, masukan kameranya diganti gambar QR untuk keperluan uji.

| Saat memindai | Hasilnya |
|---|---|
| <img src="gambar/08-kamera-hp.png" width="300" alt="Kamera memindai QR di layar HP"> | <img src="gambar/09-diterima-hp.png" width="300" alt="Tiket Peserta A diterima di layar HP"> |

#### 9. Tiket diterima

Semua pemeriksaan lolos dan tiket langsung ditandai sudah dipakai. Petugas lalu mencocokkan nama di layar dengan kartu identitas.

![Tiket Peserta B diterima](gambar/15-diterima.png)

#### 10. Status tiket berubah

Di halaman panitia, tiket Peserta B dan Peserta A sekarang berstatus **Sudah dipakai**.

![Daftar tiket setelah diperiksa](gambar/17-daftar-sesudah.png)

### Bagian C: kapan tiket ditolak

Berikut contoh kegagalan di setiap pemeriksaan, sesuai urutannya.

#### Pemeriksaan 1: format

Token terpotong, rusak, atau QR-nya memang bukan tiket. Pada contoh ini, bagian akhir token dihapus.

![Ditolak karena format salah](gambar/10-cek-format.png)

#### Pemeriksaan 2: kunci

Tiket ditandatangani dengan kunci yang tidak ada di daftar tepercaya, misalnya kunci buatan pemalsu.

![Ditolak karena kunci tidak dikenal](gambar/11-cek-kunci.png)

#### Pemeriksaan 3: tanda tangan

Tiket Peserta A diubah dari Reguler menjadi VIP dengan tanda tangan lama. Data tiket tidak ditampilkan di layar karena isinya tidak bisa dipercaya.

![Ditolak karena tanda tangan tidak sah](gambar/12-cek-tanda-tangan.png)

#### Pemeriksaan 4: tanggal

Tiketnya asli, tetapi acaranya besok.

![Ditolak karena belum waktunya](gambar/13-cek-tanggal-belum.png)

Tiketnya asli, tetapi acaranya kemarin.

![Ditolak karena kedaluwarsa](gambar/14-cek-tanggal-lewat.png)

#### Pemeriksaan 5: sudah dipakai

QR Peserta B dipindai sekali lagi. Tanda tangannya tetap sah, tetapi database sudah mencatat pemakaiannya.

![Ditolak karena sudah dipakai](gambar/16-cek-sudah-dipakai.png)

Jika dua petugas memindai QR yang sama secara bersamaan, hanya satu yang diterima. Database memeriksa dan mencatat pemakaian dalam satu perintah.

### Bagian D: jika kunci privat bocor

#### 1. Cabut kunci lama

Orang yang memegang kunci privat bisa membuat tiket palsu yang terlihat sah. Panitia membuka **Ganti kunci**, lalu menekan tombol merah.

<img src="gambar/18-ganti-kunci.png" width="480" alt="Menu untuk mengganti kunci">

#### 2. Kunci baru aktif

Kunci lama berstatus **Dicabut**. Tiket berikutnya ditandatangani dengan kunci baru.

<img src="gambar/19-kunci-baru.png" width="480" alt="Kunci lama dicabut dan kunci baru aktif">

#### 3. Tiket dari kunci lama ditolak

Tiket Peserta E asli, tetapi dibuat dengan kunci lama. Tiket seperti ini perlu dibuat ulang.

![Ditolak karena kunci sudah dicabut](gambar/20-tiket-kunci-lama.png)

## Simulasi serangan

Bagian yang berubah ditandai kuning. Simulasi memakai fungsi pemeriksaan yang sama dengan halaman petugas.

### Mengubah Reguler menjadi VIP

Penyerang mengganti kategori tetapi memakai tanda tangan lama. Tanda tangan itu dibuat untuk data sebelumnya, sehingga tiket ditolak.

![Simulasi mengubah Reguler menjadi VIP](gambar/21-simulasi-ubah-vip.png)

### Membuat tiket dengan kunci pemalsu

Jika pemalsu mengaku memakai kunci panitia, tanda tangannya tidak cocok. Jika memakai ID kuncinya sendiri, kunci itu tidak ada di daftar tepercaya.

![Simulasi tiket dari kunci pemalsu](gambar/22-simulasi-pemalsu.png)

### Memakai tiket dua kali

Scan pertama diterima dan scan kedua ditolak, meskipun data dan tanda tangannya sama persis.

![Simulasi memakai tiket dua kali](gambar/23-simulasi-dua-kali.png)

## Cara kerja ECDSA

G adalah titik basis kurva P-256, dan n adalah ordenya. Kunci privat d dipilih acak dari [1, n-1], dan kunci publiknya Q = dG.

**Menandatangani:**

1. Hitung z = SHA-256(data tiket).
2. Pilih bilangan acak rahasia k dari [1, n-1].
3. Hitung R = kG, lalu r = koordinat x dari R, mod n.
4. Hitung s = k⁻¹(z + r·d) mod n. Tanda tangannya adalah (r, s).

**Memeriksa:**

1. Hitung u1 = z·s⁻¹ mod n dan u2 = r·s⁻¹ mod n.
2. Hitung X = u1·G + u2·Q.
3. Tanda tangan sah jika koordinat x dari X, mod n, sama dengan r.

**Mengapa benar:** karena Q = dG, maka X = (u1 + u2·d)G = kG = R. Petugas mendapatkan kembali titik R tanpa mengetahui d maupun k.

Contoh dengan angka kecil bisa dilihat dengan menjalankan `ecc_manual.py`:

```text
ECDSA mini: d = 7, Q = dG = (7, 9), pesan = TIKET-1, k = 3
  z  = 4 bit pertama SHA-256 = 8
  R  = kG = (8, 8), r = 8, s = 4
  w  = 10, u1 = 2, u2 = 2
  X  = u1 G + u2 Q = (8, 8), x mod n = 8, sah = True
```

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

PIN bawaan hanya untuk demo di laptop dan tidak berlaku di web online. Contoh menggantinya: `$env:PIN_PANITIA = "908172"` sebelum menjalankan `app.py`.

### Membuka dari HP

HP dan laptop harus berada di jaringan Wi-Fi yang sama.

```powershell
.venv\Scripts\python app.py --lan --https
```

Buka `https://<IP laptop>:5000` di HP (cek IP dengan `ipconfig`), lalu lanjutkan melewati peringatan sertifikat. Peringatan muncul karena sertifikatnya sementara. Jika Windows Firewall bertanya, izinkan akses jaringan privat. Jika kamera tetap tidak bisa dibuka, pakai **Unggah gambar QR**.

## Versi online

Web berjalan di Vercel dengan database Neon Postgres. Kodenya sama dengan versi laptop. Jika variabel `DATABASE_URL` ada, aplikasi memakai Postgres. Jika tidak, aplikasi memakai SQLite.

| | Laptop | Online |
|---|---|---|
| Database | SQLite, `data/tiket.db` | Neon Postgres |
| Kunci privat | File di `data/kunci_privat` | Di database, terenkripsi dengan `KUNCI_SANDI` |
| PIN | Bawaan atau diganti sendiri | Wajib diatur di Vercel |
| Kamera HP | Perlu `--https` | Bisa langsung karena sudah HTTPS |

Environment variable yang wajib ada di Vercel: `DATABASE_URL` (dari Neon), `SECRET_KEY`, `KUNCI_SANDI`, `PIN_PANITIA`, dan `PIN_PETUGAS`. Nilainya tidak boleh ditulis di GitHub. Jangan mengganti `KUNCI_SANDI`, karena kunci privat yang tersimpan tidak akan bisa dibuka lagi.

Untuk memperbarui web setelah kode berubah, jalankan `vercel deploy --prod` di folder proyek.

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
| `sistem.py` | Kunci, tiket, dan urutan pemeriksaan tiket |
| `basisdata.py` | Tabel serta koneksi SQLite dan Postgres |
| `serangan.py` | Simulasi serangan di halaman web |
| `app.py` | Halaman web dan login |
| `simulasi/` | Simulasi di terminal |
| `tests/` | Tes pytest |
| `static/jsQR.js` | jsQR 1.4.0 (lisensi Apache 2.0), disimpan lokal |

Di laptop, data tersimpan di folder `data`. Hapus folder itu untuk memulai dari awal. Kunci privat ada di `data/kunci_privat`, jangan dibagikan. Folder ini sudah dikecualikan dari Git.

## Pembagian penjelasan

Setiap orang menjelaskan satu bagian ECC, menunjukkan kodenya, dan melakukan satu demo.

### Tiara: masalah dan dasar ECC

| | |
|---|---|
| **Jelaskan** | Mengapa QR biasa mudah dipalsukan, penjumlahan dan penggandaan titik, perkalian kP, kunci privat d dan kunci publik Q = dG, serta ECDLP |
| **Kode** | `tambah`, `gandakan`, `kali`, dan `buat_kunci` di `ecc_manual.py` |
| **Demo** | `ecc_manual.py` (tabel kP) dan `simulasi.ecdlp` |
| **Laporan** | Bab 1, bagian 2.1 sampai 2.3, dan 5.4 |

Poin utama: menghitung Q = dG cepat, tetapi mencari d dari Q sangat sulit. Nilai d dipilih dari [1, n-1], dengan n orde titik basis, bukan [1, p-1].

### Naila: ECDSA dan aplikasi

| | |
|---|---|
| **Jelaskan** | Rumus sign dan verify, alasan verifikasinya benar, format token, dan lima urutan pemeriksaan |
| **Kode** | `tanda_tangani` dan `verifikasi` di `ecc_manual.py`, `buat_token` di `tiket.py`, `periksa` di `sistem.py` |
| **Demo** | Buat tiket sebagai panitia, scan sebagai petugas, lalu scan ulang sampai ditolak |
| **Laporan** | Bagian 2.4 sampai 2.7 dan Bab 3 |

Poin utama: u1·G + u2·Q menghasilkan kembali titik R = kG, sehingga koordinat x-nya cocok dengan r. Petugas tidak perlu tahu kunci privat.

### Diva: keamanan dan pengujian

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
- Di web online, orang yang menguasai akun Vercel bisa memperoleh kunci privat. Sistem sungguhan sebaiknya memakai layanan penyimpanan kunci khusus.
- Mencabut kunci membuat semua tiket dari kunci itu ditolak, termasuk tiket yang asli.
