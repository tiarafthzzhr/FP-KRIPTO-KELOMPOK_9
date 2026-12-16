const LABEL = { kid: 'ID kunci', id: 'ID tiket', nama: 'Nama', acara: 'Acara', kat: 'Kategori', tgl: 'Tanggal' };
const keluaran = document.getElementById('keluaran');
const semuaTombol = document.querySelectorAll('[data-jenis]');

// Sel yang berbeda dari kolom pertama ditandai.
function baris(nama, nilai) {
  const tr = el('tr', '', el('th', '', nama));
  nilai.forEach((v, i) => {
    const td = el('td', v !== nilai[0] ? 'beda' : '');
    td.dataset.kolom = i + 1;
    td.append(v !== nilai[0] ? el('mark', '', v) : v);
    tr.append(td);
  });
  return tr;
}

function tampilkan(h) {
  const L = h.langkah;
  const kepala = el('tr', '', el('th', '', 'Data'), ...L.map((x) => el('th', '', x.judul)));
  const badan = el('tbody');
  for (const k in LABEL) badan.append(baris(LABEL[k], L.map((x) => x.data[k])));
  badan.append(baris('Tanda tangan', L.map((x) => x.tanda_tangan.slice(0, 16) + '…')));
  badan.append(el('tr', 'baris-hasil', el('th', '', 'Hasil'), ...L.map((x) => el('td', '',
    el('strong', x.hasil.diterima ? 'teks-sukses' : 'teks-gagal', x.hasil.diterima ? 'DITERIMA' : 'DITOLAK'),
    el('div', '', x.hasil.alasan)))));
  const rinci = el('details', '', el('summary', '', 'Lihat token lengkap'));
  L.forEach((x) => rinci.append(el('h3', '', x.judul), el('code', 'token', x.token)));
  keluaran.replaceChildren(
    el('div', 'tabel', el('table', L.length > 2 ? 'banding tiga' : 'banding', el('thead', '', kepala), badan)),
    el('p', 'catatan', h.penjelasan), rinci,
  );
}

semuaTombol.forEach((tombol) => {
  tombol.onclick = async () => {
    semuaTombol.forEach((t) => t.setAttribute('aria-pressed', t === tombol));
    try {
      tampilkan(await kirim(`/api/simulasi/${tombol.dataset.jenis}`));
    } catch (e) {
      keluaran.replaceChildren(el('p', 'pesan gagal', e.message));
    }
  };
});
