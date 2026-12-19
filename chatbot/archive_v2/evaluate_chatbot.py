"""
Evaluasi chatbot FAQ GrowWithMe! (versi 2: validasi terpisah dari uji akhir).

Mode:
    python chatbot/evaluate_chatbot.py tune
        Set VALIDASI (val_questions.csv). Membandingkan beberapa pendekatan penolakan
        pertanyaan di luar topik, memilih konfigurasi, lalu MENGUNCINYA
        (locked_config.json + faq_chatbot.joblib).
    python chatbot/evaluate_chatbot.py check
        Hanya cek kebocoran test_questions.csv terhadap faq.csv dan val_questions.csv.
        Tidak menghitung metrik apa pun.
    python chatbot/evaluate_chatbot.py test
        Set UJI AKHIR (test_questions.csv), memakai model terkunci tanpa tuning.
        Hanya boleh dijalankan SATU KALI; menolak jalan lagi jika test_run_log.json ada.

Definisi metrik:
    Top-1 / Top-3        : FAQ yang diharapkan ada di peringkat 1 / 3 besar (tanpa aturan penolakan)
    Jawab benar          : pertanyaan dalam topik yang dijawab dengan FAQ yang benar (lolos semua aturan)
    Salah tolak          : pertanyaan dalam topik yang ditolak (diberi jawaban cadangan)
    Tolak luar topik     : pertanyaan luar topik yang ditolak
    Keseluruhan          : (jawab benar + tolak luar topik yang benar) / semua pertanyaan

Target (dari tim): tolak luar topik >= 80% DAN jawab benar dalam topik >= 85%.
Batas 85% diterapkan pada "jawab benar" (bukan hanya top-1 retrieval), karena aturan
penolakan tidak mengubah peringkat, tetapi bisa menolak pertanyaan yang sebenarnya benar.
"""

import argparse
import datetime as dt
import hashlib
import itertools
import json
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold

from chatbot import (DEFAULT_FAQ_PATH, DEFAULT_MODEL_PATH, FAQChatbot, detect_emergency,
                     normalize_for_retrieval, preprocess, rejection_flags)

HERE = Path(__file__).resolve().parent
VAL_PATH = HERE / "val_questions.csv"
TEST_PATH = HERE / "test_questions.csv"
LOCK_PATH = HERE / "locked_config.json"
TEST_LOG_PATH = HERE / "test_run_log.json"

TARGET_REJECT = 0.80
TARGET_ANSWER = 0.85
NEAR_DUP_RATIO = 0.85   # kemiripan karakter >= ini dianggap hampir identik (bocor)
RETRIEVAL = {"alpha": 0.5, "remove_stopwords": True}  # desain retrieval sudah dikunci di v1

T = np.round(np.arange(0.0, 0.601, 0.01), 2)
W = np.round(np.arange(0.0, 0.501, 0.02), 2)
P = [0.0, 0.01] + list(np.round(np.arange(0.10, 1.001, 0.05), 2))
M = np.round(np.arange(0.0, 0.201, 0.01), 2)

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


# ---------------------------------------------------------------------------
# Utilitas
# ---------------------------------------------------------------------------

def pct(x):
    return f"{x * 100:.2f}%"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_questions(path):
    df = pd.read_csv(path, dtype={"question": str}, keep_default_na=True)
    df = df.rename(columns={df.columns[0]: "qid"})
    df["in_topic"] = df["expected_id"].notna()
    df["expected_id"] = df["expected_id"].astype("Int64")
    return df


def faq_texts(faq):
    out = []
    for r in faq.itertuples():
        out.append((f"faq {r.id} pertanyaan", r.pertanyaan))
        out += [(f"faq {r.id} variasi", v) for v in r.variasi.split("|")]
    return out


