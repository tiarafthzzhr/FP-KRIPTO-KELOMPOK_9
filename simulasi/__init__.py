"""Simulasi di terminal. Contoh: python -m simulasi.nonce_berulang"""

import json
from pathlib import Path

FOLDER_HASIL = Path(__file__).parent.parent / "hasil"


def simpan(nama, data):
    FOLDER_HASIL.mkdir(exist_ok=True)
    berkas = FOLDER_HASIL / f"{nama}.json"
    berkas.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nHasil disimpan di {berkas.relative_to(FOLDER_HASIL.parent)}")
