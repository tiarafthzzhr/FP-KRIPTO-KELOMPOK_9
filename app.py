"""Aplikasi web tiket digital. Jalankan: python app.py"""

import argparse
import functools
import hmac
import io
import os
import secrets
from pathlib import Path

import qrcode
from flask import (
    Flask, abort, flash, jsonify, redirect, render_template, request, send_file, session, url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix

import serangan
import tiket
from sistem import Sistem, tanggal_hari_ini

DI_VERCEL = bool(os.environ.get("VERCEL"))
PIN_BAWAAN = {"panitia": "123456", "petugas": "654321"}
MAKS_SALAH_PIN = 5
LAMA_BLOKIR = 60  # detik


def rahasia_sesi(folder):
    berkas = Path(folder) / "rahasia_sesi.key"
    if not berkas.exists():
        berkas.write_bytes(secrets.token_bytes(32))
    return berkas.read_bytes()


def create_app(folder_data=None, hari_ini=tanggal_hari_ini):
    """Dengan DATABASE_URL aplikasi berjalan online (Postgres), tanpa itu di laptop (SQLite)."""
    url_db = os.environ.get("DATABASE_URL")
    if url_db or DI_VERCEL:
        wajib = ["DATABASE_URL", "SECRET_KEY", "KUNCI_SANDI", "PIN_PANITIA", "PIN_PETUGAS"]
        kosong = [nama for nama in wajib if not os.environ.get(nama)]
        if kosong:  # PIN bawaan tertulis di README, jadi tidak boleh dipakai online
            raise RuntimeError("Environment variable belum diisi: " + ", ".join(kosong))
        rahasia = os.environ["SECRET_KEY"]
        sistem = Sistem(url_db=url_db, sandi_kunci=os.environ["KUNCI_SANDI"])
    else:
        folder_data = Path(folder_data or Path(__file__).parent / "data")
        folder_data.mkdir(parents=True, exist_ok=True)
        rahasia = rahasia_sesi(folder_data)
        sistem = Sistem(folder_data)
    app = Flask(__name__)
    app.sistem = sistem
    if DI_VERCEL:  # alamat IP asli pengunjung diteruskan oleh Vercel
        app.wsgi_app = ProxyFix(app.wsgi_app)
    app.config.update(
        SECRET_KEY=rahasia,
        SESSION_COOKIE_SECURE=DI_VERCEL,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    pin = {p: os.environ.get(f"PIN_{p.upper()}", bawaan) for p, bawaan in PIN_BAWAAN.items()}

    # ------------------------------------------------------------ keamanan web

    def token_csrf():
        return session.setdefault("csrf", secrets.token_urlsafe(24))

    app.jinja_env.globals["token_csrf"] = token_csrf

    @app.before_request
    def periksa_csrf():
        if request.method == "POST":
            dikirim = request.headers.get("X-CSRF-Token") or request.form.get("csrf", "")
            if not hmac.compare_digest(dikirim.encode(), session.get("csrf", "").encode()) or not dikirim:
                abort(400, "Sesi habis. Muat ulang halaman, lalu coba lagi.")

    @app.after_request
    def header_keamanan(respons):
        respons.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob: data:; frame-ancestors 'none'"
        )
        respons.headers["X-Content-Type-Options"] = "nosniff"
        if request.endpoint != "static":
            respons.headers["Cache-Control"] = "no-store"
        return respons

    def perlu(*peran):
        def bungkus(f):
            @functools.wraps(f)
            def dalam(*a, **kw):
                if not set(peran) & set(session.get("peran", [])):
                    if request.path.startswith("/api/"):
                        return jsonify(error="Silakan masuk lagi."), 401
                    return redirect(url_for("masuk", peran=peran[0]))
                return f(*a, **kw)
            return dalam
        return bungkus

    # ------------------------------------------------------------------- umum

    @app.get("/")
    def beranda():
        return render_template("beranda.html")

    @app.route("/masuk/<peran>", methods=["GET", "POST"])
    def masuk(peran):
        if peran not in pin:
            abort(404)
        kode = 200
        if request.method == "POST":
            ip = request.remote_addr
            if sistem.login_diblokir(ip, MAKS_SALAH_PIN, LAMA_BLOKIR):
                flash("Terlalu banyak PIN salah. Coba lagi dalam 1 menit.", "gagal")
                kode = 429
            elif hmac.compare_digest(request.form.get("pin", "").encode(), pin[peran].encode()):
                sistem.hapus_pin_salah(ip)
                session["peran"] = sorted({*session.get("peran", []), peran})
                return redirect(url_for(peran))
            else:
                sistem.catat_pin_salah(ip, LAMA_BLOKIR)
                flash("PIN salah.", "gagal")
                kode = 401
        return render_template("masuk.html", peran=peran), kode

    @app.post("/keluar")
    def keluar():
        session.clear()
        return redirect(url_for("beranda"))

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def galat(e):
        pesan = "Halaman tidak ditemukan." if e.code == 404 else e.description
        if request.path.startswith("/api/"):
            return jsonify(error=pesan), e.code
        return render_template("galat.html", pesan=pesan), e.code

    # ---------------------------------------------------------------- panitia

    @app.get("/panitia")
    @perlu("panitia")
    def panitia():
        return render_template(
            "panitia.html", daftar_tiket=sistem.daftar_tiket(), daftar_kunci=sistem.daftar_kunci(),
            kategori=tiket.KATEGORI, hari_ini=hari_ini().isoformat(), isian={},
        )

    @app.post("/panitia/tiket")
    @perlu("panitia")
    def buat_tiket():
        f = request.form
        try:
            tanggal = f.get("tanggal", "")
            id_tiket, _ = sistem.terbitkan(
                f.get("nama", ""), f.get("acara", ""), f.get("kategori", ""), tanggal
            )
        except tiket.FormatSalah as e:
            flash(f"Tiket belum dibuat: {e}.", "gagal")
            return render_template(
                "panitia.html", daftar_tiket=sistem.daftar_tiket(),
                daftar_kunci=sistem.daftar_kunci(), kategori=tiket.KATEGORI,
                hari_ini=hari_ini().isoformat(), isian=f,
            ), 400
        return redirect(url_for("detail_tiket", id_tiket=id_tiket))

    def ambil_tiket(id_tiket):
        return sistem.daftar_tiket(id_tiket) or abort(404)

    @app.get("/panitia/tiket/<id_tiket>")
    @perlu("panitia")
    def detail_tiket(id_tiket):
        return render_template("tiket.html", t=ambil_tiket(id_tiket))

    @app.get("/panitia/tiket/<id_tiket>/qr.png")
    @perlu("panitia")
    def gambar_qr(id_tiket):
        t = ambil_tiket(id_tiket)
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=4)
        qr.add_data(t["token"])
        qr.make(fit=True)
        berkas = io.BytesIO()
        qr.make_image().save(berkas, "PNG")
        berkas.seek(0)
        return send_file(
            berkas, mimetype="image/png", as_attachment="unduh" in request.args,
            download_name=f"tiket-{id_tiket[:8]}.png",
        )

    @app.post("/panitia/kunci/ganti")
    @perlu("panitia")
    def ganti_kunci():
        kid = sistem.ganti_kunci()
        flash(f"Kunci lama dicabut. Kunci baru {kid} sudah aktif.", "sukses")
        return redirect(url_for("panitia"))

    # ---------------------------------------------------------------- petugas

    @app.get("/petugas")
    @perlu("petugas")
    def petugas():
        return render_template("petugas.html")

    @app.post("/api/periksa")
    @perlu("petugas")
    def api_periksa():
        data = request.get_json(silent=True)
        token = data.get("token") if isinstance(data, dict) else None
        token = token.strip() if isinstance(token, str) else ""
        return jsonify(sistem.periksa(token, hari_ini()))

    # --------------------------------------------------------------- simulasi

    @app.get("/simulasi")
    @perlu("panitia", "petugas")
    def simulasi():
        return render_template("simulasi.html")

    @app.post("/api/simulasi/<jenis>")
    @perlu("panitia", "petugas")
    def api_simulasi(jenis):
        if jenis not in serangan.DAFTAR:
            abort(404)
        return jsonify(serangan.jalankan(sistem, jenis, hari_ini()))

    return app


# Vercel mencari variabel bernama `app`. Di laptop, aplikasi dibuat di bawah.
app = create_app() if DI_VERCEL else None

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Sistem tiket digital ECDSA")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--lan", action="store_true", help="bisa dibuka dari HP di jaringan yang sama")
    parser.add_argument("--https", action="store_true", help="HTTPS dengan sertifikat sementara (untuk kamera HP)")
    arg = parser.parse_args()
    aplikasi = create_app()
    aplikasi.config["SESSION_COOKIE_SECURE"] = arg.https
    if any(f"PIN_{p.upper()}" not in os.environ for p in PIN_BAWAAN):
        print("Catatan: memakai PIN bawaan untuk demo (lihat README).")
    aplikasi.run(
        host="0.0.0.0" if arg.lan else "127.0.0.1", port=arg.port, threaded=True,
        ssl_context="adhoc" if arg.https else None,
    )
