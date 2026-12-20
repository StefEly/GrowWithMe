"""Penyimpanan profil anak, pengukuran, catatan imunisasi, dan checklist milestone.

Mode lokal (bawaan): satu file data/profil.json, hanya bisa dibuka dari komputer yang menjalankan aplikasi.
Mode publik (lihat public_mode()): hanya st.session_state, terpisah per pengunjung, tidak pernah menyentuh disk.

Isi file:
{
  "profil": {"nama": str, "tanggal_lahir": "YYYY-MM-DD", "jenis_kelamin": "laki-laki" | "perempuan"} | null,
  "pengukuran": [{"id": str, "tanggal": "YYYY-MM-DD", "tinggi_cm": float, "berat_kg": float | null,
                  "lingkar_kepala_cm": float | null}],
  "imunisasi": {"<id dosis, misalnya IMN01>": {"status": "sudah" | "belum", "tanggal": "YYYY-MM-DD" | null}},
  "milestone": {
    "checklist": {"<usia kelompok, misalnya 18>": {"<teks milestone>": "terlihat" | "belum" | "hilang"}},
    "riwayat": [{"tanggal": "YYYY-MM-DD", "usia_bulan": int, "terlihat": int, "belum": int, "total": int, "hasil": str}]
  }
}

Dosis yang belum diisi orang tua ("Belum tercatat") tidak ada di "imunisasi"; milestone yang belum diisi tidak ada
di "checklist"; pengukuran lama tidak punya "lingkar_kepala_cm". Kompatibel dengan file lama: field yang tidak ada dianggap kosong, dan catatan imunisasi tanpa
"status" (dulu berupa centang) dibaca sebagai "sudah".

"hasil" adalah kesimpulan saat check-in itu disimpan (lihat core/perkembangan.py), hanya untuk riwayat; check-in lama
tidak memilikinya. "belum" di riwayat juga menghitung yang "hilang".

Selain itu hanya data mentah yang disimpan. Umur, status, dan Z-Score dihitung ulang saat ditampilkan,
sehingga tetap benar jika tanggal lahir atau jenis kelamin di profil diperbaiki.
"""

import copy
import json
import os
import time
import uuid
from datetime import date, datetime
from pathlib import Path

import streamlit as st

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "profil.json"
SESSION_KEY = "gwm_data"

# Status dosis yang disimpan
DOSIS_SUDAH, DOSIS_BELUM = "sudah", "belum"
# Status milestone yang disimpan
TERLIHAT, BELUM_TERLIHAT = "terlihat", "belum"
HILANG = "hilang"  # belum terlihat sekarang, padahal dulu sudah bisa


def public_mode():
    """True jika secrets berisi PUBLIC_MODE = true atau variabel lingkungan GWM_PUBLIC_MODE=1."""
    if os.environ.get("GWM_PUBLIC_MODE") == "1":
        return True
    # load_if_toml_exists() tidak melempar error jika secrets.toml tidak ada, berbeda dengan st.secrets.get()
    return st.secrets.load_if_toml_exists() and str(st.secrets.get("PUBLIC_MODE", "")).lower() in ("true", "1")


def _tolak_akses_luar():
    """Mode lokal memakai satu file untuk semua orang, jadi hanya boleh dibuka dari komputer ini (localhost).

    Juga menjadi pengaman jika aplikasi di-deploy tetapi PUBLIC_MODE lupa diisi.
    """
    if st.context.ip_address is not None:  # None untuk localhost
        st.error(
            "Aplikasi ini sedang berjalan dalam mode lokal, jadi hanya bisa dibuka dari komputer yang menjalankannya. "
            "Untuk versi publik, isi PUBLIC_MODE = true di Secrets."
        )
        st.stop()


def _kosong():
    return {"profil": None, "pengukuran": [], "imunisasi": {}, "milestone": {"checklist": {}, "riwayat": []}}


def _read():
    if public_mode():
        # Salinan, supaya data di session baru berubah lewat _write(), sama seperti membaca file
        return copy.deepcopy(st.session_state.get(SESSION_KEY)) or _kosong()
    _tolak_akses_luar()
    if not DATA_PATH.exists():
        return _kosong()
    try:
        data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        # Tanggal yang rusak diketahui di sini, bukan saat halaman sedang digambar
        for tanggal in [p["tanggal"] for p in data["pengukuran"]] + (
            [data["profil"]["tanggal_lahir"]] if data["profil"] else []
        ):
            date.fromisoformat(tanggal)
        return {
            "profil": data["profil"],
            "pengukuran": data["pengukuran"],
            "imunisasi": data.get("imunisasi") or {},
            "milestone": {**_kosong()["milestone"], **(data.get("milestone") or {})},
        }
    except (ValueError, KeyError, TypeError):  # ValueError mencakup JSON, UTF-8, dan tanggal yang rusak
        # Simpan file yang rusak sebagai cadangan, jangan ditimpa
        backup = DATA_PATH.with_name(f"profil.rusak-{datetime.now():%Y%m%d-%H%M%S}.json")
        DATA_PATH.replace(backup)
        st.warning(f"Data tersimpan tidak bisa dibaca. File lama disimpan sebagai {backup.name}.")
        return _kosong()


