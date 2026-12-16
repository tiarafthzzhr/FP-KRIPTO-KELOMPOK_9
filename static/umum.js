// Semua teks dimasukkan lewat textContent supaya isi tiket tidak bisa menyisipkan HTML.
function el(tag, kelas, ...isi) {
  const e = document.createElement(tag);
  if (kelas) e.className = kelas;
  e.append(...isi);
  return e;
}

async function kirim(url, data) {
  const respons = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRF-Token': document.querySelector('meta[name=csrf]').content,
    },
    body: JSON.stringify(data || {}),
  });
  const isi = await respons.json().catch(() => ({}));
  if (!respons.ok) throw new Error(isi.error || 'Server tidak bisa memproses permintaan.');
  return isi;
}
