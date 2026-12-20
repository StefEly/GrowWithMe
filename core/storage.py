"""Penyimpanan profil anak, pengukuran, catatan imunisasi, dan checklist milestone.

Mode lokal (bawaan): satu file data/profil.json, hanya bisa dibuka dari komputer yang menjalankan aplikasi.
Mode publik (lihat public_mode()): hanya st.session_state, terpisah per pengunjung, tidak pernah menyentuh disk.

Isi file (versi 2, paling banyak MAKS_ANAK anak):
{
  "versi": 2,
  "aktif": "<id anak yang terakhir dipilih>",
  "anak": [<data anak>, ...]
}

Data satu anak:
{
  "id": str,
  "foto": "<nama file di data/foto/>" | null,
  "profil": {"nama": str, "tanggal_lahir": "YYYY-MM-DD", "jenis_kelamin": "laki-laki" | "perempuan"} | null,
  "pengukuran": [{"id": str, "tanggal": "YYYY-MM-DD", "tinggi_cm": float, "berat_kg": float | null,
                  "lingkar_kepala_cm": float | null}],
  "imunisasi": {"<id dosis, misalnya IMN01>": {"status": "sudah" | "belum", "tanggal": "YYYY-MM-DD" | null}},
  "milestone": {
    "checklist": {"<usia kelompok, misalnya 18>": {"<teks milestone>": "terlihat" | "belum" | "hilang"}},
    "riwayat": [{"tanggal": "YYYY-MM-DD", "usia_bulan": int, "terlihat": int, "belum": int, "total": int, "hasil": str}]
  }
}

Foto profil (JPEG kecil dari core/foto.py) disimpan terpisah: data/foto/<id anak>.jpg dalam mode lokal, atau
st.session_state[FOTO_KEY] dalam mode publik.

Dosis yang belum diisi orang tua ("Belum tercatat") tidak ada di "imunisasi"; milestone yang belum diisi tidak ada
di "checklist"; pengukuran lama tidak punya "lingkar_kepala_cm". Kompatibel dengan file lama: field yang tidak ada
dianggap kosong, dan catatan imunisasi tanpa "status" (dulu berupa centang) dibaca sebagai "sudah".

File versi 1 berisi data satu anak langsung, tanpa "versi", "aktif", dan "anak". File itu dibaca sebagai satu anak dan
baru ditulis ulang saat ada data yang disimpan; aslinya disalin dulu ke profil.sebelum-multi-anak.json.

Semua fungsi selain get_children(), set_active(), add_child(), dan delete_child() bekerja pada anak yang aktif. Anak aktif
berlaku per sesi browser, supaya tab yang menampilkan anak lain tidak menulis ke anak yang salah.

"hasil" adalah kesimpulan saat check-in itu disimpan (lihat core/perkembangan.py), hanya untuk riwayat; check-in lama
tidak memilikinya. "belum" di riwayat juga menghitung yang "hilang".

Selain itu hanya data mentah yang disimpan. Umur, status, dan Z-Score dihitung ulang saat ditampilkan,
sehingga tetap benar jika tanggal lahir atau jenis kelamin di profil diperbaiki.
"""

import copy
import json
import os
import shutil
import time
import uuid
from datetime import date, datetime
from pathlib import Path

import streamlit as st

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "profil.json"
SESSION_KEY = "gwm_data"
FOTO_KEY = "gwm_foto"  # {id anak: isi JPEG}, hanya mode publik
MAKS_ANAK = 5
ID_LAMA = "anak-1"  # id untuk file versi 1; harus tetap, karena file itu bisa dibaca berkali-kali sebelum ditulis ulang
# Keadaan halaman yang berisi data anak tertentu, dibuang saat anak aktif berganti
KEADAAN_ANAK = ("ms_", "imun_", "wippy_", "pengukuran_terakhir", "ukur_")

# Status dosis yang disimpan
DOSIS_SUDAH, DOSIS_BELUM = "sudah", "belum"
# Status milestone yang disimpan
TERLIHAT, BELUM_TERLIHAT = "terlihat", "belum"
HILANG = "hilang"  # belum terlihat sekarang, padahal dulu sudah bisa


class AnakTidakAda(OSError):
    """Anak yang sedang dibuka sudah dihapus, misalnya dari tab lain."""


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


def _anak_baru(id_anak=None):
    return {
        "id": id_anak or uuid.uuid4().hex, "foto": None, "profil": None, "pengukuran": [], "imunisasi": {},
        "milestone": {"checklist": {}, "riwayat": []},
    }