def leak_report(questions, refs):
    """Untuk setiap pertanyaan: identik setelah normalisasi? dan kemiripan karakter tertinggi."""
    ref_norm = [(name, txt, normalize_for_retrieval(txt), preprocess(txt)) for name, txt in refs]
    rows = []
    for q in questions:
        qn, qp = normalize_for_retrieval(q), preprocess(q)
        exact = [name for name, _, rn, _ in ref_norm if rn == qn]
        best = max(ref_norm, key=lambda r: SequenceMatcher(None, qp, r[3]).ratio())
        ratio = SequenceMatcher(None, qp, best[3]).ratio()
        rows.append({"question": q, "identik": bool(exact), "kemiripan_maks": round(ratio, 3),
                     "paling_mirip": f"{best[0]}: {best[1]}"})
    rep = pd.DataFrame(rows)
    rep["bocor"] = rep["identik"] | (rep["kemiripan_maks"] >= NEAR_DUP_RATIO)
    return rep


def print_leaks(rep, label):
    n = int(rep["bocor"].sum())
    print(f"Cek kebocoran {label}: {n} pertanyaan identik/hampir identik "
          f"(normalisasi sama atau kemiripan >= {NEAR_DUP_RATIO}).")
    top = rep.sort_values("kemiripan_maks", ascending=False).head(3)
    print("  3 pasangan paling mirip:")
    for r in top.itertuples():
        print(f"   {r.kemiripan_maks:.3f} | {r.question}  <->  {r.paling_mirip}")
    if n:
        print(rep[rep["bocor"]].to_string(index=False))
    return n


