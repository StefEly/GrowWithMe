# %% [markdown]
# # WHO Baseline — Height-for-Age (H/A)
#
# Tujuan bagian ini:
# 1. Mengecek apakah label `Growth Status` sudah sesuai batas WHO
#    (dihitung dari kolom `Z-Score H/A` milik dataset).
# 2. Menghitung ulang Z-Score H/A langsung dari tabel LMS WHO,
#    lalu membandingkannya dengan `Z-Score H/A` di dataset.
# 3. Menjadikan perhitungan WHO sebagai baseline di test set yang sama
#    dengan Decision Tree (Experiment 1 & 2), supaya perbandingannya adil.
#
# Prasyarat (jalankan cell-cell ini SETELAH cell preprocessing & train_test_split):
# - `df`      : DataFrame hasil preprocessing (39.847 baris) yang dipakai untuk membuat X dan y.
#               Kalau nama variabelmu berbeda, ganti di Cell 5.
# - `X_test`, `y_test` : hasil train_test_split (random_state=42, stratify=y).
#               Index pandas-nya harus masih sama dengan index `df` (default train_test_split menjaga index).
# - Tabel LMS WHO Length/height-for-age (expanded tables, z-scores) untuk boys dan girls,
#   diunduh dari https://www.who.int/tools/child-growth-standards/standards (bagian Length/height-for-age).

# %% Cell 1 — Import & konfigurasi
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

# Ganti path sesuai lokasi file WHO yang kamu unduh
WHO_BOYS_PATH = "who_tables/lhfa-boys-zscore-expanded-tables.xlsx"
WHO_GIRLS_PATH = "who_tables/lhfa-girls-zscore-expanded-tables.xlsx"

# Sesuaikan key dengan isi kolom Gender di dataset kamu.
# Cek dulu dengan: print(df["Gender"].unique())
GENDER_MAP = {
    "Laki-laki": "boys",
    "Perempuan": "girls",
}

DAYS_PER_MONTH = 30.4375  # 365.25 / 12, konvensi WHO untuk konversi bulan -> hari

# Urutan kelas sama dengan confusion matrix di Experiment 2 (urutan alfabet sklearn)
CLASS_ORDER = ["Normal", "Severely Stunted", "Stunted"]


# %% Cell 2 — Baca tabel LMS WHO
def load_who_lms(path):
    """Membaca tabel LMS WHO. Mendukung tabel per hari (kolom 'Day') atau per bulan (kolom 'Month')."""
    t = pd.read_excel(path)
    t.columns = [str(c).strip() for c in t.columns]

    if "Day" in t.columns:
        age_col = "Day"
    elif "Month" in t.columns:
        age_col = "Month"
    else:
        raise ValueError(
            f"Tidak ada kolom 'Day' atau 'Month' di {path}. Kolom: {list(t.columns)}")

    missing = {"L", "M", "S"} - set(t.columns)
    if missing:
        raise ValueError(
            f"Kolom {missing} tidak ditemukan di {path}. Kolom: {list(t.columns)}")

    t = t[[age_col, "L", "M", "S"]].rename(columns={age_col: "age"})
    t["unit"] = age_col.lower()  # 'day' atau 'month'
    return t


lms = {
    "boys": load_who_lms(WHO_BOYS_PATH),
    "girls": load_who_lms(WHO_GIRLS_PATH),
}

for g, t in lms.items():
    print(
        f"{g:5s} | baris: {len(t):5d} | unit: {t['unit'].iloc[0]} | umur: {t['age'].min()} - {t['age'].max()}")


