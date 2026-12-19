"""
GrowWithMe! - Chatbot FAQ berbasis retrieval (NLP klasik, tanpa API eksternal / LLM). Versi 3.

Alur menjawab satu pertanyaan:
    1. Deteksi kata kunci darurat -> jika ada, langsung arahkan ke IGD (tanpa retrieval).
    2. Normalisasi teks: lowercase, hapus tanda baca, singkatan informal, kamus sinonim
       domain (synonyms.csv), lalu hapus stopword.
    3. Skor per FAQ = (1 - w) * skor pertanyaan + w * skor jawaban, dengan
         skor pertanyaan = kemiripan tertinggi ke pertanyaan utama / 8 variasinya
         skor jawaban    = kemiripan ke teks jawaban FAQ (bobot kecil w)
       Kemiripan = 0,5 * cosine TF-IDF word 1-2 gram + 0,5 * cosine TF-IDF char 3-5 gram.
    4. Tiga tingkat keyakinan:
         tinggi -> langsung tampilkan jawaban FAQ
         sedang -> "Mungkin maksud Anda:" + 3 pertanyaan FAQ teratas untuk dipilih
         rendah -> jawaban cadangan (sarankan bertanya ke tenaga kesehatan)

Contoh pemakaian:
    from chatbot import FAQChatbot
    bot = FAQChatbot.load()                 # model terkunci (faq_chatbot.joblib)
    r = bot.ask("bayi blm 6 bln blh makan?")
    if r["type"] == "saran":                # pengguna memilih salah satu saran
        r = bot.answer_by_id(r["suggestions"][0]["faq_id"])

Jalankan `python chatbot.py` untuk mencoba secara interaktif di terminal.
"""

import re
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

HERE = Path(__file__).resolve().parent
DEFAULT_FAQ_PATH = HERE / "faq.csv"
DEFAULT_SYNONYMS_PATH = HERE / "synonyms.csv"
DEFAULT_MODEL_PATH = HERE / "faq_chatbot.joblib"

# Nilai dikunci oleh `evaluate_chatbot.py tune` (lihat locked_config.json dan CLAUDE.md).
DEFAULT_THRESHOLD_LOW = 0.24      # skor < ini -> keyakinan rendah (jawaban cadangan)
DEFAULT_THRESHOLD_HIGH = 0.35     # skor >= ini -> keyakinan tinggi (langsung jawab)
DEFAULT_MIN_VOCAB_COVERAGE = 0.30 # cakupan kosakata < ini -> keyakinan rendah
DEFAULT_ANSWER_WEIGHT = 0.30      # bobot skor teks jawaban
DEFAULT_ALPHA = 0.5               # bobot word n-gram; (1 - alpha) untuk char n-gram
N_SUGGESTIONS = 3

REQUIRED_COLUMNS = ["id", "kategori", "pertanyaan", "variasi", "jawaban", "sumber", "perlu_cek"]

DISCLAIMER = (
    "Informasi ini bersifat edukasi dan bukan diagnosis medis. "
    "Untuk kondisi anak Anda, konsultasikan dengan tenaga kesehatan."
)

FALLBACK_ANSWER = (
    "Maaf, saya belum menemukan jawaban yang sesuai untuk pertanyaan ini. "
    "Untuk pertanyaan seputar kesehatan atau tumbuh kembang anak, sebaiknya tanyakan langsung "
    "ke dokter, bidan, atau petugas posyandu/puskesmas. Anda juga bisa mencoba menuliskan "
    "pertanyaan dengan kata-kata lain."
)

SUGGEST_INTRO = "Mungkin maksud Anda:"
SUGGEST_OUTRO = "Pilih salah satu, atau tuliskan pertanyaan Anda dengan kata lain."

EMERGENCY_ANSWER = (
    "Gejala yang Anda sebutkan bisa menandakan kondisi gawat darurat. "
    "Segera bawa anak ke IGD atau fasilitas kesehatan terdekat, atau hubungi layanan "
    "darurat 119. Jangan menunggu jawaban dari aplikasi ini."
)

