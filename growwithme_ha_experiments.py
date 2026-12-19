# %% [markdown]
# # GrowWithMe! — Height-for-Age: WHO Baseline vs Model ML
#
# Isi notebook ini:
# 1. Load data & target (sama dengan preprocessing sebelumnya: 39.847 baris)
# 2. Train-test split (sama persis: test_size=0.2, random_state=42, stratify=y)
# 3. WHO baseline (rumus LMS, tanpa training)
# 4. Experiment 1–4: Decision Tree, Balanced Decision Tree, Random Forest, Logistic Regression
# 5. Experiment 5: Random Forest + fitur WHO (HAZ_WHO)
# 6. Perbandingan lengkap (overall, per kelas, per kelompok umur)
# 7. Simpan model & fungsi prediksi untuk backend
#
# File yang dibutuhkan (taruh di folder yang sama dengan notebook, atau ubah path di Cell 1):
# - Preprocessed_Data.xlsx
# - who_lhfa_0_5_lms.csv  (tabel LMS WHO length/height-for-age 0–60 bulan)

# %% Cell 1 — Import & konfigurasi
import json
import warnings

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,
                             f1_score, precision_score, recall_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

warnings.filterwarnings("ignore", category=FutureWarning)

DATA_PATH = "Preprocessed_Data.xlsx"
LMS_PATH = "who_lhfa_0_5_lms.csv"

# Hasil verifikasi terhadap tabel WHO: Gender 0 = perempuan, 1 = laki-laki
GENDER_TO_SEX = {0: "girls", 1: "boys"}

CLASS_ORDER = ["Normal", "Severely Stunted", "Stunted"]  # urutan alfabet, sama dengan Experiment 2
FEATURES = ["Gender", "Age (Month)", "Height"]
RANDOM_STATE = 42


# %% Cell 2 — Load data & buat target (mengikuti preprocessing sebelumnya)
df_raw = pd.read_excel(DATA_PATH)
df = df_raw.copy()
df["Z-Score H/A"] = pd.to_numeric(df["Z-Score H/A"], errors="coerce")
df = df.dropna(subset=["Age (Month)", "Height", "Z-Score H/A"])

# Keluarkan |Z| > 6: WHO menganggapnya nilai tidak masuk akal (kemungkinan salah ukur/input)
n_before = len(df)
df = df[df["Z-Score H/A"].abs() <= 6].copy()
print(f"Dibuang karena |Z-Score H/A| > 6: {n_before - len(df)} baris")


def classify_haz(z):
    """Batas WHO: z < -3 Severely Stunted; -3 <= z < -2 Stunted; z >= -2 Normal."""
    z = np.asarray(z, dtype=float)
    return np.select([z < -3, z < -2], ["Severely Stunted", "Stunted"], default="Normal")


df["Growth Status"] = classify_haz(df["Z-Score H/A"])
print("Jumlah data model:", len(df))
print(df["Growth Status"].value_counts())


# %% Cell 3 — Train-test split (sama dengan eksperimen sebelumnya)
X = df[FEATURES]
y = df["Growth Status"]
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
)
print("Train:", len(X_train), "| Test:", len(X_test))


# %% Cell 4 — Fungsi WHO: hitung Z-Score H/A dari tabel LMS
lms = pd.read_csv(LMS_PATH)


def who_haz(gender, age_month, height_cm, age_offset=0.5):
    """
    Z-Score H/A menurut WHO (rumus LMS; untuk H/A nilai L = 1 sehingga z = (X/M - 1)/S).
    - Umur di dataset adalah bulan penuh (dibulatkan ke bawah). Umur sebenarnya ada di antara
      age dan age+1, jadi dipakai titik tengah (age + 0.5). Nilai offset ini dipilih di Cell 5
      memakai data TRAIN saja.
    - < 24 bulan memakai tabel panjang badan (length), >= 24 bulan tabel tinggi badan (height).
    """
    gender = np.asarray(gender)
    age = np.clip(np.asarray(age_month, dtype=float) + age_offset, 0, 60)
    raw_age = np.asarray(age_month, dtype=float)
    h = np.asarray(height_cm, dtype=float)
    z = np.full(len(h), np.nan)
    for g, sex in GENDER_TO_SEX.items():
        for measure, mask_age in [("length", raw_age < 24), ("height", raw_age >= 24)]:
            t = lms[(lms["sex"] == sex) & (lms["measure"] == measure)].sort_values("Month")
            m = (gender == g) & mask_age
            if not m.any():
                continue
            M = np.interp(age[m], t["Month"], t["M"])
            S = np.interp(age[m], t["Month"], t["S"])
            L = np.interp(age[m], t["Month"], t["L"])
            z[m] = np.where(L == 0, np.log(h[m] / M) / S, ((h[m] / M) ** L - 1) / (L * S))
    return z