# %% Cell 3 — Fungsi hitung Z-Score H/A dengan rumus LMS WHO
def add_who_haz(data, gender_col="Gender", age_col="Age (Month)", height_col="Height"):
    """
    Menambahkan kolom L, M, S, dan HAZ_WHO ke salinan DataFrame.
    Rumus LMS WHO:
        z = ((X / M) ** L - 1) / (L * S)   jika L != 0
        z = ln(X / M) / S                  jika L == 0
    Catatan: untuk H/A, nilai L di tabel WHO = 1, sehingga z = (X/M - 1) / S.
    """
    out = data.copy()
    out["_gender_key"] = out[gender_col].map(GENDER_MAP)

    n_unmapped = out["_gender_key"].isna().sum()
    if n_unmapped:
        print(
            f"PERINGATAN: {n_unmapped} baris Gender tidak terpetakan -> cek GENDER_MAP.")

    out[["L", "M", "S"]] = np.nan

    for g, t in lms.items():
        mask = out["_gender_key"] == g
        if not mask.any():
            continue

        if t["unit"].iloc[0] == "day":
            # Umur di dataset dalam bulan (bilangan bulat) -> dikonversi ke hari.
            # Ini perkiraan: umur asli dalam hari tidak tersedia (lihat keterbatasan di bawah).
            key = (out.loc[mask, age_col] * DAYS_PER_MONTH).round().astype(int)
        else:
            key = out.loc[mask, age_col].round().astype(int)

        lookup = t.set_index("age")[["L", "M", "S"]]
        out.loc[mask, ["L", "M", "S"]] = lookup.reindex(key.values).values

    L, M, S = out["L"].astype(float), out["M"].astype(
        float), out["S"].astype(float)
    X = out[height_col].astype(float)

    with np.errstate(divide="ignore", invalid="ignore"):
        z_box_cox = ((X / M) ** L - 1) / (L * S)
        z_log = np.log(X / M) / S
    out["HAZ_WHO"] = np.where(L == 0, z_log, z_box_cox)

    n_nan = out["HAZ_WHO"].isna().sum()
    if n_nan:
        print(
            f"PERINGATAN: {n_nan} baris tidak mendapat HAZ_WHO (umur di luar tabel / gender tidak terpetakan).")

    return out.drop(columns=["_gender_key"])


# %% Cell 4 — Fungsi klasifikasi sesuai batas WHO
def classify_haz(z):
    """
    Batas WHO untuk Height-for-Age:
        z <  -3        -> Severely Stunted
        -3 <= z < -2   -> Stunted
        z >= -2        -> Normal
    Nilai NaN tetap NaN (tidak otomatis dianggap Normal).
    """
    z = pd.Series(z)
    label = pd.Series(
        np.select([z < -3, z < -2], ["Severely Stunted",
                  "Stunted"], default="Normal"),
        index=z.index,
        dtype="object",
    )
    label[z.isna()] = np.nan
    return label


# %% Cell 5 — Cek A: apakah label Growth Status sudah sesuai batas WHO?
# Ganti `df` kalau nama DataFrame hasil preprocessing-mu berbeda.
data = df

label_dari_z_dataset = classify_haz(data["Z-Score H/A"])
cocok_A = (label_dari_z_dataset == data["Growth Status"])

print("=== Cek A: label vs batas WHO (pakai Z-Score H/A milik dataset) ===")
print(f"Kesesuaian: {cocok_A.mean():.4%}  ({(~cocok_A).sum()} baris berbeda)")
if (~cocok_A).any():
    display(
        pd.crosstab(
            data.loc[~cocok_A, "Growth Status"],
            label_dari_z_dataset[~cocok_A],
            rownames=["Growth Status (dataset)"],
            colnames=["Label batas WHO"],
        )
    )
# Kalau kesesuaian < 100%, fungsi pembuat target kemungkinan memakai batas yang berbeda
# (misalnya <= -2 vs < -2). Perbaiki dulu sebelum melanjutkan eksperimen model.


# %% Cell 6 — Cek B: hitung ulang Z-Score dari tabel WHO
df_who = add_who_haz(data)
df_who["Status_WHO"] = classify_haz(df_who["HAZ_WHO"])

valid = df_who["HAZ_WHO"].notna() & df_who["Z-Score H/A"].notna()
selisih = (df_who.loc[valid, "HAZ_WHO"] -
           df_who.loc[valid, "Z-Score H/A"]).abs()

print("=== Cek B: HAZ_WHO (hitung ulang) vs Z-Score H/A (dataset) ===")
print(selisih.describe())
for batas in [0.05, 0.1, 0.5, 1.0]:
    print(f"Selisih > {batas}: {(selisih > batas).sum()} baris")

cocok_B = df_who.loc[valid, "Status_WHO"] == df_who.loc[valid, "Growth Status"]
print(f"\nKesesuaian Status_WHO vs Growth Status: {cocok_B.mean():.4%}")