def _write(data):
    if public_mode():
        st.session_state[SESSION_KEY] = data
        return
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA_PATH.with_suffix(".tmp")
    isi = json.dumps(data, ensure_ascii=False, indent=2)
    for sisa in range(4, -1, -1):
        try:
            tmp.write_text(isi, encoding="utf-8")
            os.replace(tmp, DATA_PATH)
            break
        except PermissionError:  # file sedang dikunci sebentar, misalnya oleh OneDrive atau tab lain
            if sisa == 0:
                raise
            time.sleep(0.1)
    st.session_state[SESSION_KEY] = data


def _data():
    if SESSION_KEY not in st.session_state:
        st.session_state[SESSION_KEY] = _read()
    return st.session_state[SESSION_KEY]


def get_profile():
    """Profil anak (tanggal_lahir sebagai date), atau None jika belum diisi."""
    profil = _data()["profil"]
    if profil is None:
        return None
    return {**profil, "tanggal_lahir": date.fromisoformat(profil["tanggal_lahir"])}


def save_profile(nama, tanggal_lahir, jenis_kelamin):
    data = _read()  # baca ulang dari file supaya perubahan dari tab lain tidak tertimpa
    data["profil"] = {
        "nama": nama,
        "tanggal_lahir": tanggal_lahir.isoformat(),
        "jenis_kelamin": jenis_kelamin,
    }
    _write(data)


def get_measurements():
    """Riwayat pengukuran (tanggal sebagai date), urut dari yang paling lama."""
    rows = [{"lingkar_kepala_cm": None, **m, "tanggal": date.fromisoformat(m["tanggal"])} for m in _data()["pengukuran"]]
    return sorted(rows, key=lambda m: m["tanggal"])


def add_measurement(tanggal, tinggi_cm, berat_kg=None, lingkar_kepala_cm=None):
    data = _read()
    baru = {
        "id": uuid.uuid4().hex,
        "tanggal": tanggal.isoformat(),
        "tinggi_cm": tinggi_cm,
        "berat_kg": berat_kg,
        "lingkar_kepala_cm": lingkar_kepala_cm,
    }
    data["pengukuran"].append(baru)
    _write(data)
    return baru["id"]


def delete_measurement(measurement_id):
    data = _read()
    data["pengukuran"] = [m for m in data["pengukuran"] if m["id"] != measurement_id]
    _write(data)


def get_immunizations():
    """Dosis yang sudah diisi orang tua: {id dosis: {"status": "sudah" | "belum", "tanggal": date | None}}."""
    # .get: session yang dibuka sebelum field ini ada masih memegang data tanpa "imunisasi"
    return {
        kode: {
            "status": c.get("status", DOSIS_SUDAH),  # format lama: centang tanpa status
            "tanggal": date.fromisoformat(c["tanggal"]) if c.get("tanggal") else None,
        }
        for kode, c in _data().get("imunisasi", {}).items()
    }


def set_immunization(dose_id, status, tanggal=None):
    """Simpan status satu dosis. status=None mengembalikannya ke "Belum tercatat"; tanggal hanya untuk "sudah"."""
    data = _read()
    if status is None:
        data["imunisasi"].pop(dose_id, None)
    else:
        tanggal = tanggal.isoformat() if tanggal and status == DOSIS_SUDAH else None
        data["imunisasi"][dose_id] = {"status": status, "tanggal": tanggal}
    _write(data)


def get_milestone_checklist():
    """{usia kelompok (int): {teks milestone: "terlihat" | "belum" | "hilang"}}; yang belum diisi tidak ada."""
    return {int(usia): isi for usia, isi in _data().get("milestone", {}).get("checklist", {}).items()}


def get_checkins():
    """Riwayat check-in milestone (tanggal sebagai date), dari yang paling baru."""
    riwayat = _data().get("milestone", {}).get("riwayat", [])
    riwayat = [{**r, "tanggal": date.fromisoformat(r["tanggal"])} for r in riwayat]
    return sorted(riwayat, key=lambda r: (r["tanggal"], r["usia_bulan"]), reverse=True)


def save_checkin(usia_bulan, jawaban, total, tanggal, hasil=None):
    """Simpan checklist satu kelompok usia dan catat check-in-nya.

    Check-in kedua pada tanggal dan kelompok usia yang sama menggantikan yang pertama. Jika semua jawaban
    dikosongkan, check-in tanggal itu dihapus. hasil: tingkat kesimpulan dari perkembangan.evaluate() untuk riwayat.
    """
    data = _read()
    milestone = data["milestone"]
    milestone["checklist"][str(usia_bulan)] = jawaban
    hari = tanggal.isoformat()
    milestone["riwayat"] = [
        r for r in milestone["riwayat"] if (r["tanggal"], r["usia_bulan"]) != (hari, usia_bulan)
    ]
    if hasil:  # kesimpulannya berlaku untuk seluruh checklist, jadi check-in lain di tanggal ini ikut diperbarui
        for r in milestone["riwayat"]:
            if r["tanggal"] == hari:
                r["hasil"] = hasil
    if jawaban:
        isi = list(jawaban.values())
        milestone["riwayat"].append({
            "tanggal": hari, "usia_bulan": usia_bulan, "terlihat": isi.count(TERLIHAT),
            "belum": isi.count(BELUM_TERLIHAT) + isi.count(HILANG), "total": total,
            **({"hasil": hasil} if hasil else {}),
        })
    _write(data)