# %% Cell 5 — Cek kecocokan rumus WHO dengan Z-Score di dataset (pakai data TRAIN)
z_train_dataset = df.loc[X_train.index, "Z-Score H/A"].values
for offset in [0.0, 0.25, 0.5, 0.75]:
    z_calc = who_haz(X_train["Gender"], X_train["Age (Month)"], X_train["Height"], offset)
    diff = np.abs(z_calc - z_train_dataset)
    acc = accuracy_score(y_train, classify_haz(z_calc))
    print(f"offset {offset:4.2f} | median |selisih z| {np.median(diff):.3f} | "
          f"selisih < 0.1: {np.mean(diff < 0.1):.1%} | kesesuaian label: {acc:.2%}")

BEST_OFFSET = 0.5  # ganti jika hasil di atas menunjukkan offset lain lebih cocok


# %% Cell 6 — Fungsi evaluasi (dipakai semua model supaya adil)
results = {}
predictions = {}


def evaluate(name, y_true, y_pred):
    rep = classification_report(y_true, y_pred, labels=CLASS_ORDER, output_dict=True, zero_division=0)
    results[name] = {
        "Accuracy": accuracy_score(y_true, y_pred),
        "Macro Precision": precision_score(y_true, y_pred, average="macro", labels=CLASS_ORDER, zero_division=0),
        "Macro Recall": recall_score(y_true, y_pred, average="macro", labels=CLASS_ORDER, zero_division=0),
        "Macro F1": f1_score(y_true, y_pred, average="macro", labels=CLASS_ORDER),
        "Weighted F1": f1_score(y_true, y_pred, average="weighted", labels=CLASS_ORDER),
        "SevStunted Precision": rep["Severely Stunted"]["precision"],
        "SevStunted Recall": rep["Severely Stunted"]["recall"],
        "SevStunted F1": rep["Severely Stunted"]["f1-score"],
    }
    predictions[name] = pd.Series(y_pred, index=y_true.index)
    print(f"===== {name} =====")
    print(f"Accuracy: {results[name]['Accuracy']:.4f}")
    print(classification_report(y_true, y_pred, labels=CLASS_ORDER, digits=4, zero_division=0))
    print("Confusion matrix (baris = asli, kolom = prediksi):", CLASS_ORDER)
    print(confusion_matrix(y_true, y_pred, labels=CLASS_ORDER), "\n")


# %% Cell 7 — WHO Baseline (tanpa training)
z_test_who = who_haz(X_test["Gender"], X_test["Age (Month)"], X_test["Height"], BEST_OFFSET)
evaluate("WHO Baseline (LMS)", y_test, classify_haz(z_test_who))


# %% Cell 8 — Experiment 1: Decision Tree
dt = DecisionTreeClassifier(criterion="gini", max_depth=10, random_state=RANDOM_STATE)
dt.fit(X_train, y_train)
evaluate("Exp1 Decision Tree", y_test, dt.predict(X_test))


# %% Cell 9 — Experiment 2: Balanced Decision Tree
dt_bal = DecisionTreeClassifier(criterion="gini", max_depth=10, class_weight="balanced",
                                random_state=RANDOM_STATE)
dt_bal.fit(X_train, y_train)
evaluate("Exp2 Balanced Decision Tree", y_test, dt_bal.predict(X_test))


# %% Cell 10 — Experiment 3: Random Forest
rf = RandomForestClassifier(n_estimators=100, max_depth=10, class_weight="balanced",
                            random_state=RANDOM_STATE, n_jobs=-1)
rf.fit(X_train, y_train)
evaluate("Exp3 Random Forest", y_test, rf.predict(X_test))


