"""
growth_predictor.py — Modul prediksi status Tinggi Badan menurut Umur (H/A) untuk GrowWithMe!

Modul ini tidak bergantung pada framework apa pun. Bisa dipanggil dari:
- REST API lokal (Flask/FastAPI), jika diizinkan dosen
- skrip Python biasa / command line
- pengujian (unit test)

File yang dibutuhkan (hasil notebook model_experiments.ipynb, ada di folder Notebook/):
- model_rf_who_ha.joblib       : model Exp5 (Random Forest + HAZ_WHO)
- who_lhfa_0_5_lms_backend.csv : tabel LMS WHO length/height-for-age 0–60 bulan
- model_metadata.json          : fitur, encoding gender, offset umur, urutan kelas

Contoh pemakaian:
    from growth_predictor import GrowthPredictor
    predictor = GrowthPredictor("Notebook")
    hasil = predictor.predict(gender="laki-laki", age_month=18, height_cm=76.0)
"""

import json
import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

DAYS_PER_MONTH = 30.4375  # 365.25 / 12

# Batas wajar input. Di luar rentang ini, input ditolak supaya model tidak menebak.
AGE_MIN_MONTH, AGE_MAX_MONTH = 0, 60
HEIGHT_MIN_CM, HEIGHT_MAX_CM = 38.0, 130.0
HAZ_PLAUSIBLE_LIMIT = 6.0  # WHO: |Z| > 6 dianggap tidak masuk akal (kemungkinan salah ukur/input)

DISCLAIMER = (
    "Hasil ini adalah alat bantu pemantauan, bukan diagnosis medis. "
    "Untuk penilaian yang tepat, konsultasikan dengan tenaga kesehatan "
    "(posyandu, puskesmas, atau dokter anak)."
)

# Teks untuk orang tua: ramah, tidak menakut-nakuti, dan memberi langkah yang jelas
STATUS_INFO = {
    "Normal": {
        "label": "Normal",
        "pesan": "Tinggi badan anak sesuai dengan standar untuk usianya. "
                 "Teruskan pemantauan rutin setiap bulan.",
    },
    "Stunted": {
        "label": "Pendek (stunted)",
        "pesan": "Tinggi badan anak berada di bawah standar untuk usianya. "
                 "Sebaiknya periksakan anak ke posyandu atau puskesmas untuk penilaian lebih lanjut.",
    },
    "Severely Stunted": {
        "label": "Sangat pendek (severely stunted)",
        "pesan": "Tinggi badan anak jauh di bawah standar untuk usianya. "
                 "Disarankan segera memeriksakan anak ke puskesmas atau dokter anak.",
    },
}

GENDER_ALIASES = {
    0: 0, "0": 0, "perempuan": 0, "p": 0, "female": 0, "f": 0,
    1: 1, "1": 1, "laki-laki": 1, "laki laki": 1, "l": 1, "male": 1, "m": 1,
}


class InputError(ValueError):
    """Input tidak valid. Pesannya aman untuk ditampilkan ke pengguna."""


