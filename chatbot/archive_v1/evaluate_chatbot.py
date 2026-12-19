"""
Evaluasi chatbot FAQ GrowWithMe!

Metrik (pada eval_questions.csv, 50 pertanyaan dalam topik + 10 di luar topik):
    - Top-1 accuracy      : FAQ teratas == expected_id (pertanyaan dalam topik, tanpa ambang batas)
    - Top-3 accuracy      : expected_id ada di 3 FAQ teratas
    - Akurasi jawab @t    : top-1 benar DAN skor >= t (yang benar-benar dilihat pengguna)
    - Akurasi penolakan   : pertanyaan luar topik yang skornya < t (dapat jawaban cadangan)
    - Akurasi keseluruhan : (jawab benar + tolak benar) / 60
    - Waktu respons       : rata-rata durasi bot.ask() per pertanyaan

Ambang batas dipilih dengan menyapu t = 0,00 ... 0,80 dan mengambil t dengan akurasi
keseluruhan tertinggi (jika seri: nilai tengah dari t-t terbaik). Karena t dipilih dari
data evaluasi yang sama, angka @t terlalu optimis; oleh karena itu dilaporkan juga
estimasi 5-fold cross-validation (t dipilih di 4 fold, diuji di 1 fold).

Jalankan dari folder mana pun:  python chatbot/evaluate_chatbot.py
"""

import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold

from chatbot import (DEFAULT_FAQ_PATH, DEFAULT_MODEL_PATH, FAQChatbot,
                     detect_emergency, normalize_for_retrieval)

HERE = Path(__file__).resolve().parent
EVAL_PATH = HERE / "eval_questions.csv"
THRESHOLDS = np.round(np.arange(0.0, 0.801, 0.01), 2)

# nama -> (alpha, hapus_stopword). V1 = versi pertama (tanpa stopword), disimpan sebagai pembanding.
CONFIGS = {
    "V1 gabungan, tanpa stopword": (0.5, False),
    "Word n-gram saja + stopword": (1.0, True),
    "Char n-gram saja + stopword": (0.0, True),
    "Gabungan word+char + stopword": (0.5, True),
}
MAIN_CONFIG = "Gabungan word+char + stopword"

EMERGENCY_TESTS = [
    ("anak saya kejang kejang dari tadi", True),
    ("bayi saya sesak napas dan rewel", True),
    ("bayi 2 bulan demam 38,5", True),
    ("bayi baru lahir badannya panas", True),
    ("anak muntah terus-menerus sejak pagi", True),
    ("bibir anak saya membiru", True),
    ("anak tiba-tiba pingsan, tidak sadar", True),
    ("balita lemas, kayaknya dehidrasi", True),
    ("habis imunisasi anak saya demam", False),
    ("anak batuk tapi tidak sesak", False),
    ("bayi 5 bulan demam ringan", False),
    ("asi perah di suhu ruang untuk bayi 1 bulan", False),
]


def load_eval():
    ev = pd.read_csv(EVAL_PATH, dtype={"question": str}, keep_default_na=True)
    ev["in_topic"] = ev["expected_id"].notna()
    ev["expected_id"] = ev["expected_id"].astype("Int64")
    return ev