EMPTY_ANSWER = "Silakan tuliskan pertanyaan Anda tentang tumbuh kembang anak."

# ---------------------------------------------------------------------------
# Preprocessing
# ---------------------------------------------------------------------------

# Singkatan / kata informal -> bentuk baku. Dicocokkan per token (kata utuh).
SLANG = {
    "yg": "yang",
    "gmn": "bagaimana", "gmna": "bagaimana", "gimana": "bagaimana", "bgmn": "bagaimana",
    "bgm": "bagaimana",
    "knp": "kenapa", "napa": "kenapa", "kpn": "kapan",
    "tdk": "tidak", "gak": "tidak", "ga": "tidak", "gk": "tidak", "nggak": "tidak",
    "ngga": "tidak", "enggak": "tidak", "engga": "tidak", "gamau": "tidak mau",
    "bb": "berat badan",
    "tb": "tinggi badan",
    "brp": "berapa", "bln": "bulan", "thn": "tahun",
    "sdh": "sudah", "udah": "sudah", "udh": "sudah", "blm": "belum",
    "dgn": "dengan", "utk": "untuk", "sy": "saya", "sya": "saya", "aja": "saja", "blh": "boleh",
    "krn": "karena", "jg": "juga", "tp": "tapi", "bener": "benar", "klo": "kalau",
    "kalo": "kalau", "pake": "pakai", "spaya": "supaya", "trs": "terus",
    "anakku": "anak saya", "bayiku": "bayi saya",
    "asip": "asi perah",
}

# Frasa multi-kata, diterapkan setelah tanda baca dihapus (mis. "MP-ASI" -> "mp asi").
PHRASES = [
    (r"\bmakanan pendamping asi\b", "mpasi"),
    (r"\bmp asi\b", "mpasi"),
    (r"\bz (score|skor)\b", "zscore"),
    (r"\bzskor\b", "zscore"),
]


def preprocess(text):
    """Lowercase, hapus tanda baca, normalisasi singkatan informal."""
    text = str(text).lower()
    text = re.sub(r"[^\w\s]", " ", text)          # tanda baca -> spasi
    text = re.sub(r"_", " ", text)
    text = re.sub(r"\b([a-z]+)2\b", r"\1", text)  # kata ulang informal: "naik2" -> "naik"
    text = re.sub(r"\s+", " ", text).strip()
    for pattern, repl in PHRASES:
        text = re.sub(pattern, repl, text)
    tokens = [SLANG.get(tok, tok) for tok in text.split()]
    return " ".join(tokens)


# Kata fungsi / kata tanya umum yang muncul di hampir semua pertanyaan dan tidak membedakan
# topik. "tidak" dan "belum" sengaja TIDAK dihapus karena mengubah makna.
STOPWORDS = {
    "apa", "apakah", "bagaimana", "kapan", "berapa", "mengapa", "kenapa", "siapa", "mana",
    "yang", "itu", "ini", "saya", "aku", "kami", "kita", "anda",
    "sih", "ya", "kah", "dong", "deh", "nih", "kok", "kan", "lah",
    "di", "ke", "dari", "dan", "atau", "untuk", "buat", "dengan", "pada", "dalam", "oleh",
    "adalah", "ada", "saja", "juga", "sudah", "akan", "lagi", "masih", "baru", "tapi",
    "harus", "perlu", "boleh", "bisa", "sebaiknya", "agar", "supaya", "kalau", "jika",
    "cara", "caranya", "umur", "usia", "sangat", "terus", "maksudnya", "artinya",
}


