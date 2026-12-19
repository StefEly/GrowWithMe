# %% [markdown]
# # GrowWithMe! — Results & Testing (bahan bagian Testing dan Results di laporan)
#
# Isi:
# 1. Melatih ulang semua model dengan konfigurasi & split yang SAMA (hasil identik dengan model_experiments.ipynb)
# 2. Grafik: perbandingan model, akurasi per kelompok umur, confusion matrix, feature importance
# 3. Uji stabilitas: 5-fold stratified cross-validation (data train saja)
# 4. Uji efisiensi: waktu training, waktu prediksi satu anak, throughput batch, ukuran model
#
# Jalankan dari folder Notebook/. Semua grafik & tabel disimpan ke folder Notebook/results/.

# %% Cell 1 — Import & konfigurasi
import os
import sys
import time
from pathlib import Path

import joblib
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, recall_score)
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

DATA_PATH = "../Dataset/raw_data/Umum/Preprocessed Data.xlsx"
LMS_PATH = "../who_lhfa_0_5_lms.csv"
ARTIFACT_DIR = "."            # folder berisi model_rf_who_ha.joblib dll. (Notebook/)
PREDICTOR_DIR = ".."          # folder berisi growth_predictor.py (root ML/)
OUT = Path("results")
OUT.mkdir(exist_ok=True)

GENDER_TO_SEX = {0: "girls", 1: "boys"}
CLASS_ORDER = ["Normal", "Severely Stunted", "Stunted"]
FEATURES = ["Gender", "Age (Month)", "Height"]
RANDOM_STATE = 42
AGE_OFFSET = 0.5

# Gaya grafik: latar putih, garis bantu tipis, teks abu tua (cocok untuk PDF laporan)
C_BLUE, C_ORANGE, C_AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 200, "font.size": 10,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 12, "axes.titleweight": "bold",
    "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
    "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False,
})


# %% Cell 2 — Data, target, split (sama dengan model_experiments.ipynb)
df = pd.read_excel(DATA_PATH)
df["Z-Score H/A"] = pd.to_numeric(df["Z-Score H/A"], errors="coerce")
df = df.dropna(subset=["Age (Month)", "Height", "Z-Score H/A"])
df = df[df["Z-Score H/A"].abs() <= 6].copy()


def classify_haz(z):
    z = np.asarray(z, dtype=float)
    return np.select([z < -3, z < -2], ["Severely Stunted", "Stunted"], default="Normal")


df["Growth Status"] = classify_haz(df["Z-Score H/A"])
X, y = df[FEATURES], df["Growth Status"]
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y)
print("Data:", len(df), "| Train:", len(X_train), "| Test:", len(X_test))

lms = pd.read_csv(LMS_PATH)


def who_haz(gender, age_month, height_cm, age_offset=AGE_OFFSET):
    gender = np.asarray(gender)
    raw_age = np.asarray(age_month, dtype=float)
    age = np.clip(raw_age + age_offset, 0, 60)
    h = np.asarray(height_cm, dtype=float)
    z = np.full(len(h), np.nan)
    for g, sex in GENDER_TO_SEX.items():
        for measure, mask_age in [("length", raw_age < 24), ("height", raw_age >= 24)]:
            t = lms[(lms["sex"] == sex) & (lms["measure"] == measure)].sort_values("Month")
            m = (gender == g) & mask_age
            if m.any():
                M = np.interp(age[m], t["Month"], t["M"])
                S = np.interp(age[m], t["Month"], t["S"])
                z[m] = (h[m] / M - 1) / S   # L = 1 untuk length/height-for-age
    return z


def add_who_feature(X_):
    X_ = X_.copy()
    X_["HAZ_WHO"] = who_haz(X_["Gender"], X_["Age (Month)"], X_["Height"])
    return X_


X_train_who, X_test_who = add_who_feature(X_train), add_who_feature(X_test)