# %% Cell 11 — Experiment 4: Logistic Regression
# Fitur di-standardisasi karena skala Age (0–60) dan Height (44–120) berbeda.
lr = make_pipeline(
    StandardScaler(),
    LogisticRegression(class_weight="balanced", max_iter=2000, random_state=RANDOM_STATE),
)
lr.fit(X_train, y_train)
evaluate("Exp4 Logistic Regression", y_test, lr.predict(X_test))


# %% Cell 12 — Experiment 5: Random Forest + fitur WHO
# Fitur tambahan HAZ_WHO dihitung HANYA dari Gender, Age, Height + tabel WHO publik,
# jadi tidak memakai kolom Z-Score/label dataset (bukan leakage). Ini menguji apakah
# pengetahuan domain (standar WHO) membantu model.
def add_who_feature(X_):
    X_ = X_.copy()
    X_["HAZ_WHO"] = who_haz(X_["Gender"], X_["Age (Month)"], X_["Height"], BEST_OFFSET)
    return X_


X_train_who, X_test_who = add_who_feature(X_train), add_who_feature(X_test)
rf_who = RandomForestClassifier(n_estimators=100, max_depth=10, class_weight="balanced",
                                random_state=RANDOM_STATE, n_jobs=-1)
rf_who.fit(X_train_who, y_train)
evaluate("Exp5 RF + fitur WHO", y_test, rf_who.predict(X_test_who))


# %% Cell 13 — Tabel perbandingan
comparison = pd.DataFrame(results).T.round(4)
display(comparison)


# %% Cell 14 — Akurasi per kelompok umur
# Penting untuk GrowWithMe! karena pengguna utamanya orang tua bayi (0–23 bulan).
age_group = np.where(X_test["Age (Month)"] < 24, "0–23 bulan", "24–60 bulan")
by_age = {}
for name, pred in predictions.items():
    by_age[name] = {
        f"Acc {g}": accuracy_score(y_test[age_group == g], pred[age_group == g]) for g in ["0–23 bulan", "24–60 bulan"]
    } | {
        f"Recall SevStunted {g}": recall_score(
            y_test[age_group == g], pred[age_group == g], labels=["Severely Stunted"], average="macro", zero_division=0
        ) for g in ["0–23 bulan", "24–60 bulan"]
    }
print(pd.Series(age_group).value_counts())
display(pd.DataFrame(by_age).T.round(4))


# %% Cell 15 — Simpan artefak untuk backend
joblib.dump(rf_who, "model_rf_who_ha.joblib")
lms.to_csv("who_lhfa_0_5_lms_backend.csv", index=False)
with open("model_metadata.json", "w") as f:
    json.dump({
        "task": "Height-for-Age growth status (Normal / Stunted / Severely Stunted)",
        "features": FEATURES + ["HAZ_WHO"],
        "gender_encoding": {"0": "perempuan", "1": "laki-laki"},
        "age_offset_months": BEST_OFFSET,
        "class_order": CLASS_ORDER,
        "who_thresholds": {"Severely Stunted": "z < -3", "Stunted": "-3 <= z < -2", "Normal": "z >= -2"},
        "test_metrics": results,
    }, f, indent=2, default=float)
print("Tersimpan: model_rf_who_ha.joblib, who_lhfa_0_5_lms_backend.csv, model_metadata.json")


# %% Cell 16 — Contoh fungsi yang dipanggil backend
def predict_growth_status(gender, age_month, height_cm):
    """
    Output utama: Z-Score & status menurut rumus WHO (standar resmi, bisa dijelaskan).
    Output ML disertakan sebagai pembanding/eksperimen, bukan penentu utama.
    Catatan: kalau umur dalam HARI tersedia di aplikasi, hitung z dengan umur persis (lebih akurat
    daripada bulan + offset).
    """
    x = pd.DataFrame([{"Gender": gender, "Age (Month)": age_month, "Height": height_cm}])
    z = float(who_haz(x["Gender"], x["Age (Month)"], x["Height"], BEST_OFFSET)[0])
    return {
        "haz_who": round(z, 2),
        "status_who": str(classify_haz([z])[0]),
        "status_ml": str(rf_who.predict(add_who_feature(x))[0]),
        "disclaimer": "Hasil ini alat bantu pemantauan, bukan diagnosis. Konsultasikan dengan tenaga kesehatan.",
    }


print(predict_growth_status(gender=1, age_month=18, height_cm=76.0))
