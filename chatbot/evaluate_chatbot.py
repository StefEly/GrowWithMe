"""
Evaluasi chatbot FAQ GrowWithMe! - versi 3 (tiga tingkat keyakinan).

Mode:
    python chatbot/evaluate_chatbot.py tune
        Tuning HANYA di set validasi: val_questions.csv + val2_questions.csv (digabung).
        Membandingkan v2 (dari archive_v2/), ablasi v3, memilih parameter, lalu MENGUNCI
        konfigurasi (locked_config.json + faq_chatbot.joblib).
    python chatbot/evaluate_chatbot.py check --file <set_uji.csv>
        Hanya cek format dan kebocoran set uji tim terhadap faq.csv dan kedua set validasi.
    python chatbot/evaluate_chatbot.py test --file <set_uji.csv>
        Uji SATU KALI per file dengan model terkunci. Menolak jalan lagi jika log file itu ada.
        Format file: TEMPLATE_test_tim.csv (penulis, pertanyaan, expected_id, gaya).

Tingkat keyakinan: tinggi = langsung jawab; sedang = "Mungkin maksud Anda:" + 3 saran;
rendah = jawaban cadangan.

Metrik (pertanyaan dalam topik):
    Jawab benar langsung : tingkat tinggi DAN FAQ teratas benar
    Benar di 3 saran     : tingkat sedang DAN FAQ yang benar ada di 3 saran
    Terbantu             : jumlah keduanya
    Salah jawab langsung : tingkat tinggi tetapi FAQ teratas salah (kesalahan paling berbahaya)
Metrik (luar topik):
    Tolak luar topik     : tingkat rendah (jawaban cadangan)
    Luar topik -> saran / -> dijawab langsung

Aturan pemilihan (ditetapkan SEBELUM melihat hasil grid):
    Syarat  : tolak luar topik >= 80%, salah jawab langsung <= 5%, luar topik dijawab
              langsung <= 5% (semua di set validasi gabungan).
    Tujuan  : maksimalkan jawab benar langsung, lalu benar di 3 saran; jika masih seri,
              ambil parameter di tengah kelompok seri.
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

from chatbot import (DEFAULT_FAQ_PATH, DEFAULT_MODEL_PATH, DEFAULT_SYNONYMS_PATH, RENDAH, SEDANG,
                     TINGGI, FAQChatbot, confidence_tier, detect_emergency,
                     normalize_for_retrieval, preprocess)

HERE = Path(__file__).resolve().parent
VAL_SETS = {"val": HERE / "val_questions.csv", "val2": HERE / "val2_questions.csv"}
LOCK_PATH = HERE / "locked_config.json"
ARCHIVE_V2 = HERE / "archive_v2"

MIN_REJECT = 0.80
MAX_DIRECT_WRONG = 0.05
MAX_OFF_DIRECT = 0.05
NEAR_DUP_RATIO = 0.80

BETAS = [0.0, 0.1, 0.2, 0.3, 0.4]
COVERAGES = [0.0, 0.2, 0.3, 0.4, 0.5]
T_LOW = np.round(np.arange(0.10, 0.601, 0.01), 2)
T_HIGH = np.round(np.arange(0.10, 0.901, 0.01), 2)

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
    return "-" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x * 100:.2f}%"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_questions(path, set_name=None):
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    if "pertanyaan" in df.columns:                      # format TEMPLATE_test_tim.csv
        df = df.rename(columns={"pertanyaan": "question", "gaya": "tipe"})
        df.insert(0, "qid", range(1, len(df) + 1))
    else:
        df = df.rename(columns={df.columns[0]: "qid"})
    df = df[df["question"].str.strip() != ""].reset_index(drop=True)
    df["in_topic"] = df["expected_id"].str.strip() != ""
    df["expected_id"] = pd.to_numeric(df["expected_id"].where(df["in_topic"]), errors="coerce").astype("Int64")
    df["set"] = set_name or Path(path).stem
    return df


def load_validation():
    return pd.concat([load_questions(p, name) for name, p in VAL_SETS.items()], ignore_index=True)


def faq_texts(faq):
    out = []
    for r in faq.itertuples():
        out.append((f"faq {r.id} pertanyaan", r.pertanyaan))
        out += [(f"faq {r.id} variasi", v) for v in r.variasi.split("|")]
    return out


def leak_report(questions, refs, syn):
    norm = lambda t: normalize_for_retrieval(t, True, syn)
    ref = [(n, t, norm(t), preprocess(t)) for n, t in refs]
    rows = []
    for q in questions:
        qn, qp = norm(q), preprocess(q)
        best = max(ref, key=lambda r: SequenceMatcher(None, qp, r[3]).ratio())
        rows.append({"question": q, "identik": any(r[2] == qn for r in ref),
                     "kemiripan_maks": round(SequenceMatcher(None, qp, best[3]).ratio(), 3),
                     "paling_mirip": f"{best[0]}: {best[1]}"})
    rep = pd.DataFrame(rows)
    rep["bocor"] = rep["identik"] | (rep["kemiripan_maks"] > NEAR_DUP_RATIO)
    return rep


def print_leaks(rep, label):
    n = int(rep["bocor"].sum())
    print(f"Cek kebocoran {label}: {n} bocor (identik setelah normalisasi atau kemiripan > {NEAR_DUP_RATIO}); "
          f"kemiripan maksimum {rep['kemiripan_maks'].max():.3f}")
    if n:
        print(rep[rep["bocor"]].to_string(index=False))
    return n


# ---------------------------------------------------------------------------
# Metrik dari tingkat keyakinan (satu konfigurasi)
# ---------------------------------------------------------------------------

def outcome_metrics(in_topic, tier, top1_ok, top3_ok):
    """tier: 0/1/2, atau -1 untuk jalur darurat. Semua argumen array 1-D."""
    it, ot = in_topic, ~in_topic
    nin, nout = max(it.sum(), 1), max(ot.sum(), 1)
    m = {
        "jawab_langsung_benar": (it & (tier == TINGGI) & top1_ok).sum() / nin,
        "benar_di_saran": (it & (tier == SEDANG) & top3_ok).sum() / nin,
        "salah_jawab_langsung": (it & (tier == TINGGI) & ~top1_ok).sum() / nin,
        "saran_tanpa_jawaban_benar": (it & (tier == SEDANG) & ~top3_ok).sum() / nin,
        "dalam_topik_ditolak": (it & (tier == RENDAH)).sum() / nin,
        "tolak_luar_topik": (ot & (tier == RENDAH)).sum() / nout,
        "luar_topik_ke_saran": (ot & (tier == SEDANG)).sum() / nout,
        "luar_topik_dijawab": (ot & (tier == TINGGI)).sum() / nout,
        "darurat": (tier == -1).mean(),
    }
    m["terbantu"] = m["jawab_langsung_benar"] + m["benar_di_saran"]
    for name, code in [("tinggi", TINGGI), ("sedang", SEDANG), ("rendah", RENDAH)]:
        m[f"pct_{name}"] = (tier == code).mean()
        m[f"pct_{name}_dalam"] = (tier[it] == code).mean() if it.any() else np.nan
        m[f"pct_{name}_luar"] = (tier[ot] == code).mean() if ot.any() else np.nan
    return m


# ---------------------------------------------------------------------------
# Grid search (vektorisasi; memakai confidence_tier yang sama dengan ask())
# ---------------------------------------------------------------------------

def components(bot, qs):
    Q, A, C = [], [], []
    for q in qs["question"]:
        q_faq, a_faq, cov = bot.score_components(q)
        Q.append(q_faq); A.append(a_faq); C.append(cov)
    return np.array(Q), np.array(A), np.array(C)


def ranking(bot, qs, Q, A, beta):
    S = (1 - beta) * Q + beta * A
    order = np.argsort(-S, axis=1, kind="stable")
    idx_of = {int(i): k for k, i in enumerate(bot.faq_ids)}
    exp = np.array([idx_of.get(int(e), -1) if pd.notna(e) else -1 for e in qs["expected_id"]])
    top1 = order[:, 0]
    return {
        "score": S[np.arange(len(S)), top1],
        "top1_ok": qs["in_topic"].to_numpy() & (top1 == exp),
        "top3_ok": qs["in_topic"].to_numpy() & (order[:, :3] == exp[:, None]).any(axis=1),
        "top3_ids": [[int(bot.faq_ids[i]) for i in row[:3]] for row in order],
    }


def make_grid(betas, coverages, two_tier=False):
    rows = []
    for b, p, tl in itertools.product(betas, coverages, T_LOW):
        highs = [tl] if two_tier else T_HIGH[T_HIGH >= tl]
        rows += [(b, p, tl, th) for th in highs]
    return pd.DataFrame(rows, columns=["answer_weight", "min_vocab_coverage", "threshold_low", "threshold_high"])


def grid_metrics(bot, qs, Q, A, C, grid):
    it = qs["in_topic"].to_numpy()
    out = []
    for beta, g in grid.groupby("answer_weight", sort=False):
        r = ranking(bot, qs, Q, A, beta)
        tier = confidence_tier(r["score"][None, :], C[None, :],
                               g["threshold_low"].to_numpy()[:, None],
                               g["threshold_high"].to_numpy()[:, None],
                               g["min_vocab_coverage"].to_numpy()[:, None])
        nin, nout = it.sum(), (~it).sum()
        hi, mid, lo = tier == TINGGI, tier == SEDANG, tier == RENDAH
        g = g.copy()
        g["jawab_langsung_benar"] = (hi & r["top1_ok"])[:, it].sum(1) / nin
        g["benar_di_saran"] = (mid & r["top3_ok"])[:, it].sum(1) / nin
        g["salah_jawab_langsung"] = (hi & ~r["top1_ok"])[:, it].sum(1) / nin
        g["tolak_luar_topik"] = lo[:, ~it].sum(1) / nout
        g["luar_topik_dijawab"] = hi[:, ~it].sum(1) / nout
        g["terbantu"] = g["jawab_langsung_benar"] + g["benar_di_saran"]
        out.append(g)
    return pd.concat(out, ignore_index=True)


PARAMS = ["answer_weight", "min_vocab_coverage", "threshold_low", "threshold_high"]


def select(gm):
    feas = gm[(gm["tolak_luar_topik"] >= MIN_REJECT - 1e-9) &
              (gm["salah_jawab_langsung"] <= MAX_DIRECT_WRONG + 1e-9) &
              (gm["luar_topik_dijawab"] <= MAX_OFF_DIRECT + 1e-9)]
    feasible = len(feas) > 0
    if not feasible:   # cadangan: kesalahan langsung + luar topik terjawab paling sedikit
        feas = gm.assign(_bad=gm["salah_jawab_langsung"] + gm["luar_topik_dijawab"] - gm["tolak_luar_topik"])
        feas = feas[np.isclose(feas["_bad"], feas["_bad"].min())]
    best = feas[np.isclose(feas["jawab_langsung_benar"], feas["jawab_langsung_benar"].max())]
    best = best[np.isclose(best["benar_di_saran"], best["benar_di_saran"].max())]
    P = best[PARAMS].to_numpy(dtype=float)
    scale = np.where(np.ptp(P, axis=0) > 0, np.ptp(P, axis=0), 1.0)
    pick = best.iloc[int(np.argmin((((P - P.mean(0)) / scale) ** 2).sum(1)))]
    return pick, feasible


def apply_config(bot, qs, Q, A, C, params):
    r = ranking(bot, qs, Q, A, params["answer_weight"])
    tier = confidence_tier(r["score"], C, params["threshold_low"], params["threshold_high"],
                           params["min_vocab_coverage"]).astype(int)
    return tier, r


def pooled_cv(bot, qs, Q, A, C, grid, n_splits=5, seed=42):
    strat = qs["set"] + "_" + qs["in_topic"].astype(str)
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    tier = np.zeros(len(qs), dtype=int)
    top1 = np.zeros(len(qs), dtype=bool); top3 = np.zeros(len(qs), dtype=bool)
    for tr, te in skf.split(qs, strat):
        qtr = qs.iloc[tr].reset_index(drop=True)
        sel, _ = select(grid_metrics(bot, qtr, Q[tr], A[tr], C[tr], grid))
        qte = qs.iloc[te].reset_index(drop=True)
        t, r = apply_config(bot, qte, Q[te], A[te], C[te], {p: sel[p] for p in PARAMS})
        tier[te], top1[te], top3[te] = t, r["top1_ok"], r["top3_ok"]
    return tier, top1, top3


# ---------------------------------------------------------------------------
# v2 dari arsip (hasil sebenarnya, tidak dilatih ulang)
# ---------------------------------------------------------------------------

def v2_metrics():
    out = {}
    v = pd.read_csv(ARCHIVE_V2 / "val_results.csv")
    t = pd.read_csv(ARCHIVE_V2 / "test_results.csv")
    for name, df, ok_col in [("val", v, "top1_ok"), ("val2", t, "top1_ok")]:
        it = df["in_topic"].astype(bool).to_numpy()
        rej = df["ditolak"].astype(bool).to_numpy()
        tier = np.where(rej, RENDAH, TINGGI)
        top1 = df[ok_col].astype(bool).to_numpy()
        out[name] = outcome_metrics(it, tier, top1, np.zeros_like(top1))
    both = pd.concat([v.assign(s="val"), t.assign(s="val2")], ignore_index=True)
    it = both["in_topic"].astype(bool).to_numpy()
    rej = both["ditolak"].astype(bool).to_numpy()
    out["gabungan"] = outcome_metrics(it, np.where(rej, RENDAH, TINGGI),
                                      both["top1_ok"].astype(bool).to_numpy(), np.zeros(len(both), bool))
    return out


# ---------------------------------------------------------------------------
# Mode tune
# ---------------------------------------------------------------------------

def per_set(qs, tier, top1, top3):
    res = {}
    for name in ["val", "val2"]:
        m = (qs["set"] == name).to_numpy()
        res[name] = outcome_metrics(qs["in_topic"].to_numpy()[m], tier[m], top1[m], top3[m])
    res["gabungan"] = outcome_metrics(qs["in_topic"].to_numpy(), tier, top1, top3)
    return res


def fmt_params(p):
    return (f"w_jawaban={p['answer_weight']:.1f}, cakupan>={p['min_vocab_coverage']:.1f}, "
            f"rendah<{p['threshold_low']:.2f}, tinggi>={p['threshold_high']:.2f}")


ROW_LABELS = [
    ("jawab_langsung_benar", "Jawab benar langsung"),
    ("benar_di_saran", "Benar ada di 3 saran"),
    ("terbantu", "Terbantu (langsung + saran)"),
    ("salah_jawab_langsung", "Salah jawab langsung"),
    ("saran_tanpa_jawaban_benar", "Saran tanpa jawaban benar"),
    ("dalam_topik_ditolak", "Dalam topik ditolak"),
    ("tolak_luar_topik", "Tolak luar topik"),
    ("luar_topik_ke_saran", "Luar topik -> saran"),
    ("luar_topik_dijawab", "Luar topik -> dijawab langsung"),
    ("pct_tinggi", "% semua pertanyaan: tinggi"),
    ("pct_sedang", "% semua pertanyaan: sedang"),
    ("pct_rendah", "% semua pertanyaan: rendah"),
    ("pct_tinggi_dalam", "% dalam topik: tinggi"),
    ("pct_sedang_dalam", "% dalam topik: sedang"),
    ("pct_rendah_dalam", "% dalam topik: rendah"),
    ("pct_tinggi_luar", "% luar topik: tinggi"),
    ("pct_sedang_luar", "% luar topik: sedang"),
    ("pct_rendah_luar", "% luar topik: rendah"),
]


def tune():
    faq = pd.read_csv(DEFAULT_FAQ_PATH, dtype=str, keep_default_na=False)
    qs = load_validation()
    counts = qs.groupby("set")["in_topic"].agg(dalam="sum", total="size")
    print("SET VALIDASI:", ", ".join(f"{s} {int(r.dalam)} dalam + {int(r.total - r.dalam)} luar topik"
                                     for s, r in counts.iterrows()))
    var_n = sorted(set(faq["variasi"].str.count(r"\|") + 1))
    print(f"FAQ: {len(faq)} pasang, variasi per FAQ: {var_n}")

    full = FAQChatbot().fit(DEFAULT_FAQ_PATH)
    # (a) Semua teks FAQ: identik tanpa sinonim atau kemiripan > 0,8 (standar v2).
    leaks = print_leaks(leak_report(qs["question"], faq_texts(faq), None), "validasi vs semua teks FAQ")
    # (b) Variasi BARU v3 (posisi 4-8, ditulis setelah set validasi ada): juga identik DENGAN sinonim.
    new_vars = [(f"faq {r.id} variasi baru", v) for r in faq.itertuples() for v in r.variasi.split("|")[3:]]
    leaks += print_leaks(leak_report(qs["question"], new_vars, full._syn), "validasi vs variasi baru v3 (+sinonim)")
    if leaks:
        sys.exit("Hentikan: ada pertanyaan validasi yang bocor ke faq.csv.")
    info = leak_report(qs["question"], faq_texts(faq), full._syn)
    print(f"Info: {int(info['identik'].sum())} pertanyaan validasi menjadi identik dengan teks FAQ LAMA "
          f"setelah normalisasi sinonim (bukan penyalinan; efek kamus sinonim).")
    print(f"Pertanyaan validasi yang memicu jalur darurat: {sum(bool(detect_emergency(q)) for q in qs['question'])}\n")

    # ---- Konfigurasi yang dibandingkan (masing-masing dituning dengan aturan yang sama) ----
    variants = {
        "v3 tanpa sinonim": (dict(use_synonyms=False), DEFAULT_FAQ_PATH, BETAS, False),
        "v3 tanpa variasi tambahan (3 variasi)": (dict(), ARCHIVE_V2 / "faq.csv", BETAS, False),
        "v3 tanpa indeks jawaban": (dict(), DEFAULT_FAQ_PATH, [0.0], False),
        "v3 lengkap, 2 tingkat (tanpa saran)": (dict(), DEFAULT_FAQ_PATH, BETAS, True),
        "v3 lengkap": (dict(), DEFAULT_FAQ_PATH, BETAS, False),
    }
    v2 = v2_metrics()
    rows = [{"Konfigurasi": "v2 (arsip, aturan v2)", "Parameter": "ambang 0,34 + cakupan 0,30",
             "Syarat": "-", **{k: v2["gabungan"][k] for k in
                               ["jawab_langsung_benar", "benar_di_saran", "terbantu",
                                "salah_jawab_langsung", "tolak_luar_topik", "luar_topik_dijawab"]},
             "val": v2["val"]["jawab_langsung_benar"], "val2": v2["val2"]["jawab_langsung_benar"]}]
    store = {}
    for name, (kw, faq_path, betas, two_tier) in variants.items():
        bot = FAQChatbot(**kw).fit(faq_path)
        Q, A, C = components(bot, qs)
        grid = make_grid(betas, COVERAGES, two_tier)
        gm = grid_metrics(bot, qs, Q, A, C, grid)
        sel, feasible = select(gm)
        params = {p: float(sel[p]) for p in PARAMS}
        tier, r = apply_config(bot, qs, Q, A, C, params)
        ps = per_set(qs, tier, r["top1_ok"], r["top3_ok"])
        store[name] = dict(bot=bot, Q=Q, A=A, C=C, grid=grid, gm=gm, params=params, tier=tier, r=r,
                           ps=ps, feasible=feasible)
        g = ps["gabungan"]
        rows.append({"Konfigurasi": name, "Parameter": fmt_params(params),
                     "Syarat": "ya" if feasible else "TIDAK",
                     **{k: g[k] for k in ["jawab_langsung_benar", "benar_di_saran", "terbantu",
                                          "salah_jawab_langsung", "tolak_luar_topik", "luar_topik_dijawab"]},
                     "val": ps["val"]["jawab_langsung_benar"], "val2": ps["val2"]["jawab_langsung_benar"]})
    abl = pd.DataFrame(rows)
    show = abl.copy()
    for c in show.columns[3:]:
        show[c] = show[c].map(pct)
    show = show.rename(columns={"jawab_langsung_benar": "Langsung benar", "benar_di_saran": "Di 3 saran",
                                "terbantu": "Terbantu", "salah_jawab_langsung": "Salah langsung",
                                "tolak_luar_topik": "Tolak luar", "luar_topik_dijawab": "Luar dijawab",
                                "val": "Langsung benar (val)", "val2": "Langsung benar (val2)"})
    print("=" * 120)
    print("TABEL 1. Perbandingan konfigurasi pada validasi gabungan (setiap baris v3 dituning dengan aturan yang sama)")
    print("=" * 120)
    print(show.to_string(index=False))

    # ---- Konfigurasi terkunci: v3 lengkap ----
    S = store["v3 lengkap"]
    bot, params, ps = S["bot"], S["params"], S["ps"]
    print(f"\nKONFIGURASI DIKUNCI: v3 lengkap -> {fmt_params(params)} "
          f"(syarat {'terpenuhi' if S['feasible'] else 'TIDAK terpenuhi'})")

    print("\nTABEL 2. v2 vs v3 per set validasi")
    t2 = pd.DataFrame({"Metrik": [lab for _, lab in ROW_LABELS]})
    for s in ["val", "val2", "gabungan"]:
        t2[f"v2 {s}"] = [pct(v2[s][k]) if k in v2[s] else "-" for k, _ in ROW_LABELS]
        t2[f"v3 {s}"] = [pct(ps[s][k]) for k, _ in ROW_LABELS]
    print(t2.to_string(index=False))

    # ---- Trade-off ----
    gm = S["gm"]
    ok_rej = gm[(gm["tolak_luar_topik"] >= MIN_REJECT - 1e-9) & (gm["luar_topik_dijawab"] <= MAX_OFF_DIRECT + 1e-9)]
    print("\nTABEL 3. Trade-off (v3 lengkap): batas salah jawab langsung vs hasil terbaik yang mungkin "
          "(tolak luar >= 80%, luar dijawab <= 5%)")
    tr = []
    for cap in [0.0, 0.025, 0.05, 0.10, 0.15]:
        sub = ok_rej[ok_rej["salah_jawab_langsung"] <= cap + 1e-9]
        if len(sub):
            b = sub.sort_values(["jawab_langsung_benar", "benar_di_saran"], ascending=False).iloc[0]
            tr.append((pct(cap), pct(b["jawab_langsung_benar"]), pct(b["benar_di_saran"]),
                       pct(b["terbantu"]), pct(b["salah_jawab_langsung"])))
        else:
            tr.append((pct(cap), "-", "-", "-", "-"))
    print(pd.DataFrame(tr, columns=["Salah langsung <=", "Langsung benar", "Di 3 saran", "Terbantu",
                                    "Salah langsung"]).to_string(index=False))

    # ---- CV ----
    cv_tier, cv1, cv3 = pooled_cv(bot, qs, S["Q"], S["A"], S["C"], S["grid"])
    cv = per_set(qs, cv_tier, cv1, cv3)
    print("\nTABEL 4. Estimasi 5-fold CV (parameter dipilih di 4 fold, keputusan di fold ke-5)")
    keys = ["jawab_langsung_benar", "benar_di_saran", "terbantu", "salah_jawab_langsung",
            "tolak_luar_topik", "luar_topik_dijawab"]
    t4 = pd.DataFrame({"Metrik": [l for k, l in ROW_LABELS if k in keys]})
    for s in ["val", "val2", "gabungan"]:
        t4[f"in-sample {s}"] = [pct(ps[s][k]) for k, _ in ROW_LABELS if k in keys]
        t4[f"CV {s}"] = [pct(cv[s][k]) for k, _ in ROW_LABELS if k in keys]
    print(t4.to_string(index=False))

    # ---- Simpan & cek konsistensi ----
    final = FAQChatbot(**params).fit(DEFAULT_FAQ_PATH)
    type_to_tier = {"faq": TINGGI, "saran": SEDANG, "cadangan": RENDAH, "darurat": -1}
    asked = [final.ask(q) for q in qs["question"]]
    ask_tier = np.array([type_to_tier[a["type"]] for a in asked])
    assert (ask_tier == S["tier"]).all(), "Tingkat keyakinan ask() berbeda dengan simulasi tuning!"
    for a, top in zip(asked, S["r"]["top3_ids"]):
        if a["type"] == "faq":
            assert a["faq_id"] == top[0]
        if a["type"] == "saran":
            assert [s["faq_id"] for s in a["suggestions"]] == top
    print(f"\nCek konsistensi ask() vs simulasi tuning: identik untuk {len(qs)}/{len(qs)} pertanyaan "
          "(tingkat, FAQ jawaban, dan 3 saran).")
    em_ok = sum(bool(detect_emergency(q)) == exp for q, exp in EMERGENCY_TESTS)
    print(f"Uji deteksi darurat: {em_ok}/{len(EMERGENCY_TESTS)} benar")
    t0 = time.perf_counter()
    for q in qs["question"].tolist() * 3:
        final.ask(q)
    avg_ms = (time.perf_counter() - t0) / (3 * len(qs)) * 1000
    print(f"Rata-rata waktu respons: {avg_ms:.2f} ms")

    # Kesalahan terpenting (salah jawab langsung / luar topik dijawab langsung)
    q_of = faq.set_index(faq["id"].astype(int))["pertanyaan"]
    r = S["r"]
    bad = qs.assign(tier=S["tier"], top1=[t[0] for t in r["top3_ids"]], score=r["score"].round(3),
                    top1_ok=r["top1_ok"], top3_ok=r["top3_ok"])
    worst = bad[((bad["in_topic"]) & (bad["tier"] == TINGGI) & ~bad["top1_ok"]) |
                ((~bad["in_topic"]) & (bad["tier"] == TINGGI))]
    print(f"\nTABEL 5. Salah jawab langsung / luar topik dijawab langsung ({len(worst)})")
    if len(worst):
        print(pd.DataFrame({"set": worst["set"], "id": worst["qid"], "pertanyaan": worst["question"].str[:65],
                            "harapan": worst["expected_id"].astype(object).where(worst["in_topic"], "luar topik"),
                            "dijawab": [f"{t}: {q_of[t][:30]}" for t in worst["top1"]],
                            "skor": worst["score"]}).to_string(index=False))

    final.save(DEFAULT_MODEL_PATH)
    lock = {
        "versi": "v3", "dikunci_pada": dt.datetime.now().isoformat(timespec="seconds"),
        "aturan_pemilihan": {"tolak_luar_min": MIN_REJECT, "salah_langsung_maks": MAX_DIRECT_WRONG,
                             "luar_dijawab_maks": MAX_OFF_DIRECT,
                             "tujuan": "maks jawab benar langsung, lalu benar di 3 saran"},
        "syarat_terpenuhi": bool(S["feasible"]),
        "retrieval": {"alpha": final.alpha, "word_ngram": list(final.word_ngram),
                      "char_ngram": list(final.char_ngram), "remove_stopwords": final.remove_stopwords,
                      "use_synonyms": final.use_synonyms},
        "parameter": params,
        "sha256": {"faq": sha256(DEFAULT_FAQ_PATH), "synonyms": sha256(DEFAULT_SYNONYMS_PATH),
                   **{k: sha256(p) for k, p in VAL_SETS.items()}},
        "hasil_validasi": {s: {k: float(v) for k, v in ps[s].items()} for s in ps},
        "cv_validasi": {s: {k: float(v) for k, v in cv[s].items()} for s in cv},
        "waktu_ms": avg_ms,
    }
    LOCK_PATH.write_text(json.dumps(lock, indent=2, ensure_ascii=False), encoding="utf-8")
    bad.assign(top3_ids=[",".join(map(str, t)) for t in r["top3_ids"]],
               tingkat=[{0: "rendah", 1: "sedang", 2: "tinggi"}[t] for t in S["tier"]]
               ).to_csv(HERE / "val_results.csv", index=False)
    abl.to_csv(HERE / "tune_comparison.csv", index=False)
    print(f"\nDIKUNCI -> {LOCK_PATH.name}, {DEFAULT_MODEL_PATH.name}; rincian: val_results.csv, tune_comparison.csv")


# ---------------------------------------------------------------------------
# Mode check & test (untuk set uji yang ditulis tim)
# ---------------------------------------------------------------------------

def check_test(path):
    faq = pd.read_csv(DEFAULT_FAQ_PATH, dtype=str, keep_default_na=False)
    test = load_questions(path)
    val = load_validation()
    bot = FAQChatbot.load(DEFAULT_MODEL_PATH)
    problems = 0
    if len(test) == 0:
        print(f"{Path(path).name} belum berisi pertanyaan.")
        return 1
    bad_ids = set(test["expected_id"].dropna().astype(int)) - set(faq["id"].astype(int))
    print(f"SET UJI {Path(path).name}: {len(test)} pertanyaan ({int(test['in_topic'].sum())} dalam topik, "
          f"{int((~test['in_topic']).sum())} luar topik); expected_id tidak dikenal: {sorted(bad_ids)}")
    problems += len(bad_ids)
    dup = test["question"].map(lambda t: normalize_for_retrieval(t, True, bot._syn)).duplicated().sum()
    print(f"Duplikat di dalam set uji: {dup}")
    problems += dup
    # Identik tanpa sinonim atau kemiripan > 0,8 = bocor (parafrase sah yang baru sama setelah
    # sinonim tidak dihitung bocor, karena penulis tim tidak melihat faq.csv).
    problems += print_leaks(leak_report(test["question"], faq_texts(faq), None), "uji vs faq.csv")
    problems += print_leaks(leak_report(test["question"],
                                        [(f"{r.set} {r.qid}", r.question) for r in val.itertuples()], None),
                            "uji vs set validasi")
    emer = [q for q in test["question"] if detect_emergency(q)]
    print(f"Pertanyaan uji yang memicu jalur darurat: {len(emer)} {emer if emer else ''}")
    return problems


def test(path, force=False):
    path = Path(path).resolve()
    log_path = HERE / f"test_log_{path.stem}.json"
    if log_path.exists() and not force:
        sys.exit(f"{path.name} SUDAH pernah diuji (lihat {log_path.name}). Hasil resmi = run pertama.")
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    for key, p in [("faq", DEFAULT_FAQ_PATH), ("synonyms", DEFAULT_SYNONYMS_PATH)]:
        if sha256(p) != lock["sha256"][key]:
            sys.exit(f"{p.name} berubah sejak konfigurasi dikunci. Uji dibatalkan.")
    if check_test(path):
        sys.exit("Hentikan: ada masalah/kebocoran di set uji. Uji TIDAK dijalankan.")
    bot = FAQChatbot.load(DEFAULT_MODEL_PATH)
    assert {p: getattr(bot, p) for p in PARAMS} == lock["parameter"], "Model tidak sesuai konfigurasi terkunci."
    qs = load_questions(path)
    type_to_tier = {"faq": TINGGI, "saran": SEDANG, "cadangan": RENDAH, "darurat": -1}
    rows = []
    for q, e in zip(qs["question"], qs["expected_id"]):
        t0 = time.perf_counter()
        a = bot.ask(q)
        ms = (time.perf_counter() - t0) * 1000
        top3 = [i for i, _ in bot.top_k(q, 3)]
        exp = None if pd.isna(e) else int(e)
        rows.append({"tingkat": type_to_tier[a["type"]], "tipe_jawaban": a["type"], "faq_id": a["faq_id"],
                     "saran": ",".join(str(s["faq_id"]) for s in a["suggestions"]), "skor": a["score"],
                     "top1_ok": exp is not None and top3[0] == exp, "top3_ok": exp is not None and exp in top3,
                     "waktu_ms": ms})
    res = pd.concat([qs, pd.DataFrame(rows)], axis=1)
    m = outcome_metrics(res["in_topic"].to_numpy(), res["tingkat"].to_numpy(),
                        res["top1_ok"].to_numpy(), res["top3_ok"].to_numpy())
    v = lock["hasil_validasi"]["gabungan"]
    print("\n" + "=" * 80)
    print(f"HASIL UJI {path.name} (sekali jalan) vs validasi gabungan")
    print("=" * 80)
    print(pd.DataFrame([(lab, pct(v[k]), pct(m[k])) for k, lab in ROW_LABELS],
                       columns=["Metrik", "Validasi (tuning)", "Uji tim"]).to_string(index=False))
    print(f"Rata-rata waktu respons: {res['waktu_ms'].mean():.2f} ms")
    res.to_csv(HERE / f"test_results_{path.stem}.csv", index=False)
    log_path.write_text(json.dumps({"file": path.name, "sha256": sha256(path), "dipaksa_ulang": force,
                                    "dijalankan_pada": dt.datetime.now().isoformat(timespec="seconds"),
                                    "parameter": lock["parameter"],
                                    "hasil": {k: float(x) for k, x in m.items()}}, indent=2), encoding="utf-8")
    print(f"Tersimpan: test_results_{path.stem}.csv, {log_path.name}")


if __name__ == "__main__":
    pd.set_option("display.width", 260)
    pd.set_option("display.max_colwidth", 80)
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["tune", "check", "test"])
    ap.add_argument("--file", help="set uji tim (format TEMPLATE_test_tim.csv)")
    ap.add_argument("--force", action="store_true", help="paksa ulang uji (hasil tidak resmi)")
    args = ap.parse_args()
    if args.mode == "tune":
        tune()
    else:
        if not args.file:
            sys.exit("--file wajib untuk mode check/test")
        if args.mode == "check":
            sys.exit(1 if check_test(args.file) else 0)
        test(args.file, force=args.force)