# %% Cell 3 — Latih ulang semua model + catat waktu training
def make_models():
    return {
        "Exp1 Decision Tree": (DecisionTreeClassifier(max_depth=10, random_state=RANDOM_STATE), False),
        "Exp2 Balanced DT": (DecisionTreeClassifier(max_depth=10, class_weight="balanced",
                                                    random_state=RANDOM_STATE), False),
        "Exp3 Random Forest": (RandomForestClassifier(n_estimators=100, max_depth=10, class_weight="balanced",
                                                      random_state=RANDOM_STATE, n_jobs=-1), False),
        "Exp4 Logistic Reg.": (make_pipeline(StandardScaler(), LogisticRegression(
            class_weight="balanced", max_iter=2000, random_state=RANDOM_STATE)), False),
        "Exp5 RF + HAZ_WHO": (RandomForestClassifier(n_estimators=100, max_depth=10, class_weight="balanced",
                                                     random_state=RANDOM_STATE, n_jobs=-1), True),
    }


models, preds, train_time = {}, {}, {}
for name, (model, use_who) in make_models().items():
    Xtr, Xte = (X_train_who, X_test_who) if use_who else (X_train, X_test)
    t0 = time.perf_counter()
    model.fit(Xtr, y_train)
    train_time[name] = time.perf_counter() - t0
    models[name] = (model, use_who)
    preds[name] = pd.Series(model.predict(Xte), index=y_test.index)

preds = {"WHO Baseline": pd.Series(classify_haz(X_test_who["HAZ_WHO"]), index=y_test.index)} | preds
NAMES = list(preds)

rows = []
for name, p in preds.items():
    rows.append({
        "Model": name,
        "Accuracy": accuracy_score(y_test, p),
        "Macro F1": f1_score(y_test, p, average="macro", labels=CLASS_ORDER),
        "Recall Severely Stunted": recall_score(y_test, p, labels=["Severely Stunted"], average="macro"),
    })
metrics = pd.DataFrame(rows).set_index("Model").round(4)
metrics.to_csv(OUT / "metrics_summary.csv")
print(metrics)


# %% Cell 4 — Grafik 1: perbandingan model (Accuracy, Macro F1, Recall Severely Stunted)
fig, ax = plt.subplots(figsize=(9, 5.2))
cols = ["Accuracy", "Macro F1", "Recall Severely Stunted"]
colors = [C_BLUE, C_ORANGE, C_AQUA]
n = len(NAMES)
bar_h = 0.26
ypos = np.arange(n)[::-1]
for i, (col, c) in enumerate(zip(cols, colors)):
    vals = metrics.loc[NAMES, col].values
    yy = ypos + (1 - i) * bar_h
    ax.barh(yy, vals, height=bar_h - 0.03, color=c, label=col)
    for yv, v in zip(yy, vals):
        ax.text(v + 0.005, yv, f"{v:.3f}", va="center", fontsize=8, color=INK2)
ax.set_yticks(ypos, NAMES)
ax.set_xlim(0.4, 1.04)
ax.set_xlabel("Skor (0–1)")
ax.xaxis.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=9,
          handlelength=1, borderaxespad=1.6)
ax.set_title("Perbandingan model pada test set (n = 7.970)", loc="left", pad=30)
fig.tight_layout()
fig.savefig(OUT / "01_model_comparison.png", facecolor="white")
plt.show()


# %% Cell 5 — Grafik 2: akurasi per kelompok umur
age_group = np.where(X_test["Age (Month)"] < 24, "0–23 bulan", "24–60 bulan")
acc_age = pd.DataFrame({
    g: [accuracy_score(y_test[age_group == g], preds[nm][age_group == g]) for nm in NAMES]
    for g in ["0–23 bulan", "24–60 bulan"]
}, index=NAMES)
acc_age.round(4).to_csv(OUT / "accuracy_by_age_group.csv")
counts = pd.Series(age_group).value_counts()