class GrowthPredictor:
    def __init__(self, artifact_dir="."):
        artifact_dir = Path(artifact_dir)
        self.model = joblib.load(artifact_dir / "model_rf_who_ha.joblib")
        # Satu permintaan = satu anak. Paralelisme (n_jobs=-1) justru memperlambat prediksi tunggal
        # karena biaya menyalakan banyak thread lebih besar dari pekerjaannya.
        if hasattr(self.model, "n_jobs"):
            self.model.n_jobs = 1
        lms = pd.read_csv(artifact_dir / "who_lhfa_0_5_lms_backend.csv")
        # Simpan tabel per (sex, measure) sebagai array numpy supaya tidak memfilter DataFrame setiap permintaan
        self.lms_tables = {
            key: {c: grp.sort_values("Month")[c].to_numpy(dtype=float) for c in ["Month", "L", "M", "S"]}
            for key, grp in lms.groupby(["sex", "measure"])
        }
        with open(artifact_dir / "model_metadata.json", encoding="utf-8") as f:
            self.meta = json.load(f)
        self.features = self.meta["features"]          # ["Gender", "Age (Month)", "Height", "HAZ_WHO"]
        self.age_offset = float(self.meta["age_offset_months"])

    # ------------------------------------------------------------------ validasi
    @staticmethod
    def _parse_gender(gender):
        key = gender.strip().lower() if isinstance(gender, str) else gender
        if key not in GENDER_ALIASES:
            raise InputError("Jenis kelamin harus 'laki-laki' atau 'perempuan'.")
        return GENDER_ALIASES[key]

    @staticmethod
    def _parse_number(value, name):
        try:
            value = float(value)
        except (TypeError, ValueError):
            raise InputError(f"{name} harus berupa angka.")
        if math.isnan(value) or math.isinf(value):
            raise InputError(f"{name} harus berupa angka.")
        return value

    def _parse_age(self, age_month, age_days):
        """Mengembalikan (umur bulan penuh untuk fitur model, umur persis dalam bulan, offset)."""
        if age_days is not None:
            days = self._parse_number(age_days, "Umur (hari)")
            if days < 0:
                raise InputError("Umur tidak boleh negatif.")
            exact = days / DAYS_PER_MONTH
            whole, offset = math.floor(exact), 0.0  # umur persis tersedia: tidak perlu offset
        elif age_month is not None:
            whole = self._parse_number(age_month, "Umur (bulan)")
            if whole != int(whole):
                raise InputError("Umur dalam bulan harus bilangan bulat (bulan penuh), atau kirim umur dalam hari.")
            whole, exact, offset = int(whole), int(whole), self.age_offset
        else:
            raise InputError("Umur anak wajib diisi.")
        if not AGE_MIN_MONTH <= whole <= AGE_MAX_MONTH:
            raise InputError("Fitur ini hanya untuk anak usia 0–60 bulan.")
        return whole, exact, offset

    # ------------------------------------------------------------------ WHO
    def who_haz(self, gender, age_exact_month, height_cm, offset=0.0):
        """Z-Score H/A menurut WHO (rumus LMS). < 24 bulan: tabel panjang badan; >= 24: tinggi badan."""
        sex = "girls" if gender == 0 else "boys"
        measure = "length" if age_exact_month < 24 else "height"
        t = self.lms_tables[(sex, measure)]
        age = min(max(age_exact_month + offset, 0.0), 60.0)
        L = float(np.interp(age, t["Month"], t["L"]))
        M = float(np.interp(age, t["Month"], t["M"]))
        S = float(np.interp(age, t["Month"], t["S"]))
        if L == 0:
            return math.log(height_cm / M) / S
        return ((height_cm / M) ** L - 1) / (L * S)

    @staticmethod
    def who_status(z):
        if z < -3:
            return "Severely Stunted"
        if z < -2:
            return "Stunted"
        return "Normal"

    # ------------------------------------------------------------------ prediksi
    def predict(self, gender, height_cm, age_month=None, age_days=None):
        """
        Parameter:
            gender    : 'laki-laki' / 'perempuan' (atau 1 / 0)
            height_cm : tinggi/panjang badan dalam cm
            age_month : umur dalam bulan penuh (0–60), ATAU
            age_days  : umur dalam hari (lebih akurat, disarankan jika tanggal lahir diketahui)
        Mengembalikan dict yang siap dikirim sebagai JSON.
        """
        g = self._parse_gender(gender)
        h = self._parse_number(height_cm, "Tinggi badan")
        if not HEIGHT_MIN_CM <= h <= HEIGHT_MAX_CM:
            raise InputError(f"Tinggi badan harus antara {HEIGHT_MIN_CM:g} dan {HEIGHT_MAX_CM:g} cm.")
        whole, exact, offset = self._parse_age(age_month, age_days)

        z = self.who_haz(g, exact, h, offset)
        if abs(z) > HAZ_PLAUSIBLE_LIMIT:
            raise InputError(
                "Kombinasi umur dan tinggi badan ini tidak wajar. "
                "Mohon cek ulang hasil pengukuran dan umur anak."
            )

        x = pd.DataFrame([[g, whole, h, z]], columns=self.features)
        status = str(self.model.predict(x)[0])
        proba = dict(zip(self.model.classes_, self.model.predict_proba(x)[0]))

        return {
            "status": status,                                   # output utama: model ML
            "status_label": STATUS_INFO[status]["label"],
            "pesan": STATUS_INFO[status]["pesan"],
            "keyakinan_model": round(float(proba[status]), 3),
            "zscore_who": round(z, 2),                          # informasi pendukung
            "status_who": self.who_status(z),
            "sesuai_who": status == self.who_status(z),
            "disclaimer": DISCLAIMER,
        }


if __name__ == "__main__":
    # Contoh cepat: python growth_predictor.py  (jalankan dari folder yang berisi artefak, atau ubah path)
    import sys

    predictor = GrowthPredictor(sys.argv[1] if len(sys.argv) > 1 else ".")
    contoh = [
        dict(gender="laki-laki", age_month=18, height_cm=76.0),
        dict(gender="perempuan", age_month=6, height_cm=66.0),
        dict(gender="perempuan", age_days=400, height_cm=68.0),
        dict(gender="laki-laki", age_month=36, height_cm=60.0),   # tidak wajar -> ditolak
        dict(gender="x", age_month=12, height_cm=70.0),           # gender salah -> ditolak
    ]
    for c in contoh:
        try:
            print(c, "->", json.dumps(predictor.predict(**c), ensure_ascii=False))
        except InputError as e:
            print(c, "-> DITOLAK:", e)
