"""Ringkasan profil aktif untuk Beranda dan aturan pemicu kartu "Perlu diperhatikan" (berbasis aturan)."""

from core import lingkar_kepala, storage
from core.immunization import (
    BULAN_INI, SUDAH, TINDAK_LANJUT, dose_name, dose_status, load_schedule, next_doses,
)
from core.konten import load_milestones, milestone_for_age, milestone_progress
from core.models import predict_growth
from core.perkembangan import KONSULTASI, evaluate, exact_age
from core.storage import BELUM_TERLIHAT, HILANG
from core.ui import CATEGORY_COLORS, age_parts, date_at_age, format_date, is_over_age

HARI_UKUR_ULANG = 30  # lebih dari ini sejak pengukuran terakhir -> RISK016


def next_dose_text(status, berikutnya, lahir):
    """Waktu dosis berikutnya. status: {id dosis: status tampilan}; berikutnya: hasil next_doses()."""
    if berikutnya:
        usia = berikutnya[0]["usia_bulan"]
        if status[berikutnya[0]["id"]] == BULAN_INI:
            return "Jadwal bulan ini"
        return f"Usia {usia} bulan, sekitar {format_date(date_at_age(lahir, usia))}"
    if all(s == SUDAH for s in status.values()):
        return "Semua dosis di jadwal ini sudah diberikan."
    return "Tidak ada dosis berikutnya di jadwal ini untuk usia si kecil."


def _pertumbuhan(profil, pengukuran):
    """(teks, keterangan, status model atau None) dari pengukuran dengan tanggal terbaru."""
    if not pengukuran:
        return "Belum ada pengukuran", "Catat tinggi badan di halaman Tumbuh.", None
    m = pengukuran[-1]
    umur_hari = (m["tanggal"] - profil["tanggal_lahir"]).days
    tanggal = f"Diukur {format_date(m['tanggal'])}"
    if m["lingkar_kepala_cm"] is not None:
        try:
            kepala = lingkar_kepala.assess(profil["jenis_kelamin"], m["lingkar_kepala_cm"], umur_hari)
            tanggal += f" · lingkar kepala {kepala['kategori']}"
        except ValueError:  # halaman Tumbuh menampilkan masalahnya
            pass
    try:
        hasil = predict_growth(profil["jenis_kelamin"], m["tinggi_cm"], umur_hari)
    except ValueError:  # misalnya tanggal lahir di profil diubah; lihat catatan di pages/pertumbuhan.py
        return "Hasil belum bisa dihitung", f"{tanggal}. Cek datanya di halaman Tumbuh.", None
    return hasil["status_label"].split(" (")[0], tanggal, hasil["status"]


def _milestone(umur_bulan, checklist):
    k = milestone_for_age(load_milestones(), umur_bulan)
    if k is None:
        return "Belum perlu diisi", "Daftar milestone dimulai dari usia 2 bulan."
    progres = milestone_progress(k["per_domain"], checklist.get(k["usia_bulan"], {}))
    terlihat, belum, total = (sum(p[i] for p in progres) for i in (1, 2, 3))
    if not terlihat + belum:
        return "Belum diisi", f"Checklist usia {k['usia_label']}: {total} kemampuan."
    return f"{terlihat} dari {total} sudah terlihat", f"Checklist usia {k['usia_label']}" + (
        f" · {belum} belum terlihat" if belum else "")


def milestone_notice(umur_bulan):
    """Kalimat "N kemampuan ditandai belum terlihat (...)" untuk pop up menu Milestone, atau "" jika tidak ada."""
    # Semua kelompok usia yang sudah dilewati, supaya catatan lama yang belum diperbarui tetap terlihat
    belum = {u: n for u, isi in sorted(storage.get_milestone_checklist().items())
             if u <= umur_bulan and (n := sum(s in (BELUM_TERLIHAT, HILANG) for s in isi.values()))}
    if not belum:
        return ""
    usia = ", ".join(map(str, belum))
    return f"{sum(belum.values())} kemampuan ditandai belum terlihat (checklist usia {usia} bulan)."


