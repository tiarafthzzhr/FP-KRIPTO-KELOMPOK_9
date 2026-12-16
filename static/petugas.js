const $ = (id) => document.getElementById(id);
const video = $('video');
const kanvas = document.createElement('canvas');
const ctx = kanvas.getContext('2d', { willReadFrequently: true });
let aliran = null;
let sibuk = false;

function info(teks) {
  $('info-kamera').textContent = teks;
  $('info-kamera').hidden = !teks;
}

function bacaQR(sumber, lebar, tinggi, sisiMaks) {
  const skala = Math.min(1, sisiMaks / Math.max(lebar, tinggi));
  kanvas.width = Math.round(lebar * skala);
  kanvas.height = Math.round(tinggi * skala);
  ctx.fillStyle = '#fff'; // latar untuk PNG transparan
  ctx.fillRect(0, 0, kanvas.width, kanvas.height);
  ctx.drawImage(sumber, 0, 0, kanvas.width, kanvas.height);
  const g = ctx.getImageData(0, 0, kanvas.width, kanvas.height);
  const qr = jsQR(g.data, g.width, g.height);
  return qr && qr.data;
}

function matikanKamera() {
  if (aliran) aliran.getTracks().forEach((t) => t.stop());
  aliran = null;
  video.srcObject = null;
  video.hidden = true;
  $('kamera').textContent = 'Scan dengan kamera';
}

function tampilkan(h) {
  const kotak = $('hasil');
  kotak.className = 'hasil ' + (h.diterima ? 'sukses' : 'gagal');
  kotak.replaceChildren(
    el('p', 'putusan', h.diterima ? 'DITERIMA' : 'DITOLAK'),
    el('p', '', h.alasan),
  );
  if (h.tiket) {
    const dl = el('dl');
    for (const [k, v] of [['Nama', h.tiket.nama], ['Kategori', h.tiket.kat],
      ['Acara', h.tiket.acara], ['Tanggal', h.tiket.tgl]]) {
      dl.append(el('dt', '', k), el('dd', '', v));
    }
    kotak.append(dl);
  }
  if (h.diterima) kotak.append(el('p', 'cocokkan', 'Cocokkan nama dengan kartu identitas.'));
  const lagi = el('button', '', 'Periksa tiket berikutnya');
  lagi.onclick = () => {
    kotak.hidden = true;
    $('masukan').hidden = false;
    $('token').value = '';
  };
  kotak.append(lagi);
  kotak.hidden = false;
  $('masukan').hidden = true;
  window.scrollTo(0, 0);
  lagi.focus({ preventScroll: true });
}

async function periksa(token) {
  if (sibuk) return;
  sibuk = true;
  info('');
  try {
    tampilkan(await kirim('/api/periksa', { token }));
  } catch (e) {
    info(`Tiket belum diperiksa. ${e.message}`);
  } finally {
    sibuk = false;
  }
}

function pindai() {
  if (!aliran) return;
  if (video.readyState === video.HAVE_ENOUGH_DATA) {
    const isi = bacaQR(video, video.videoWidth, video.videoHeight, 900);
    if (isi) {
      matikanKamera();
      periksa(isi);
      return;
    }
  }
  setTimeout(pindai, 120);
}

$('kamera').onclick = async () => {
  if (aliran) return matikanKamera();
  if (!navigator.mediaDevices) {
    return info('Kamera hanya bisa dipakai lewat HTTPS atau localhost. Silakan unggah gambar QR.');
  }
  info('');
  try {
    aliran = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'environment', width: { ideal: 1280 } },
    });
    video.srcObject = aliran;
    video.hidden = false;
    await video.play();
    $('kamera').textContent = 'Matikan kamera';
    pindai();
  } catch (e) {
    matikanKamera();
    info('Kamera tidak bisa dibuka. Izinkan akses kamera atau unggah gambar QR.');
  }
};

$('gambar').onchange = async (ev) => {
  const berkas = ev.target.files[0];
  ev.target.value = '';
  if (!berkas) return;
  matikanKamera();
  const img = new Image();
  img.src = URL.createObjectURL(berkas);
  try {
    await img.decode();
  } catch (e) {
    return info('File ini bukan gambar yang bisa dibaca.');
  } finally {
    URL.revokeObjectURL(img.src);
  }
  // Foto dari HP berukuran besar, jadi dicoba pada beberapa ukuran.
  for (const sisi of [1000, 1600, 600, 2400]) {
    const isi = bacaQR(img, img.naturalWidth, img.naturalHeight, sisi);
    if (isi) return periksa(isi);
  }
  info('QR tidak terbaca. Coba foto yang lebih dekat, terang, dan tidak miring.');
};

$('form-token').onsubmit = (ev) => {
  ev.preventDefault();
  matikanKamera();
  periksa($('token').value);
};