def _lengkapi(mentah, id_anak):
    """Data satu anak dengan semua field. Melempar error jika isinya rusak, sebelum ada halaman yang digambar."""
    anak = {**_anak_baru(id_anak), **mentah, "imunisasi": mentah.get("imunisasi") or {}}
    anak["milestone"] = {"checklist": {}, "riwayat": [], **(mentah.get("milestone") or {})}
    for tanggal in [p["tanggal"] for p in mentah["pengukuran"]] + (
        [mentah["profil"]["tanggal_lahir"]] if mentah["profil"] else []
    ):
        date.fromisoformat(tanggal)
    return anak


def _normal(mentah):
    """Data versi 2 dari isi file atau session, termasuk yang masih versi 1."""
    if "anak" in mentah:
        anak = [_lengkapi(a, a["id"]) for a in mentah["anak"]]
    else:
        anak = [_lengkapi(mentah, ID_LAMA)]
        if not any(anak[0][k] for k in ("profil", "pengukuran", "imunisasi")) and not mentah.get("milestone"):
            anak = []
    ids = [a["id"] for a in anak]
    aktif = mentah.get("aktif")
    return {"versi": 2, "aktif": aktif if aktif in ids else (ids[0] if ids else None), "anak": anak}


def _read():
    """Semua data; "aktif" mengikuti pilihan di sesi ini selama anaknya masih ada."""
    if public_mode():
        # Salinan, supaya data di session baru berubah lewat _write(), sama seperti membaca file
        return _normal(copy.deepcopy(st.session_state.get(SESSION_KEY)) or {"anak": []})
    _tolak_akses_luar()
    if not DATA_PATH.exists():
        return _normal({"anak": []})
    try:
        data = _normal(json.loads(DATA_PATH.read_text(encoding="utf-8")))
    except (ValueError, KeyError, TypeError, AttributeError):  # ValueError mencakup JSON, UTF-8, dan tanggal yang rusak
        # Simpan file yang rusak sebagai cadangan, jangan ditimpa
        backup = DATA_PATH.with_name(f"profil.rusak-{datetime.now():%Y%m%d-%H%M%S}.json")
        DATA_PATH.replace(backup)
        st.warning(f"Data tersimpan tidak bisa dibaca. File lama disimpan sebagai {backup.name}.")
        return _normal({"anak": []})
    sesi = st.session_state.get(SESSION_KEY, {}).get("aktif")
    if any(a["id"] == sesi for a in data["anak"]):
        data["aktif"] = sesi
    return data


def _cadangkan_versi_1():
    """Salin file versi 1 sebelum pertama kali ditimpa dengan format versi 2. Cadangan yang sudah ada tidak ditimpa."""
    if not DATA_PATH.exists():
        return
    lama = DATA_PATH.read_bytes()
    if "anak" in json.loads(lama):
        return
    tujuan = DATA_PATH.with_name("profil.sebelum-multi-anak.json")
    if tujuan.exists():
        if tujuan.read_bytes() == lama:
            return
        tujuan = DATA_PATH.with_name(f"profil.sebelum-multi-anak-{datetime.now():%Y%m%d-%H%M%S-%f}.json")
    shutil.copyfile(DATA_PATH, tujuan)


def _write(data):
    if public_mode():
        st.session_state[SESSION_KEY] = data
        return
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    _cadangkan_versi_1()
    tmp = DATA_PATH.with_suffix(".tmp")
    isi = json.dumps(data, ensure_ascii=False, indent=2)

    def tulis():
        tmp.write_text(isi, encoding="utf-8")
        os.replace(tmp, DATA_PATH)

    _coba_lagi(tulis)
    st.session_state[SESSION_KEY] = data


# ---------------------------------------------------------------- foto profil
def _foto_path(nama):
    return DATA_PATH.parent / "foto" / nama


def _coba_lagi(aksi):
    """Jalankan aksi pada file, diulang sebentar jika sedang dikunci (misalnya oleh OneDrive)."""
    for sisa in range(4, -1, -1):
        try:
            return aksi()
        except PermissionError:
            if sisa == 0:
                raise
            time.sleep(0.1)


def _tulis_foto(anak, isi):
    """Simpan isi JPEG dan tandai di data anak. Data anaknya sendiri belum ditulis."""
    if public_mode():
        st.session_state.setdefault(FOTO_KEY, {})[anak["id"]] = isi
    else:
        path = _foto_path(f"{anak['id']}.jpg")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")

        def tulis():
            tmp.write_bytes(isi)
            os.replace(tmp, path)

        _coba_lagi(tulis)
    anak["foto"] = f"{anak['id']}.jpg"