def development(profil, hari_ini):
    """Hasil perkembangan anak aktif dari checklist tersimpan, atau None jika umurnya di bawah kelompok pertama."""
    lahir = profil["tanggal_lahir"]
    return evaluate(load_milestones(), storage.get_milestone_checklist(), age_parts(lahir, hari_ini)[0],
                    exact_age((hari_ini - lahir).days))


def development_text(hasil):
    """Satu kalimat ringkas hasil perkembangan untuk kartu di Beranda."""
    if hasil["tingkat"] == KONSULTASI:
        return f"{len(hasil['konsultasi'])} kemampuan sebaiknya dibicarakan dengan tenaga kesehatan."
    total = hasil["terlihat"] + hasil["belum"] + hasil["belum_dicek"]
    if not hasil["terlihat"] + hasil["belum"]:
        return f"Isi checklist usia {hasil['usia_label']} dulu untuk melihat hasilnya."
    teks = f"Checklist usia {hasil['usia_label']}: {hasil['terlihat']} dari {total} sudah terlihat"
    return teks + (f", {hasil['belum_dicek']} belum dicek." if hasil["belum_dicek"] else ".")


def _perhatian(profil, pengukuran, status, tindak_lanjut, hari_ini):
    """[(id materi, ikon, keadaan anak, merah)] menurut urutan prioritas. Merah hanya untuk hasil Pendek/Sangat pendek."""
    hasil = []
    if status in ("Stunted", "Severely Stunted"):
        hasil.append(("RISK012", "📏", "Hasil pengukuran terakhir perlu diperiksa lebih lanjut oleh tenaga kesehatan.", True))
    if tindak_lanjut:
        hasil.append(("RISK018", "💉", f"{tindak_lanjut} dosis ditandai belum diberikan dan usia jadwalnya sudah lewat.", False))
    if not is_over_age(profil["tanggal_lahir"], hari_ini):  # di atas 60 bulan formulir pengukurannya tidak ada
        if not pengukuran:
            hasil.append(("RISK016", "📅", "Belum ada pengukuran yang tercatat.", False))
        elif (hari_ini - pengukuran[-1]["tanggal"]).days > HARI_UKUR_ULANG:
            hari = (hari_ini - pengukuran[-1]["tanggal"]).days
            hasil.append(("RISK016", "📅", f"Pengukuran terakhir sudah {hari} hari yang lalu.", False))
    return hasil


def summary(profil, hari_ini):
    """(baris untuk child_dashboard(), daftar "Perlu diperhatikan") dari data tersimpan."""
    lahir = profil["tanggal_lahir"]
    umur_bulan = age_parts(lahir, hari_ini)[0]
    pengukuran = storage.get_measurements()
    checklist = storage.get_milestone_checklist()
    catatan = storage.get_immunizations()

    tumbuh, ket_tumbuh, status_tumbuh = _pertumbuhan(profil, pengukuran)

    jadwal = load_schedule()
    status = {d["id"]: dose_status(d, umur_bulan, (hari_ini - lahir).days, catatan) for d in jadwal}
    berikutnya = next_doses(jadwal, status)
    tindak_lanjut = list(status.values()).count(TINDAK_LANJUT)
    kapan = next_dose_text(status, berikutnya, lahir)
    ket_dosis = f"{tindak_lanjut} dosis perlu tindak lanjut"
    if berikutnya:
        ket_dosis = f"{kapan} · {ket_dosis}"

    baris = [
        ("📏", CATEGORY_COLORS["Pertumbuhan"], "Tinggi menurut umur", tumbuh, ket_tumbuh),
        ("💉", CATEGORY_COLORS["Imunisasi"], "Imunisasi berikutnya",
         ", ".join(dose_name(d) for d in berikutnya) or kapan, ket_dosis),
        ("🧩", CATEGORY_COLORS["Perkembangan"], "Milestone", *_milestone(umur_bulan, checklist)),
    ]
    return baris, _perhatian(profil, pengukuran, status_tumbuh, tindak_lanjut, hari_ini)