fig, ax = plt.subplots(figsize=(9, 4.8))
for i, (g, c) in enumerate(zip(acc_age.columns, [C_BLUE, C_ORANGE])):
    yy = ypos + (0.5 - i) * 0.36
    ax.barh(yy, acc_age[g].values, height=0.33, color=c, label=f"{g} (n = {counts[g]:,})".replace(",", "."))
    for yv, v in zip(yy, acc_age[g].values):
        ax.text(v + 0.005, yv, f"{v:.3f}", va="center", fontsize=8, color=INK2)
ax.set_yticks(ypos, NAMES)
ax.set_xlim(0.5, 1.04)
ax.set_xlabel("Accuracy")
ax.xaxis.grid(True, color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=9,
          handlelength=1, borderaxespad=1.6)
ax.set_title("Akurasi per kelompok umur: model pohon tunggal lemah untuk bayi", loc="left", pad=30)
fig.tight_layout()
fig.savefig(OUT / "02_accuracy_by_age.png", facecolor="white")
plt.show()


# %% Cell 6 — Grafik 3: confusion matrix (dinormalisasi per baris = recall per kelas)
show = ["WHO Baseline", "Exp2 Balanced DT", "Exp3 Random Forest", "Exp5 RF + HAZ_WHO"]
blues = matplotlib.colors.LinearSegmentedColormap.from_list(
    "blues", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
fig, axes = plt.subplots(2, 2, figsize=(10, 8.6))
short = ["Normal", "Sev. Stunted", "Stunted"]
for ax, name in zip(axes.ravel(), show):
    cm = confusion_matrix(y_test, preds[name], labels=CLASS_ORDER)
    cmn = cm / cm.sum(axis=1, keepdims=True)
    ax.imshow(cmn, cmap=blues, vmin=0, vmax=1)
    for i in range(3):
        for j in range(3):
            ax.text(j, i, f"{cm[i, j]:,}\n{cmn[i, j]:.0%}".replace(",", "."),
                    ha="center", va="center", fontsize=9,
                    color="white" if cmn[i, j] > 0.55 else INK)
    ax.set_xticks(range(3), short)
    ax.set_yticks(range(3), short)
    ax.set_xlabel("Prediksi")
    ax.set_ylabel("Label asli")
    ax.set_title(name, loc="left", fontsize=11)
    for s in ax.spines.values():
        s.set_visible(False)
fig.suptitle("Confusion matrix (angka = jumlah anak, % = proporsi per label asli)",
             x=0.02, ha="left", fontsize=12, fontweight="bold")
fig.tight_layout()
fig.savefig(OUT / "03_confusion_matrices.png", facecolor="white")
plt.show()


# %% Cell 7 — Grafik 4: feature importance (Exp3 vs Exp5)
fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
for ax, name in zip(axes, ["Exp3 Random Forest", "Exp5 RF + HAZ_WHO"]):
    model, use_who = models[name]
    feats = list(X_train_who.columns) if use_who else FEATURES
    imp = pd.Series(model.feature_importances_, index=feats).sort_values()
    ax.barh(imp.index, imp.values, color=C_BLUE, height=0.55)
    for yv, v in enumerate(imp.values):
        ax.text(v + 0.01, yv, f"{v:.2f}", va="center", fontsize=9, color=INK2)
    ax.set_xlim(0, 1.05)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title(name, loc="left", fontsize=11)
fig.suptitle("Feature importance (Random Forest, mean decrease in impurity)",
             x=0.02, ha="left", fontsize=12, fontweight="bold")
fig.tight_layout()
fig.savefig(OUT / "04_feature_importance.png", facecolor="white")
plt.show()


# %% Cell 8 — Uji stabilitas: 5-fold stratified cross-validation (hanya data train)
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
scoring = {"accuracy": "accuracy", "f1_macro": "f1_macro",
           "recall_sev": lambda est, X_, y_: recall_score(
               y_, est.predict(X_), labels=["Severely Stunted"], average="macro")}
cv_rows = []
for name in ["Exp2 Balanced DT", "Exp3 Random Forest", "Exp5 RF + HAZ_WHO"]:
    use_who = models[name][1]
    est = make_models()[name][0]
    res = cross_validate(est, X_train_who if use_who else X_train, y_train, cv=cv, scoring=scoring)
    cv_rows.append({
        "Model": name,
        "CV Accuracy": f"{res['test_accuracy'].mean():.4f} ± {res['test_accuracy'].std():.4f}",
        "CV Macro F1": f"{res['test_f1_macro'].mean():.4f} ± {res['test_f1_macro'].std():.4f}",
        "CV Recall Sev. Stunted": f"{res['test_recall_sev'].mean():.4f} ± {res['test_recall_sev'].std():.4f}",
    })
cv_table = pd.DataFrame(cv_rows).set_index("Model")
cv_table.to_csv(OUT / "cross_validation.csv")
print(cv_table)


# %% Cell 9 — Uji efisiensi
# (a) waktu training, (b) prediksi 1 anak lewat modul backend (end-to-end: validasi + Z-Score + model),
# (c) throughput batch, (d) ukuran file model
sys.path.insert(0, os.path.abspath(PREDICTOR_DIR))
from growth_predictor import GrowthPredictor  # noqa: E402

predictor = GrowthPredictor(ARTIFACT_DIR)
for _ in range(20):  # pemanasan
    predictor.predict(gender="laki-laki", age_month=18, height_cm=76.0)
lat = []
sample = X_test.sample(500, random_state=RANDOM_STATE)
for g, a, h in sample[["Gender", "Age (Month)", "Height"]].itertuples(index=False):
    t0 = time.perf_counter()
    try:
        predictor.predict(gender=int(g), age_month=int(a), height_cm=float(h))
    except Exception:
        pass
    lat.append((time.perf_counter() - t0) * 1000)
lat = np.array(lat)

final_model = models["Exp5 RF + HAZ_WHO"][0]
batch_rows = []
for size in [1, 10, 100, 1000, 7970]:
    Xb = X_test_who.iloc[:size]
    reps = 20 if size <= 100 else 5
    t0 = time.perf_counter()
    for _ in range(reps):
        final_model.predict(Xb)
    sec = (time.perf_counter() - t0) / reps
    batch_rows.append({"Jumlah anak per batch": size, "Waktu (ms)": round(sec * 1000, 2),
                       "Throughput (anak/detik)": round(size / sec)})
batch = pd.DataFrame(batch_rows)

eff = pd.DataFrame({
    "Waktu training (detik)": pd.Series(train_time).round(3),
})
size_mb = os.path.getsize(Path(ARTIFACT_DIR) / "model_rf_who_ha.joblib") / 1e6

print("Waktu training per model:\n", eff, "\n")
print(f"Prediksi 1 anak via growth_predictor (n = {len(lat)}): "
      f"median {np.median(lat):.2f} ms | p95 {np.percentile(lat, 95):.2f} ms | maks {lat.max():.2f} ms")
print(f"Ukuran file model Exp5: {size_mb:.2f} MB\n")
print("Throughput batch (model Exp5):\n", batch)

eff.to_csv(OUT / "training_time.csv")
batch.to_csv(OUT / "batch_throughput.csv", index=False)
pd.DataFrame([{
    "n_permintaan": len(lat),
    "median_ms": round(float(np.median(lat)), 2),
    "p95_ms": round(float(np.percentile(lat, 95)), 2),
    "maks_ms": round(float(lat.max()), 2),
    "ukuran_model_mb": round(size_mb, 2),
}]).to_csv(OUT / "single_prediction_latency.csv", index=False)
# Catatan: angka waktu bergantung pada spesifikasi laptop. Cantumkan spesifikasi (CPU, RAM) di laporan.