def retrieve_all(bot, ev):
    """Top-3 untuk setiap pertanyaan evaluasi."""
    rows = []
    for q in ev["question"]:
        top = bot.top_k(q, k=3)
        rows.append({"top1_id": top[0][0], "top1_score": top[0][1],
                     "top3_ids": [t[0] for t in top]})
    out = pd.concat([ev.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    out["top1_ok"] = out["in_topic"] & (out["top1_id"] == out["expected_id"])
    out["top3_ok"] = [bool(r.in_topic) and int(r.expected_id) in r.top3_ids
                      for r in out.itertuples()]
    return out


def metrics_at(res, t):
    it, ot = res[res["in_topic"]], res[~res["in_topic"]]
    answered_ok = it["top1_ok"] & (it["top1_score"] >= t)
    rejected_ok = ot["top1_score"] < t
    return {
        "threshold": t,
        "akurasi_jawab": answered_ok.mean(),
        "salah_tolak_dalam_topik": (it["top1_score"] < t).mean(),
        "akurasi_penolakan": rejected_ok.mean(),
        "akurasi_keseluruhan": (answered_ok.sum() + rejected_ok.sum()) / len(res),
    }


def sweep(res):
    return pd.DataFrame([metrics_at(res, t) for t in THRESHOLDS])


def pick_threshold(sw):
    best = sw["akurasi_keseluruhan"].max()
    tied = sw.loc[np.isclose(sw["akurasi_keseluruhan"], best), "threshold"].to_numpy()
    return float(tied[len(tied) // 2]), tied


def cv_estimate(res, n_splits=5, seed=42):
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    accs, ts = [], []
    for tr, te in skf.split(res, res["in_topic"]):
        t, _ = pick_threshold(sweep(res.iloc[tr]))
        accs.append(metrics_at(res.iloc[te], t)["akurasi_keseluruhan"])
        ts.append(t)
    return float(np.mean(accs)), float(np.std(accs)), ts


def time_responses(bot, questions, rounds=5):
    for q in questions[:5]:  # pemanasan
        bot.ask(q)
    start = time.perf_counter()
    for _ in range(rounds):
        for q in questions:
            bot.ask(q)
    return (time.perf_counter() - start) / (rounds * len(questions)) * 1000


def pct(x):
    return f"{x * 100:.2f}%"


def main():
    pd.set_option("display.width", 200)
    pd.set_option("display.max_colwidth", 60)
    faq = pd.read_csv(DEFAULT_FAQ_PATH, dtype=str, keep_default_na=False)
    ev = load_eval()
    n_in, n_out = int(ev["in_topic"].sum()), int((~ev["in_topic"]).sum())
    print(f"FAQ: {len(faq)} pasang | Evaluasi: {len(ev)} pertanyaan "
          f"({n_in} dalam topik, {n_out} luar topik)\n")

    # ---- Pemeriksaan kebocoran: pertanyaan uji tidak boleh sama dengan data FAQ ----
    # Dicek setelah normalisasi + hapus stopword (bentuk yang benar-benar dilihat model).
    faq_texts = set()
    for r in faq.itertuples():
        faq_texts.add(normalize_for_retrieval(r.pertanyaan))
        faq_texts.update(normalize_for_retrieval(v) for v in r.variasi.split("|"))
    dup = [q for q in ev["question"] if normalize_for_retrieval(q) in faq_texts]
    if dup:
        print(f"  -> {dup}")
    print(f"Cek kebocoran: {len(dup)} pertanyaan uji identik dengan pertanyaan/variasi FAQ.")
    bad_ids = set(ev["expected_id"].dropna().astype(int)) - set(faq["id"].astype(int))
    print(f"Cek expected_id: {len(bad_ids)} id tidak ditemukan di faq.csv.")
    emer_in_eval = [q for q in ev["question"] if detect_emergency(q)]
    print(f"Cek darurat: {len(emer_in_eval)} pertanyaan uji memicu jalur darurat "
          f"(seharusnya 0). {emer_in_eval if emer_in_eval else ''}\n")

    # ---- Perbandingan konfigurasi (ablation) ----
    summary, results = [], {}
    for name, (alpha, stop) in CONFIGS.items():
        bot = FAQChatbot(alpha=alpha, remove_stopwords=stop).fit(DEFAULT_FAQ_PATH)
        res = retrieve_all(bot, ev)
        sw = sweep(res)
        t, tied = pick_threshold(sw)
        m = metrics_at(res, t)
        cv_mean, cv_std, _ = cv_estimate(res)
        it = res[res["in_topic"]]
        results[name] = (bot, res, sw, t, tied)
        summary.append({
            "Konfigurasi": name,
            "Top-1": pct(it["top1_ok"].mean()),
            "Top-3": pct(it["top3_ok"].mean()),
            "Ambang": f"{t:.2f}",
            "Jawab benar @t": pct(m["akurasi_jawab"]),
            "Tolak luar topik @t": pct(m["akurasi_penolakan"]),
            "Keseluruhan @t": pct(m["akurasi_keseluruhan"]),
            "Keseluruhan CV 5-fold": f"{cv_mean * 100:.2f}% ± {cv_std * 100:.2f}",
        })
    print("=" * 100)
    print("TABEL 1. Perbandingan konfigurasi TF-IDF (setiap konfigurasi memakai ambang terbaiknya)")
    print("=" * 100)
    print(pd.DataFrame(summary).to_string(index=False))

    # ---- Model utama: sapuan ambang batas ----
    bot, res, sw, t_best, tied = results[MAIN_CONFIG]
    print("\n" + "=" * 100)
    print(f"TABEL 2. Sapuan ambang batas - {MAIN_CONFIG}")
    print("=" * 100)
    show = sw[np.isin(sw["threshold"], np.round(np.arange(0, 0.801, 0.05), 2)) |
              np.isclose(sw["threshold"], t_best)].copy()
    for c in show.columns[1:]:
        show[c] = show[c].map(pct)
    show["threshold"] = show["threshold"].map(lambda x: f"{x:.2f}" + ("  <== dipilih" if np.isclose(x, t_best) else ""))
    print(show.to_string(index=False))
    print(f"\nAmbang dengan akurasi keseluruhan tertinggi: {tied.min():.2f} - {tied.max():.2f}; "
          f"dipilih nilai tengah = {t_best:.2f}")

    it, ot = res[res["in_topic"]], res[~res["in_topic"]]
    print(f"Skor top-1 pertanyaan dalam topik : min {it['top1_score'].min():.3f}, "
          f"median {it['top1_score'].median():.3f}")
    print(f"Skor top-1 pertanyaan luar topik  : max {ot['top1_score'].max():.3f}, "
          f"median {ot['top1_score'].median():.3f}")

    cv_mean, cv_std, cv_ts = cv_estimate(res)
    print(f"Estimasi 5-fold CV akurasi keseluruhan: {cv_mean * 100:.2f}% ± {cv_std * 100:.2f} "
          f"(ambang per fold: {cv_ts})")

    # ---- Model final ----
    bot.threshold = t_best
    avg_ms = time_responses(bot, ev["question"].tolist())
    m = metrics_at(res, t_best)
    print("\n" + "=" * 100)
    print("TABEL 3. Ringkasan model final")
    print("=" * 100)
    final = pd.DataFrame([
        ("Top-1 accuracy (50 pertanyaan dalam topik)", pct(it["top1_ok"].mean())),
        ("Top-3 accuracy (50 pertanyaan dalam topik)", pct(it["top3_ok"].mean())),
        (f"Akurasi jawab benar @ ambang {t_best:.2f}", pct(m["akurasi_jawab"])),
        (f"Pertanyaan dalam topik yang salah ditolak", pct(m["salah_tolak_dalam_topik"])),
        (f"Akurasi penolakan luar topik @ ambang {t_best:.2f}", pct(m["akurasi_penolakan"])),
        ("Akurasi keseluruhan (60 pertanyaan)", pct(m["akurasi_keseluruhan"])),
        ("Akurasi keseluruhan, estimasi 5-fold CV", f"{cv_mean * 100:.2f}% ± {cv_std * 100:.2f}"),
        ("Rata-rata waktu respons per pertanyaan", f"{avg_ms:.2f} ms"),
    ], columns=["Metrik", "Nilai"])
    print(final.to_string(index=False))

    # ---- Akurasi per kategori ----
    cat = faq.set_index(faq["id"].astype(int))["kategori"]
    it = it.assign(kategori=it["expected_id"].astype(int).map(cat))
    per_cat = it.groupby("kategori").agg(n=("top1_ok", "size"), top1=("top1_ok", "mean"),
                                        top3=("top3_ok", "mean"))
    per_cat["top1"] = per_cat["top1"].map(pct)
    per_cat["top3"] = per_cat["top3"].map(pct)
    print("\nTABEL 4. Top-1/Top-3 per kategori")
    print(per_cat.to_string())

    # ---- Daftar kesalahan ----
    q_of = faq.set_index(faq["id"].astype(int))["pertanyaan"]
    errors = res[(res["in_topic"] & ~(res["top1_ok"] & (res["top1_score"] >= t_best))) |
                 (~res["in_topic"] & (res["top1_score"] >= t_best))]
    print(f"\nTABEL 5. Kesalahan pada ambang {t_best:.2f} ({len(errors)} pertanyaan)")
    if len(errors):
        err = pd.DataFrame({
            "id": errors["eval_id"],
            "pertanyaan uji": errors["question"],
            "harapan": errors["expected_id"].astype(object).where(errors["in_topic"], "luar topik"),
            "top-1": errors["top1_id"].map(lambda i: f"{i}: {q_of[i][:40]}"),
            "skor": errors["top1_score"].round(3),
        })
        print(err.to_string(index=False))

    # ---- Uji deteksi darurat ----
    print("\nTABEL 6. Uji deteksi kata kunci darurat")
    em_rows, em_ok = [], 0
    for q, expected in EMERGENCY_TESTS:
        found = detect_emergency(q)
        ok = bool(found) == expected
        em_ok += ok
        em_rows.append({"pertanyaan": q, "harapan": "darurat" if expected else "bukan darurat",
                        "terdeteksi": ", ".join(found) if found else "-",
                        "hasil": "benar" if ok else "SALAH"})
    print(pd.DataFrame(em_rows).to_string(index=False))
    print(f"Deteksi darurat benar: {em_ok}/{len(EMERGENCY_TESTS)}")

    # ---- Simpan ----
    bot.save(DEFAULT_MODEL_PATH)
    res.drop(columns=["top3_ids"]).assign(
        top3_ids=[",".join(map(str, x)) for x in res["top3_ids"]]
    ).to_csv(HERE / "eval_results.csv", index=False)
    sw.to_csv(HERE / "threshold_sweep.csv", index=False)
    print(f"\nModel disimpan: {DEFAULT_MODEL_PATH.name} (ambang {t_best:.2f}); "
          f"hasil per pertanyaan: eval_results.csv; sapuan ambang: threshold_sweep.csv")


if __name__ == "__main__":
    main()