def features(bot, qs):
    rows = []
    for q in qs["question"]:
        a = bot.analyze(q)
        rows.append({"top1_id": a["top_ids"][0], "top3_ids": a["top_ids"], "score": a["score"],
                     "word_score": a["word_score"], "vocab_coverage": a["vocab_coverage"],
                     "margin": a["margin"], "darurat": bool(detect_emergency(q))})
    f = pd.concat([qs.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    f["top1_ok"] = f["in_topic"] & (f["top1_id"] == f["expected_id"])
    f["top3_ok"] = [bool(r.in_topic) and int(r.expected_id) in r.top3_ids for r in f.itertuples()]
    return f


# ---------------------------------------------------------------------------
# Grid search aturan penolakan (vektorisasi; memakai rejection_flags yang sama dengan ask())
# ---------------------------------------------------------------------------

def make_grid(t=T, w=(0.0,), p=(0.0,), m=(0.0,)):
    return pd.DataFrame(list(itertools.product(t, w, p, m)),
                        columns=["threshold", "min_word_score", "min_vocab_coverage", "min_margin"])


APPROACHES = {
    "A. Ambang skor saja (v1)": dict(),
    "B. + skor word minimum": dict(w=W),
    "C. + min. 1 kata ada di kosakata FAQ": dict(p=(0.01,)),
    "D. + cakupan kosakata FAQ minimum": dict(p=P),
    "E. + selisih skor #1-#2 minimum": dict(m=M),
    "F. + skor word + cakupan kosakata": dict(w=W, p=P),
}


def reject_matrix(f, grid):
    col = lambda name: grid[name].to_numpy()[:, None]
    flags = rejection_flags(f["score"].to_numpy()[None, :], f["word_score"].to_numpy()[None, :],
                            f["vocab_coverage"].to_numpy()[None, :], f["margin"].to_numpy()[None, :],
                            col("threshold"), col("min_word_score"),
                            col("min_vocab_coverage"), col("min_margin"))
    return np.logical_or.reduce(list(flags.values()))


def grid_metrics(f, grid):
    rej = reject_matrix(f, grid)
    it = f["in_topic"].to_numpy()
    ok = f["top1_ok"].to_numpy()
    answered_ok = ~rej[:, it] & ok[it][None, :]
    out = grid.copy()
    out["jawab_benar"] = answered_ok.mean(axis=1)
    out["salah_tolak"] = rej[:, it].mean(axis=1)
    out["tolak_luar"] = rej[:, ~it].mean(axis=1)
    out["keseluruhan"] = (answered_ok.sum(axis=1) + rej[:, ~it].sum(axis=1)) / len(f)
    return out


def select(gm):
    """Pilih konfigurasi: di antara yang jawab_benar >= 85%, maksimalkan tolak_luar, lalu
    jawab_benar. Jika masih seri, ambil konfigurasi yang paling dekat ke titik tengah
    kelompok seri (lebih jauh dari tepi -> lebih stabil). Jika tidak ada yang memenuhi
    85%, maksimalkan akurasi keseluruhan."""
    feas = gm[gm["jawab_benar"] >= TARGET_ANSWER - 1e-9]
    if len(feas):
        best = feas[np.isclose(feas["tolak_luar"], feas["tolak_luar"].max())]
        best = best[np.isclose(best["jawab_benar"], best["jawab_benar"].max())]
    else:
        best = gm[np.isclose(gm["keseluruhan"], gm["keseluruhan"].max())]
    params = best[list(FAQChatbot.RULE_PARAMS)].to_numpy(dtype=float)
    scale = np.where(params.max(axis=0) > 0, params.max(axis=0), 1.0)
    dist = (((params - params.mean(axis=0)) / scale) ** 2).sum(axis=1)
    return best.iloc[int(np.argmin(dist))]


def pooled_cv(f, grid, n_splits=5, seed=42):
    """Parameter dipilih di 4 fold, keputusan diambil di fold ke-5; hasil digabung."""
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    rej = np.zeros(len(f), dtype=bool)
    for tr, te in skf.split(f, f["in_topic"]):
        sel = select(grid_metrics(f.iloc[tr], grid))
        rej[te] = reject_matrix(f.iloc[te], pd.DataFrame([sel[list(FAQChatbot.RULE_PARAMS)]]))[0]
    it, ok = f["in_topic"].to_numpy(), f["top1_ok"].to_numpy()
    ans = ~rej[it] & ok[it]
    return {"jawab_benar": ans.mean(), "tolak_luar": rej[~it].mean(),
            "keseluruhan": (ans.sum() + rej[~it].sum()) / len(f)}


def fmt_params(row):
    parts = [f"ambang={row['threshold']:.2f}"]
    if row["min_word_score"] > 0:
        parts.append(f"word>={row['min_word_score']:.2f}")
    if row["min_vocab_coverage"] > 0:
        parts.append("kosakata>=1 kata" if np.isclose(row["min_vocab_coverage"], 0.01)
                     else f"cakupan>={row['min_vocab_coverage']:.2f}")
    if row["min_margin"] > 0:
        parts.append(f"selisih>={row['min_margin']:.2f}")
    return ", ".join(parts)


# ---------------------------------------------------------------------------
# Mode tune
# ---------------------------------------------------------------------------

def tune():
    faq = pd.read_csv(DEFAULT_FAQ_PATH, dtype=str, keep_default_na=False)
    val = load_questions(VAL_PATH)
    n_in, n_out = int(val["in_topic"].sum()), int((~val["in_topic"]).sum())
    print(f"SET VALIDASI: {len(val)} pertanyaan ({n_in} dalam topik, {n_out} luar topik)\n")
    if print_leaks(leak_report(val["question"], faq_texts(faq)), "validasi vs faq.csv"):
        sys.exit("Hentikan: perbaiki kebocoran di val_questions.csv dulu.")

    bot = FAQChatbot(**RETRIEVAL).fit(DEFAULT_FAQ_PATH)
    f = features(bot, val)
    print(f"Pertanyaan validasi yang memicu jalur darurat: {int(f['darurat'].sum())}")
    it, ot = f[f["in_topic"]], f[~f["in_topic"]]
    print(f"Retrieval (tidak bergantung aturan penolakan): top-1 {pct(it['top1_ok'].mean())}, "
          f"top-3 {pct(it['top3_ok'].mean())}\n")

    print("Distribusi fitur penolakan (median [min-maks]):")
    for c in ["score", "word_score", "vocab_coverage", "margin"]:
        print(f"  {c:15s} dalam topik {it[c].median():.3f} [{it[c].min():.3f}-{it[c].max():.3f}]"
              f" | luar topik {ot[c].median():.3f} [{ot[c].min():.3f}-{ot[c].max():.3f}]")

    # ---- Bandingkan pendekatan ----
    rows, grids, sels = [], {}, {}
    for name, spec in APPROACHES.items():
        grid = make_grid(**spec)
        gm = grid_metrics(f, grid)
        sel = select(gm)
        cv = pooled_cv(f, grid)
        grids[name], sels[name] = gm, sel
        meets = sel["tolak_luar"] >= TARGET_REJECT - 1e-9 and sel["jawab_benar"] >= TARGET_ANSWER - 1e-9
        rows.append({"Pendekatan": name, "Parameter terpilih": fmt_params(sel),
                     "Jawab benar": pct(sel["jawab_benar"]), "Salah tolak": pct(sel["salah_tolak"]),
                     "Tolak luar": pct(sel["tolak_luar"]), "Keseluruhan": pct(sel["keseluruhan"]),
                     "Target": "ya" if meets else "tidak",
                     "CV jawab": pct(cv["jawab_benar"]), "CV tolak": pct(cv["tolak_luar"]),
                     "CV keseluruhan": pct(cv["keseluruhan"]),
                     "_meets": meets, "_cv": cv["keseluruhan"], "_n": len(spec)})
    table = pd.DataFrame(rows)
    print("\n" + "=" * 110)
    print(f"TABEL 1. Pendekatan penolakan di set validasi (top-1 retrieval = {pct(it['top1_ok'].mean())} untuk semua)")
    print("         Kolom CV = 5-fold: parameter dipilih di 4 fold, diuji di fold ke-5 (lebih jujur).")
    print("=" * 110)
    print(table.drop(columns=["_meets", "_cv", "_n"]).to_string(index=False))

    # ---- Trade-off ----
    print("\nTABEL 2. Trade-off: jawab benar dalam topik TERTINGGI yang masih mungkin "
          "untuk setiap target penolakan luar topik")
    levels = [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    tr = {"Tolak luar >=": [pct(l) for l in levels]}
    for name, gm in grids.items():
        tr[name[:2]] = [pct(gm.loc[gm["tolak_luar"] >= l - 1e-9, "jawab_benar"].max()) for l in levels]
    print(pd.DataFrame(tr).to_string(index=False))

    # ---- Kunci konfigurasi ----
    cand = table[table["_meets"]]
    if len(cand):
        rule = "memenuhi target di validasi; CV keseluruhan tertinggi; jika seri, aturan paling sedikit"
    else:
        cand = table
        rule = "TIDAK ada yang memenuhi target; dipilih CV keseluruhan tertinggi"
    cand = cand.sort_values(["_cv", "_n"], ascending=[False, True])
    chosen = cand.iloc[0]["Pendekatan"]
    sel = sels[chosen]
    params = {p: float(sel[p]) for p in FAQChatbot.RULE_PARAMS}
    print(f"\nPENDEKATAN DIPILIH: {chosen}  ({rule})")
    print(f"Parameter dikunci: {fmt_params(sel)}")

    final = FAQChatbot(**RETRIEVAL, **params).fit(DEFAULT_FAQ_PATH)
    # Cek konsistensi: keputusan ask() harus sama dengan keputusan vektorisasi di atas.
    vec_rej = reject_matrix(f, pd.DataFrame([params]))[0]
    ask_rej = np.array([final.ask(q)["type"] == "cadangan" for q in val["question"]])
    assert (vec_rej == ask_rej).all(), "Keputusan ask() berbeda dengan simulasi tuning!"
    print(f"Cek konsistensi ask() vs simulasi tuning: identik untuk {len(val)}/{len(val)} pertanyaan.")

    # Rincian kesalahan konfigurasi terkunci
    q_of = faq.set_index(faq["id"].astype(int))["pertanyaan"]
    f["ditolak"] = vec_rej
    err = f[(f["in_topic"] & (f["ditolak"] | ~f["top1_ok"])) | (~f["in_topic"] & ~f["ditolak"])]
    print(f"\nTABEL 3. Kesalahan konfigurasi terkunci di validasi ({len(err)} pertanyaan)")
    print(pd.DataFrame({
        "id": err["qid"], "pertanyaan": err["question"],
        "harapan": err["expected_id"].astype(object).where(err["in_topic"], "luar topik"),
        "hasil": [("DITOLAK" if r.ditolak else f"{r.top1_id}: {q_of[r.top1_id][:35]}") for r in err.itertuples()],
        "skor": err["score"].round(3), "word": err["word_score"].round(3),
        "cakupan": err["vocab_coverage"].round(2),
    }).to_string(index=False))

    # Uji darurat
    em_ok = sum(bool(detect_emergency(q)) == exp for q, exp in EMERGENCY_TESTS)
    print(f"\nUji deteksi darurat: {em_ok}/{len(EMERGENCY_TESTS)} benar")

    times = []
    for q in val["question"].tolist() * 5:
        t0 = time.perf_counter(); final.ask(q); times.append(time.perf_counter() - t0)
    avg_ms = float(np.mean(times) * 1000)

    final.save(DEFAULT_MODEL_PATH)
    cv = pooled_cv(f, make_grid(**APPROACHES[chosen]))
    lock = {
        "dikunci_pada": dt.datetime.now().isoformat(timespec="seconds"),
        "pendekatan": chosen, "aturan_pemilihan": rule,
        "retrieval": {**RETRIEVAL, "word_ngram": [1, 2], "char_ngram": [3, 5]},
        "aturan_penolakan": params,
        "sha256_faq": sha256(DEFAULT_FAQ_PATH), "sha256_val": sha256(VAL_PATH),
        "hasil_validasi": {
            "n_dalam_topik": n_in, "n_luar_topik": n_out,
            "top1": float(it["top1_ok"].mean()), "top3": float(it["top3_ok"].mean()),
            "jawab_benar": float(sel["jawab_benar"]), "salah_tolak": float(sel["salah_tolak"]),
            "tolak_luar": float(sel["tolak_luar"]), "keseluruhan": float(sel["keseluruhan"]),
            "cv_jawab_benar": float(cv["jawab_benar"]), "cv_tolak_luar": float(cv["tolak_luar"]),
            "cv_keseluruhan": float(cv["keseluruhan"]), "waktu_ms": avg_ms,
        },
    }
    LOCK_PATH.write_text(json.dumps(lock, indent=2, ensure_ascii=False), encoding="utf-8")
    f.drop(columns=["top3_ids"]).assign(top3_ids=[",".join(map(str, x)) for x in f["top3_ids"]]
                                         ).to_csv(HERE / "val_results.csv", index=False)
    table.drop(columns=["_meets", "_cv", "_n"]).to_csv(HERE / "val_approaches.csv", index=False)
    print(f"Rata-rata waktu respons: {avg_ms:.2f} ms")
    print(f"\nDIKUNCI -> {LOCK_PATH.name}, {DEFAULT_MODEL_PATH.name}; rincian: val_results.csv, val_approaches.csv")


# ---------------------------------------------------------------------------
# Mode check & test
# ---------------------------------------------------------------------------

def check_test_leaks():
    faq = pd.read_csv(DEFAULT_FAQ_PATH, dtype=str, keep_default_na=False)
    val = load_questions(VAL_PATH)
    test = load_questions(TEST_PATH)
    bad_ids = set(test["expected_id"].dropna().astype(int)) - set(faq["id"].astype(int))
    print(f"SET UJI: {len(test)} pertanyaan ({int(test['in_topic'].sum())} dalam topik, "
          f"{int((~test['in_topic']).sum())} luar topik); expected_id tidak dikenal: {len(bad_ids)}")
    dup_internal = test["question"].map(normalize_for_retrieval).duplicated().sum()
    print(f"Duplikat di dalam set uji: {dup_internal}")
    n1 = print_leaks(leak_report(test["question"], faq_texts(faq)), "uji vs faq.csv")
    n2 = print_leaks(leak_report(test["question"],
                                 [(f"val {r.qid}", r.question) for r in val.itertuples()]),
                     "uji vs val_questions.csv")
    emer = [q for q in test["question"] if detect_emergency(q)]
    print(f"Pertanyaan uji yang akan memicu jalur darurat: {len(emer)} {emer if emer else ''}")
    return n1 + n2 + len(bad_ids) + dup_internal


def score_set(bot, qs):
    """Jalankan pipeline lengkap bot.ask() pada satu set pertanyaan dan hitung metriknya.
    (Perbaikan 18-12-2026: run uji pertama crash di sini karena pandas 3.x menolak
    `Series & list`; kolom benar/salah kini dihitung per baris. Tidak ada hasil yang
    sempat dihitung atau dilihat sebelum perbaikan.)"""
    rows = []
    for q in qs["question"]:
        t0 = time.perf_counter()
        r = bot.ask(q)
        ms = (time.perf_counter() - t0) * 1000
        top = [i for i, _ in bot.top_k(q, 3)]
        rows.append({"tipe_jawaban": r["type"], "faq_id": r["faq_id"], "skor": r["score"],
                     "alasan_tolak": ",".join(r.get("reject_reasons", [])), "top3_ids": top,
                     "waktu_ms": ms})
    res = pd.concat([qs.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    res["top1_ok"] = [bool(r.in_topic) and r.top3_ids[0] == int(r.expected_id) for r in res.itertuples()]
    res["top3_ok"] = [bool(r.in_topic) and int(r.expected_id) in r.top3_ids for r in res.itertuples()]
    res["jawab_benar"] = [bool(r.in_topic) and r.tipe_jawaban == "faq" and r.faq_id == int(r.expected_id)
                          for r in res.itertuples()]
    res["ditolak"] = res["tipe_jawaban"] != "faq"   # cadangan atau darurat
    it, ot = res[res["in_topic"]], res[~res["in_topic"]]
    m = {
        "top1": it["top1_ok"].mean(), "top3": it["top3_ok"].mean(),
        "jawab_benar": it["jawab_benar"].mean(), "salah_tolak": it["ditolak"].mean(),
        "tolak_luar": ot["ditolak"].mean(),
        "keseluruhan": (it["jawab_benar"].sum() + ot["ditolak"].sum()) / len(res),
        "waktu_ms": res["waktu_ms"].mean(),
    }
    return res, m


def test(force=False):
    if TEST_LOG_PATH.exists() and not force:
        sys.exit(f"Set uji SUDAH pernah dijalankan (lihat {TEST_LOG_PATH.name}). "
                 "Hasil resmi adalah hasil run pertama; tidak dijalankan ulang.")
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    if sha256(DEFAULT_FAQ_PATH) != lock["sha256_faq"]:
        sys.exit("faq.csv berubah sejak konfigurasi dikunci. Uji dibatalkan.")
    if check_test_leaks():
        sys.exit("Hentikan: ada kebocoran/masalah di test_questions.csv. Uji TIDAK dijalankan.")

    bot = FAQChatbot.load(DEFAULT_MODEL_PATH)
    assert bot.rule_params() == lock["aturan_penolakan"], "Model tidak sesuai konfigurasi terkunci."
    faq = pd.read_csv(DEFAULT_FAQ_PATH, dtype=str, keep_default_na=False)
    test_q = load_questions(TEST_PATH)
    res, m = score_set(bot, test_q)
    it_m = res["in_topic"]
    it, ot = res[it_m], res[~it_m]
    v = lock["hasil_validasi"]
    print("\n" + "=" * 90)
    print(f"HASIL: validasi vs uji akhir  (konfigurasi: {lock['pendekatan']})")
    print("=" * 90)
    comp = pd.DataFrame([
        ("Jumlah pertanyaan (dalam / luar topik)", f"{v['n_dalam_topik']} / {v['n_luar_topik']}",
         f"{len(it)} / {len(ot)}"),
        ("Top-1 accuracy", pct(v["top1"]), pct(m["top1"])),
        ("Top-3 accuracy", pct(v["top3"]), pct(m["top3"])),
        ("Jawab benar dalam topik", pct(v["jawab_benar"]), pct(m["jawab_benar"])),
        ("Dalam topik salah ditolak", pct(v["salah_tolak"]), pct(m["salah_tolak"])),
        ("Tolak luar topik", pct(v["tolak_luar"]), pct(m["tolak_luar"])),
        ("Akurasi keseluruhan", pct(v["keseluruhan"]), pct(m["keseluruhan"])),
        ("Rata-rata waktu respons", f"{v['waktu_ms']:.2f} ms", f"{m['waktu_ms']:.2f} ms"),
    ], columns=["Metrik", "Validasi (dipakai tuning)", "Uji akhir (sekali jalan)"])
    print(comp.to_string(index=False))
    print(f"\nTarget tolak luar >= 80%: {'tercapai' if m['tolak_luar'] >= TARGET_REJECT else 'TIDAK tercapai'}; "
          f"jawab benar >= 85%: {'tercapai' if m['jawab_benar'] >= TARGET_ANSWER else 'TIDAK tercapai'}")
    print(f"Jawaban darurat di set uji: {int((res['tipe_jawaban'] == 'darurat').sum())}")

    if "tipe" in res.columns:
        by = it.groupby("tipe").agg(n=("top1_ok", "size"), top1=("top1_ok", "mean"),
                                    jawab_benar=("jawab_benar", "mean"))
        by["top1"] = by["top1"].map(pct); by["jawab_benar"] = by["jawab_benar"].map(pct)
        print("\nPer gaya pertanyaan (dalam topik):")
        print(by.to_string())

    q_of = faq.set_index(faq["id"].astype(int))["pertanyaan"]
    err = res[(it_m & ~res["jawab_benar"]) | (~it_m & ~res["ditolak"])]
    print(f"\nKesalahan di set uji ({len(err)} pertanyaan):")
    if len(err):
        print(pd.DataFrame({
            "id": err["qid"], "pertanyaan": err["question"].str[:70],
            "harapan": err["expected_id"].astype(object).where(err["in_topic"], "luar topik"),
            "hasil": [("DITOLAK (" + r.alasan_tolak + ")" if r.ditolak
                       else f"{int(r.faq_id)}: {q_of[int(r.faq_id)][:30]}") for r in err.itertuples()],
            "skor": err["skor"],
        }).to_string(index=False))

    res.drop(columns=["top3_ids"]).assign(top3_ids=[",".join(map(str, x)) for x in res["top3_ids"]]
                                           ).to_csv(HERE / "test_results.csv", index=False)
    TEST_LOG_PATH.write_text(json.dumps({
        "dijalankan_pada": dt.datetime.now().isoformat(timespec="seconds"),
        "dipaksa_ulang": force, "sha256_test": sha256(TEST_PATH),
        "konfigurasi": lock["aturan_penolakan"], "pendekatan": lock["pendekatan"],
        "hasil": {k: float(v_) for k, v_ in m.items()},
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nTersimpan: test_results.csv, {TEST_LOG_PATH.name}")


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 80)
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["tune", "check", "test"])
    ap.add_argument("--force", action="store_true", help="paksa ulang uji (hasil tidak resmi)")
    args = ap.parse_args()
    if args.mode == "tune":
        tune()
    elif args.mode == "check":
        sys.exit(1 if check_test_leaks() else 0)
    else:
        test(force=args.force)