# Contoh baris dengan selisih terbesar, untuk diperiksa manual
display(
    df_who.loc[selisih.sort_values(ascending=False).index[:10],
               ["Gender", "Age (Month)", "Height", "Z-Score H/A", "HAZ_WHO", "Growth Status", "Status_WHO"]]
)


# %% Cell 7 — Nilai ekstrem (|Z| > 6)
# WHO menandai |HAZ| > 6 sebagai nilai yang kemungkinan besar salah ukur/salah input.
ekstrem = df_who[df_who["Z-Score H/A"].abs() > 6]
print(f"Jumlah baris |Z-Score H/A| > 6: {len(ekstrem)}")
display(ekstrem[["Gender", "Age (Month)", "Height",
        "Z-Score H/A", "HAZ_WHO", "Growth Status"]])
# Rekomendasi: keluarkan baris ini dari dataset model dan catat alasannya di notebook.
# Setelah itu, train_test_split dan model sebelumnya perlu dijalankan ulang agar konsisten.


# %% Cell 8 — Baseline WHO di test set yang sama dengan Decision Tree
test_idx = X_test.index
y_who_test = df_who.loc[test_idx, "Status_WHO"]
mask_test = y_who_test.notna()

y_true = y_test.loc[test_idx][mask_test]
y_pred = y_who_test[mask_test]

print("=== WHO Baseline (rumus LMS, tanpa training) pada test set ===")
print(f"Baris dievaluasi: {mask_test.sum()} dari {len(test_idx)}")
print(f"Accuracy       : {accuracy_score(y_true, y_pred):.4f}")
print(
    f"Macro F1       : {f1_score(y_true, y_pred, average='macro', labels=CLASS_ORDER):.4f}")
print(
    f"Weighted F1    : {f1_score(y_true, y_pred, average='weighted', labels=CLASS_ORDER):.4f}")
print()
print(classification_report(y_true, y_pred, labels=CLASS_ORDER, digits=4))
print("Confusion matrix (urutan:", CLASS_ORDER, ")")
print(confusion_matrix(y_true, y_pred, labels=CLASS_ORDER))


# %% Cell 9 — Ringkasan pembanding (hasil Decision Tree diambil dari eksperimen sebelumnya)
ringkasan = pd.DataFrame(
    {
        "Model": ["Decision Tree (Exp 1)", "Balanced Decision Tree (Exp 2)", "WHO Baseline (LMS)"],
        "Accuracy": [0.8243, 0.8433, accuracy_score(y_true, y_pred)],
        "Recall Severely Stunted": [
            0.52,
            0.79,
            classification_report(y_true, y_pred, labels=CLASS_ORDER, output_dict=True)[
                "Severely Stunted"]["recall"],
        ],
    }
)
display(ringkasan)

# %% [markdown]
# ## Cara membaca hasil
# - **Cek A < 100%** -> ada bug di fungsi pembuat target. Perbaiki dulu, lalu ulangi split & training.
# - **Cek B hampir 100% cocok** -> label dataset memang berasal dari rumus WHO. Artinya Gender, Age, dan
#   Height sudah cukup untuk menentukan label secara pasti, dan model ML hanya meniru rumus tersebut.
#   Untuk aplikasi, perhitungan WHO langsung lebih tepat (pasti, bisa dijelaskan, sesuai standar).
# - **Cek B banyak selisih** -> Z-Score di dataset dihitung dengan cara/referensi lain (misalnya umur
#   dalam hari, atau koreksi panjang vs tinggi badan). Sumber dataset harus diverifikasi sebelum labelnya dipercaya.
#
# ## Keterbatasan perhitungan ini
# - Umur hanya tersedia dalam bulan bulat, jadi konversi ke hari adalah perkiraan.
#   Anak yang Z-Score-nya dekat batas -2 atau -3 bisa berganti kelas karena hal ini.
# - WHO memakai panjang badan (berbaring) untuk umur < 24 bulan dan tinggi badan (berdiri) untuk >= 24 bulan,
#   dengan selisih sekitar 0,7 cm. Dataset tidak mencatat cara pengukuran, jadi koreksi ini tidak diterapkan.
