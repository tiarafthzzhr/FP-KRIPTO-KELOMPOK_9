"""Alur lengkap lewat HTTP."""

import re

import pytest
from conftest import HARI_INI, Peramban, create_app


def buat(p, nama="Peserta", tanggal=HARI_INI.isoformat()):
    r = p.post("/panitia/tiket", nama=nama, acara="Konser", kategori="Reguler", tanggal=tanggal)
    assert r.status_code == 302
    return r.location


def test_alur_panitia_lalu_petugas(app, peramban):
    p = peramban
    assert p.post("/masuk/panitia", pin="123456").status_code == 302
    halaman = buat(p, nama="<script>x</script>")
    html = p.get(halaman).text
    assert "<script>x" not in html
    assert p.get(halaman + "/qr.png").data.startswith(b"\x89PNG")
    token = re.search(r"TK1\.[\w-]+\.[\w-]+", html)[0]

    petugas = Peramban(app)
    petugas.post("/masuk/petugas", pin="654321")
    assert petugas.api("/api/periksa", {"token": f" {token}\n"}).json["diterima"]
    assert petugas.api("/api/periksa", {"token": token}).json["kode"] == "SUDAH_DIPAKAI"
    assert "Sudah dipakai" in p.get("/panitia").text

    p.post("/panitia/kunci/ganti")
    assert petugas.api("/api/periksa", {"token": token}).json["kode"] == "KUNCI_DICABUT"


def test_halaman_butuh_login_sesuai_peran(peramban):
    p = peramban
    assert p.get("/panitia").location == "/masuk/panitia"
    assert p.get("/simulasi").status_code == 302
    assert p.api("/api/periksa", {"token": "x"}).status_code == 401
    p.post("/masuk/petugas", pin="654321")
    assert p.get("/petugas").status_code == 200
    assert p.get("/panitia").status_code == 302
    assert p.post("/panitia/kunci/ganti").location == "/masuk/panitia"


def test_pin_salah_diblokir(peramban):
    for _ in range(5):
        assert peramban.post("/masuk/panitia", pin="000000").status_code == 401
    assert peramban.post("/masuk/panitia", pin="123456").status_code == 429


def test_post_tanpa_csrf_ditolak(app):
    assert app.test_client().post("/masuk/panitia", data={"pin": "123456"}).status_code == 400


def test_isian_salah_tidak_membuat_tiket(app, peramban):
    peramban.post("/masuk/panitia", pin="123456")
    r = peramban.post("/panitia/tiket", nama=" ", acara="Konser", kategori="Reguler", tanggal="2026-12-18")
    assert r.status_code == 400 and "nama harus" in r.text
    assert app.sistem.daftar_tiket() == []


def test_api_tahan_masukan_aneh(peramban):
    peramban.post("/masuk/petugas", pin="654321")
    for data in ([1], {"token": None}, {"token": 5}, {"lain": "x"}):
        assert peramban.api("/api/periksa", data).json["kode"] == "FORMAT"


def test_simulasi_lewat_web(peramban):
    peramban.post("/masuk/petugas", pin="654321")
    assert len(peramban.api("/api/simulasi/ubah").json["langkah"]) == 2
    assert peramban.api("/api/simulasi/lain").status_code == 404


def test_mode_online_menolak_pin_bawaan(monkeypatch):
    for nama in ("SECRET_KEY", "KUNCI_SANDI", "PIN_PANITIA", "PIN_PETUGAS"):
        monkeypatch.delenv(nama, raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://tidak-dipakai")
    with pytest.raises(RuntimeError, match="PIN_PANITIA"):
        create_app()