def load_synonyms(path=DEFAULT_SYNONYMS_PATH):
    """synonyms.csv (kanonik, varian dipisah '|') -> dict {varian_ternormalisasi: kanonik}."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    mapping = {}
    for row in df.itertuples(index=False):
        canon = row.kanonik.strip()
        for v in [canon] + row.varian.split("|"):
            v = preprocess(v)
            if not v:
                continue
            if v in mapping and mapping[v] != canon:
                raise ValueError(f"Varian '{v}' dipetakan ke dua kanonik: {mapping[v]} dan {canon}")
            mapping[v] = canon
    return mapping


def compile_synonyms(mapping):
    if not mapping:
        return None
    keys = sorted(mapping, key=len, reverse=True)   # frasa terpanjang dicocokkan lebih dulu
    return re.compile(r"\b(" + "|".join(map(re.escape, keys)) + r")\b"), mapping


def normalize_for_retrieval(text, remove_stopwords=True, synonyms=None):
    """Teks yang dipakai TF-IDF: preprocess() -> sinonim (satu kali lewat) -> hapus stopword."""
    clean = preprocess(text)
    if synonyms is not None:
        pattern, mapping = synonyms
        clean = pattern.sub(lambda m: mapping[m.group(1)], clean)
    if not remove_stopwords:
        return clean
    return " ".join(t for t in clean.split() if t not in STOPWORDS)


# ---------------------------------------------------------------------------
# Deteksi darurat (berbasis aturan, dijalankan SEBELUM retrieval; tidak memakai sinonim)
# ---------------------------------------------------------------------------

# (label, regex, boleh_dinegasikan). Regex dijalankan pada teks hasil preprocess().
EMERGENCY_RULES = [
    ("kejang", r"\bkejang\w*|\bstep\b", True),
    ("sesak napas", r"\bsesak\b|\b(susah|sulit|tidak bisa) (bernapas|bernafas|napas|nafas)\b", True),
    ("tidak sadar", r"\btidak sadar\w*|\bpingsan\b|\bhilang kesadaran\b", False),
    ("muntah terus-menerus", r"\bmuntah (terus|berulang|tidak berhenti|tiap kali)", True),
    ("dehidrasi", r"\bdehidrasi\b", True),
    ("bibir biru", r"\bbibir\w*( \w+){0,3} (biru|membiru|kebiruan)\b|\b(biru|membiru|kebiruan)\b( \w+){0,3} bibir", True),
]
NEGATIONS = {"tidak", "tanpa", "bukan", "belum"}

FEVER_PATTERN = r"\b(demam|panas|meriang)\b"
NEWBORN_PATTERN = r"\bbaru lahir\b|\bnewborn\b|\bneonatus\b|\bbaru (\d+ )?(hari|minggu)\b"
AGE_PATTERN = r"\b(\d+(?:[.,]\d+)?) ?(hari|minggu|bulan)\b"
NUMBER_WORDS = {"satu": "1", "dua": "2", "tiga": "3", "sebulan": "1 bulan",
                "seminggu": "1 minggu", "sehari": "1 hari"}


def _is_negated(text, start):
    before = text[:start].split()
    return bool(before) and before[-1] in NEGATIONS


def _young_infant(text):
    """True jika teks menyebut bayi berusia < 3 bulan."""
    if re.search(NEWBORN_PATTERN, text):
        return True
    words = " ".join(NUMBER_WORDS.get(w, w) for w in text.split())
    for num, unit in re.findall(AGE_PATTERN, words):
        value = float(num.replace(",", "."))
        months = {"hari": value / 30.4, "minggu": value / 4.345, "bulan": value}[unit]
        if months < 3:
            return True
    return False


def detect_emergency(text):
    """Kembalikan daftar label darurat yang terdeteksi (list kosong jika tidak ada)."""
    clean = preprocess(text)
    found = []
    for label, pattern, negatable in EMERGENCY_RULES:
        for m in re.finditer(pattern, clean):
            if negatable and _is_negated(clean, m.start()):
                continue
            found.append(label)
            break
    # Demam pada bayi < 3 bulan selalu perlu diperiksa segera.
    fever = [m for m in re.finditer(FEVER_PATTERN, clean) if not _is_negated(clean, m.start())]
    if fever and _young_infant(clean):
        found.append("demam pada bayi < 3 bulan")
    return found


# ---------------------------------------------------------------------------
# Tingkat keyakinan (dipakai bersama oleh ask() dan skrip tuning -> keputusan identik)
# ---------------------------------------------------------------------------

RENDAH, SEDANG, TINGGI = 0, 1, 2
TIER_NAMES = {RENDAH: "rendah", SEDANG: "sedang", TINGGI: "tinggi"}


def confidence_tier(score, vocab_coverage, threshold_low, threshold_high, min_vocab_coverage):
    """0 = rendah, 1 = sedang, 2 = tinggi. Bekerja untuk skalar maupun array NumPy."""
    low = (score < threshold_low) | (vocab_coverage < min_vocab_coverage)
    high = ~low & (score >= threshold_high)
    return np.where(low, RENDAH, np.where(high, TINGGI, SEDANG))


# ---------------------------------------------------------------------------
# Model retrieval
# ---------------------------------------------------------------------------

class FAQChatbot:
    RULE_PARAMS = ("threshold_low", "threshold_high", "min_vocab_coverage")

    def __init__(self, threshold_low=DEFAULT_THRESHOLD_LOW, threshold_high=DEFAULT_THRESHOLD_HIGH,
                 min_vocab_coverage=DEFAULT_MIN_VOCAB_COVERAGE,
                 answer_weight=DEFAULT_ANSWER_WEIGHT, alpha=DEFAULT_ALPHA,
                 word_ngram=(1, 2), char_ngram=(3, 5), remove_stopwords=True,
                 use_synonyms=True, synonyms_path=DEFAULT_SYNONYMS_PATH):
        self.threshold_low = threshold_low
        self.threshold_high = threshold_high
        self.min_vocab_coverage = min_vocab_coverage
        self.answer_weight = answer_weight
        self.alpha = alpha
        self.word_ngram = tuple(word_ngram)
        self.char_ngram = tuple(char_ngram)
        self.remove_stopwords = remove_stopwords
        self.use_synonyms = use_synonyms
        self.synonyms_path = Path(synonyms_path)
        self.is_fitted = False

    def _norm(self, text):
        return normalize_for_retrieval(text, self.remove_stopwords, self._syn)

    @staticmethod
    def _vectorizers(word_ngram, char_ngram):
        # Teks sudah dinormalisasi sendiri, jadi lowercase bawaan dimatikan.
        w = TfidfVectorizer(analyzer="word", ngram_range=word_ngram, token_pattern=r"(?u)\b\w+\b",
                            lowercase=False, sublinear_tf=True)
        c = TfidfVectorizer(analyzer="char_wb", ngram_range=char_ngram, lowercase=False,
                            sublinear_tf=True)
        return w, c

    # ---- training -------------------------------------------------------
    def fit(self, faq_path=DEFAULT_FAQ_PATH):
        df = pd.read_csv(faq_path, dtype=str, keep_default_na=False, encoding="utf-8")
        missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            raise ValueError(f"Kolom berikut tidak ada di {faq_path}: {missing}")
        df["id"] = df["id"].astype(int)
        if df["id"].duplicated().any():
            raise ValueError("Kolom id di faq.csv tidak unik.")

        self.synonyms = load_synonyms(self.synonyms_path) if self.use_synonyms else {}
        self._syn = compile_synonyms(self.synonyms)

        docs, doc_faq_idx = [], []
        for i, row in enumerate(df.itertuples(index=False)):
            for t in [row.pertanyaan] + [v for v in row.variasi.split("|") if v.strip()]:
                docs.append(self._norm(t))
                doc_faq_idx.append(i)
        answers = [self._norm(j) for j in df["jawaban"]]

        self.word_vec, self.char_vec = self._vectorizers(self.word_ngram, self.char_ngram)
        self.word_matrix = self.word_vec.fit_transform(docs)
        self.char_matrix = self.char_vec.fit_transform(docs)
        self.ans_word_vec, self.ans_char_vec = self._vectorizers(self.word_ngram, self.char_ngram)
        self.ans_word_matrix = self.ans_word_vec.fit_transform(answers)
        self.ans_char_matrix = self.ans_char_vec.fit_transform(answers)

        self.doc_faq_idx = np.array(doc_faq_idx)
        # Kosakata domain = kata (setelah normalisasi) di pertanyaan + variasi FAQ.
        self.vocab = sorted({tok for d in docs for tok in d.split()})
        self._vocab_set = set(self.vocab)
        self.faq = df.to_dict(orient="records")
        self.faq_ids = df["id"].to_numpy()
        self.sklearn_version = sklearn.__version__
        self.is_fitted = True
        return self

    # ---- scoring --------------------------------------------------------
    def score_components(self, text):
        """(skor pertanyaan per FAQ, skor jawaban per FAQ, cakupan kosakata)."""
        if not self.is_fitted:
            raise RuntimeError("Model belum dilatih. Panggil fit() atau load() dulu.")
        q = self._norm(text)
        mix = lambda w, c: self.alpha * w + (1 - self.alpha) * c
        doc = mix(linear_kernel(self.word_vec.transform([q]), self.word_matrix).ravel(),
                  linear_kernel(self.char_vec.transform([q]), self.char_matrix).ravel())
        q_faq = np.zeros(len(self.faq))
        np.maximum.at(q_faq, self.doc_faq_idx, doc)
        a_faq = mix(linear_kernel(self.ans_word_vec.transform([q]), self.ans_word_matrix).ravel(),
                    linear_kernel(self.ans_char_vec.transform([q]), self.ans_char_matrix).ravel())
        tokens = q.split()
        coverage = (sum(t in self._vocab_set for t in tokens) / len(tokens)) if tokens else 0.0
        return q_faq, a_faq, float(coverage)

    def analyze(self, text, k=N_SUGGESTIONS):
        q_faq, a_faq, coverage = self.score_components(text)
        scores = (1 - self.answer_weight) * q_faq + self.answer_weight * a_faq
        order = np.argsort(-scores, kind="stable")
        best = int(order[0])
        tier = int(confidence_tier(scores[best], coverage, **self.rule_params()))
        return {
            "best_idx": best,
            "top_idx": [int(i) for i in order[:k]],
            "top_ids": [int(self.faq_ids[i]) for i in order[:k]],
            "top_scores": [float(scores[i]) for i in order[:k]],
            "score": float(scores[best]),
            "vocab_coverage": coverage,
            "tier": tier,
        }

    def rule_params(self):
        return {p: getattr(self, p) for p in self.RULE_PARAMS}

    def top_k(self, text, k=3):
        """Daftar (faq_id, skor) teratas, tanpa tingkat keyakinan dan tanpa cek darurat."""
        a = self.analyze(text, k)
        return list(zip(a["top_ids"], a["top_scores"]))

    # ---- menjawab -------------------------------------------------------
    def ask(self, text):
        """Jawab satu pertanyaan. Mengembalikan dict dengan kunci:
        type ('faq' | 'saran' | 'cadangan' | 'darurat' | 'kosong'), confidence, answer,
        matched_question, score, source, kategori, faq_id, suggestions, disclaimer."""
        if not str(text).strip():
            return self._response("kosong", EMPTY_ANSWER)

        emergency = detect_emergency(text)
        if emergency:
            resp = self._response("darurat", EMERGENCY_ANSWER, kategori="darurat")
            resp["emergency_triggers"] = emergency
            return resp

        a = self.analyze(text)
        if a["tier"] == TINGGI:
            return self._faq_response(a["best_idx"], a["score"], "tinggi")
        if a["tier"] == SEDANG:
            suggestions = [{"faq_id": int(self.faq[i]["id"]),
                            "pertanyaan": self.faq[i]["pertanyaan"],
                            "score": round(s, 4)}
                           for i, s in zip(a["top_idx"], a["top_scores"])]
            lines = [SUGGEST_INTRO] + [f"{n}. {s['pertanyaan']}" for n, s in enumerate(suggestions, 1)]
            resp = self._response("saran", "\n".join(lines + [SUGGEST_OUTRO]), score=a["score"],
                                  confidence="sedang")
            resp["suggestions"] = suggestions
            return resp
        return self._response("cadangan", FALLBACK_ANSWER, score=a["score"], confidence="rendah")

    def answer_by_id(self, faq_id):
        """Jawaban untuk FAQ yang dipilih pengguna dari daftar saran."""
        idx = int(np.flatnonzero(self.faq_ids == int(faq_id))[0])
        return self._faq_response(idx, None, "dipilih")

    def _faq_response(self, idx, score, confidence):
        row = self.faq[idx]
        return self._response("faq", row["jawaban"], matched_question=row["pertanyaan"],
                              score=score, source=row["sumber"], kategori=row["kategori"],
                              faq_id=int(row["id"]), confidence=confidence)

    @staticmethod
    def _response(rtype, answer, matched_question=None, score=None, source=None,
                  kategori=None, faq_id=None, confidence=None):
        return {
            "type": rtype,
            "confidence": confidence,
            "answer": answer,
            "matched_question": matched_question,
            "score": None if score is None else round(score, 4),
            "source": source,
            "kategori": kategori,
            "faq_id": faq_id,
            "suggestions": [],
            "disclaimer": DISCLAIMER,
        }

    # ---- simpan / muat --------------------------------------------------
    SAVED_ATTRS = ("threshold_low", "threshold_high", "min_vocab_coverage", "answer_weight",
                   "alpha", "word_ngram", "char_ngram", "remove_stopwords", "use_synonyms",
                   "synonyms", "word_vec", "char_vec", "word_matrix", "char_matrix",
                   "ans_word_vec", "ans_char_vec", "ans_word_matrix", "ans_char_matrix",
                   "doc_faq_idx", "vocab", "faq", "faq_ids", "sklearn_version")

    def save(self, path=DEFAULT_MODEL_PATH):
        if not self.is_fitted:
            raise RuntimeError("Model belum dilatih.")
        joblib.dump({k: getattr(self, k) for k in self.SAVED_ATTRS}, path)
        return path

    @classmethod
    def load(cls, path=DEFAULT_MODEL_PATH):
        bundle = joblib.load(path)
        if bundle["sklearn_version"] != sklearn.__version__:
            warnings.warn(
                f"Model disimpan dengan scikit-learn {bundle['sklearn_version']}, "
                f"tetapi versi terpasang {sklearn.__version__}. Latih ulang jika ada masalah.")
        bot = cls()
        for k, v in bundle.items():
            setattr(bot, k, v)
        bot._syn = compile_synonyms(bot.synonyms)   # model membawa kamus sinonimnya sendiri
        bot._vocab_set = set(bot.vocab)
        bot.is_fitted = True
        return bot


if __name__ == "__main__":
    if DEFAULT_MODEL_PATH.exists():
        bot = FAQChatbot.load(DEFAULT_MODEL_PATH)
    else:
        bot = FAQChatbot().fit(DEFAULT_FAQ_PATH)
        bot.save(DEFAULT_MODEL_PATH)
    print("Chatbot GrowWithMe! v3. Ketik 'keluar' untuk berhenti.\n")
    while True:
        try:
            q = input("Anda : ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q.lower() in {"keluar", "exit", "quit"}:
            break
        r = bot.ask(q)
        print(f"Bot  : {r['answer']}")
        if r["type"] == "saran":
            pick = input("Pilih nomor (Enter untuk lewati): ").strip()
            if pick.isdigit() and 1 <= int(pick) <= len(r["suggestions"]):
                r = bot.answer_by_id(r["suggestions"][int(pick) - 1]["faq_id"])
                print(f"Bot  : {r['answer']}")
        if r["type"] == "faq":
            print(f"       [{r['confidence']} | cocok: '{r['matched_question']}' | sumber: {r['source']}]")
        print(f"       ({r['disclaimer']})\n")