def _buang_foto(id_anak):
    if public_mode():
        st.session_state.get(FOTO_KEY, {}).pop(id_anak, None)
    else:
        _coba_lagi(lambda: _foto_path(f"{id_anak}.jpg").unlink(missing_ok=True))


def _baca_foto(anak):
    if not anak.get("foto"):
        return None
    if public_mode():
        return st.session_state.get(FOTO_KEY, {}).get(anak["id"])
    try:
        return _foto_path(Path(anak["foto"]).name).read_bytes()
    except OSError:  # filenya dipindahkan atau dihapus dari luar aplikasi
        return None


def _tulis_dengan_foto(data, anak, foto):
    """_write(), didahului menyimpan foto jika ada. Jika datanya gagal ditulis, foto kembali seperti semula."""
    lama = _baca_foto(anak) if foto is not None else None
    if foto is not None:
        _tulis_foto(anak, foto)
    try:
        _write(data)
    except OSError:
        if lama is not None:
            _tulis_foto(anak, lama)
        elif foto is not None:
            _buang_foto(anak["id"])
        raise


def get_photo(id_anak):
    """Isi JPEG foto profil, atau None jika tidak ada."""
    anak = _cari(_data(), id_anak)
    return _baca_foto(anak) if anak else None


def save_photo(isi):
    """Pasang atau ganti foto anak aktif. isi: hasil foto.process_photo()."""
    data, anak = _untuk_diubah()
    _tulis_dengan_foto(data, anak, isi)


def delete_photo():
    """Hapus foto anak aktif."""
    data, anak = _untuk_diubah()
    _buang_foto(anak["id"])
    anak["foto"] = None
    _write(data)


def _data():
    data = st.session_state.get(SESSION_KEY)
    if data is None:
        data = st.session_state[SESSION_KEY] = _read()
    elif "anak" not in data:  # sesi yang dibuka sebelum aplikasi mendukung beberapa anak
        data = st.session_state[SESSION_KEY] = _normal(data)
    return data


def _cari(data, id_anak):
    return next((a for a in data["anak"] if a["id"] == id_anak), None)


def _aktif():
    """Data anak aktif untuk dibaca; kosong jika belum ada anak."""
    data = _data()
    return _cari(data, data["aktif"]) or _anak_baru()


def _untuk_diubah():
    """(semua data, data anak aktif) yang dibaca ulang dari file, supaya perubahan dari tab lain tidak tertimpa."""
    di_layar = _data()["aktif"]
    data = _read()
    if di_layar is None and not data["anak"]:
        data["anak"].append(_anak_baru())
        data["aktif"] = data["anak"][0]["id"]
    elif data["aktif"] != di_layar:  # jangan menulis ke anak lain yang tidak sedang dilihat orang tua
        st.session_state[SESSION_KEY] = data
        _buang_keadaan()
        raise AnakTidakAda("Profil anak ini berubah di tab lain, jadi data barusan belum disimpan. Cek dulu anak yang dipilih, ya.")
    return data, _cari(data, data["aktif"])


def _buang_keadaan():
    for kunci in [k for k in st.session_state if str(k).startswith(KEADAAN_ANAK)]:
        del st.session_state[kunci]


def get_children():
    """Semua anak yang punya profil: [{"id", "nama", "tanggal_lahir" (date), "jenis_kelamin"}], urut penambahan."""
    return [
        {"id": a["id"], **a["profil"], "tanggal_lahir": date.fromisoformat(a["profil"]["tanggal_lahir"])}
        for a in _data()["anak"] if a["profil"]
    ]


def active_id():
    return _data()["aktif"]


def set_active(id_anak):
    """Pindah ke anak lain. Pilihan ini juga dipakai saat aplikasi dibuka lagi."""
    data = _read()
    if _cari(data, id_anak) is None:
        st.session_state[SESSION_KEY] = data
        return
    data["aktif"] = id_anak
    _buang_keadaan()
    try:
        _write(data)
    except OSError:  # pilihannya tetap berlaku di sesi ini
        st.session_state[SESSION_KEY] = data


def add_child(nama, tanggal_lahir, jenis_kelamin, foto=None):
    """Tambah anak baru dan jadikan aktif. Mengembalikan id-nya. foto: hasil foto.process_photo() atau None."""
    data = _read()
    if len(data["anak"]) >= MAKS_ANAK:
        raise ValueError(f"Paling banyak {MAKS_ANAK} anak.")
    anak = _anak_baru()
    anak["profil"] = _profil(nama, tanggal_lahir, jenis_kelamin)
    data["anak"].append(anak)
    data["aktif"] = anak["id"]
    _tulis_dengan_foto(data, anak, foto)
    _buang_keadaan()
    return anak["id"]


def delete_child(id_anak):
    """Hapus satu anak beserta foto dan semua catatannya. Jika ia sedang aktif, anak pertama yang tersisa menjadi aktif."""
    data = _read()
    _buang_foto(id_anak)  # lebih dulu: jika fotonya gagal dihapus, anaknya tetap ada dan bisa dicoba lagi
    data["anak"] = [a for a in data["anak"] if a["id"] != id_anak]
    if data["aktif"] == id_anak:
        data["aktif"] = data["anak"][0]["id"] if data["anak"] else None
    _write(data)
    _buang_keadaan()


def _profil(nama, tanggal_lahir, jenis_kelamin):
    return {"nama": nama, "tanggal_lahir": tanggal_lahir.isoformat(), "jenis_kelamin": jenis_kelamin}


def get_profile():
    """Profil anak (tanggal_lahir sebagai date), atau None jika belum diisi."""
    profil = _aktif()["profil"]
    if profil is None:
        return None
    return {**profil, "tanggal_lahir": date.fromisoformat(profil["tanggal_lahir"])}


def save_profile(nama, tanggal_lahir, jenis_kelamin, foto=None):
    """Simpan profil anak aktif, atau anak pertama jika belum ada. foto=None: foto yang ada tidak berubah."""
    data, anak = _untuk_diubah()
    anak["profil"] = _profil(nama, tanggal_lahir, jenis_kelamin)
    _tulis_dengan_foto(data, anak, foto)


def get_measurements():
    """Riwayat pengukuran (tanggal sebagai date), urut dari yang paling lama."""
    rows = [{"lingkar_kepala_cm": None, **m, "tanggal": date.fromisoformat(m["tanggal"])} for m in _aktif()["pengukuran"]]
    return sorted(rows, key=lambda m: m["tanggal"])


def add_measurement(tanggal, tinggi_cm, berat_kg=None, lingkar_kepala_cm=None):
    data, anak = _untuk_diubah()
    baru = {
        "id": uuid.uuid4().hex,
        "tanggal": tanggal.isoformat(),
        "tinggi_cm": tinggi_cm,
        "berat_kg": berat_kg,
        "lingkar_kepala_cm": lingkar_kepala_cm,
    }
    anak["pengukuran"].append(baru)
    _write(data)
    return baru["id"]


def delete_measurement(measurement_id):
    data, anak = _untuk_diubah()
    anak["pengukuran"] = [m for m in anak["pengukuran"] if m["id"] != measurement_id]
    _write(data)


def get_immunizations():
    """Dosis yang sudah diisi orang tua: {id dosis: {"status": "sudah" | "belum", "tanggal": date | None}}."""
    return {
        kode: {
            "status": c.get("status", DOSIS_SUDAH),  # format lama: centang tanpa status
            "tanggal": date.fromisoformat(c["tanggal"]) if c.get("tanggal") else None,
        }
        for kode, c in _aktif()["imunisasi"].items()
    }


def set_immunization(dose_id, status, tanggal=None):
    """Simpan status satu dosis. status=None mengembalikannya ke "Belum tercatat"; tanggal hanya untuk "sudah"."""
    data, anak = _untuk_diubah()
    if status is None:
        anak["imunisasi"].pop(dose_id, None)
    else:
        tanggal = tanggal.isoformat() if tanggal and status == DOSIS_SUDAH else None
        anak["imunisasi"][dose_id] = {"status": status, "tanggal": tanggal}
    _write(data)


def get_milestone_checklist():
    """{usia kelompok (int): {teks milestone: "terlihat" | "belum" | "hilang"}}; yang belum diisi tidak ada."""
    return {int(usia): isi for usia, isi in _aktif()["milestone"]["checklist"].items()}


def get_checkins():
    """Riwayat check-in milestone (tanggal sebagai date), dari yang paling baru."""
    riwayat = _aktif()["milestone"]["riwayat"]
    riwayat = [{**r, "tanggal": date.fromisoformat(r["tanggal"])} for r in riwayat]
    return sorted(riwayat, key=lambda r: (r["tanggal"], r["usia_bulan"]), reverse=True)


def save_checkin(usia_bulan, jawaban, total, tanggal, hasil=None):
    """Simpan checklist satu kelompok usia dan catat check-in-nya.

    Check-in kedua pada tanggal dan kelompok usia yang sama menggantikan yang pertama. Jika semua jawaban
    dikosongkan, check-in tanggal itu dihapus. hasil: tingkat kesimpulan dari perkembangan.evaluate() untuk riwayat.
    """
    data, anak = _untuk_diubah()
    milestone = anak["milestone"]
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
