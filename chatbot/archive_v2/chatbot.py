"""
GrowWithMe! - Chatbot FAQ berbasis retrieval (NLP klasik, tanpa API eksternal / LLM).

Alur menjawab satu pertanyaan:
    1. Deteksi kata kunci darurat  -> jika ada, langsung arahkan ke IGD (tanpa retrieval).
    2. Preprocessing teks           -> lowercase, hapus tanda baca, normalisasi singkatan.
    3. TF-IDF (word 1-2 gram + char 3-5 gram) -> cosine similarity ke semua pertanyaan
       dan variasi di faq.csv. Skor per FAQ = skor tertinggi di antara pertanyaan/variasinya.
    4. Jika skor < ambang batas     -> jawaban cadangan (sarankan tanya ke tenaga kesehatan).
       Jika tidak                   -> jawaban FAQ yang sudah dikurasi.

Contoh pemakaian:
    from chatbot import FAQChatbot
    bot = FAQChatbot().fit("faq.csv")
    bot.save("faq_chatbot.joblib")
    bot = FAQChatbot.load("faq_chatbot.joblib")
    print(bot.ask("umur brp bayi boleh mpasi?"))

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
DEFAULT_MODEL_PATH = HERE / "faq_chatbot.joblib"

# Aturan penolakan. Nilai dikunci oleh `evaluate_chatbot.py tune` (lihat locked_config.json
# dan CLAUDE.md, Fitur 1). Nilai 0 berarti aturan tersebut tidak aktif.
DEFAULT_THRESHOLD = 0.34          # skor gabungan minimum
DEFAULT_MIN_WORD_SCORE = 0.0      # skor cosine word n-gram minimum untuk kandidat #1
DEFAULT_MIN_VOCAB_COVERAGE = 0.30 # proporsi kata pertanyaan yang ada di kosakata FAQ
DEFAULT_MIN_MARGIN = 0.0          # selisih skor kandidat #1 dan #2
# Bobot skor word n-gram; (1 - ALPHA) untuk char n-gram.
DEFAULT_ALPHA = 0.5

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
    "knp": "kenapa", "napa": "kenapa",
    "tdk": "tidak", "gak": "tidak", "ga": "tidak", "gk": "tidak", "nggak": "tidak",
    "ngga": "tidak", "enggak": "tidak", "engga": "tidak",
    "bb": "berat badan",
    "tb": "tinggi badan",
    "brp": "berapa", "bln": "bulan", "thn": "tahun",
    "sdh": "sudah", "udah": "sudah", "udh": "sudah", "blm": "belum",
    "dgn": "dengan", "utk": "untuk", "sy": "saya", "aja": "saja", "blh": "boleh",
    "krn": "karena", "jg": "juga", "tp": "tapi", "bener": "benar",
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


def normalize_for_retrieval(text, remove_stopwords=True):
    """Teks yang dipakai TF-IDF: preprocess() + (opsional) hapus stopword."""
    clean = preprocess(text)
    if not remove_stopwords:
        return clean
    return " ".join(t for t in clean.split() if t not in STOPWORDS)


# ---------------------------------------------------------------------------
# Deteksi darurat (berbasis aturan, dijalankan SEBELUM retrieval)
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
# Model retrieval
# ---------------------------------------------------------------------------

def rejection_flags(score, word_score, vocab_coverage, margin, threshold,
                    min_word_score=0.0, min_vocab_coverage=0.0, min_margin=0.0):
    """Aturan penolakan (pertanyaan dianggap di luar cakupan FAQ jika SALAH SATU terpenuhi).
    Bekerja untuk skalar maupun array NumPy, sehingga dipakai bersama oleh ask() dan
    oleh skrip tuning; keputusan keduanya dijamin identik."""
    return {
        "skor_rendah": score < threshold,
        "skor_word_rendah": word_score < min_word_score,
        "kosakata_asing": vocab_coverage < min_vocab_coverage,
        "selisih_kecil": margin < min_margin,
    }


class FAQChatbot:
    RULE_PARAMS = ("threshold", "min_word_score", "min_vocab_coverage", "min_margin")

    def __init__(self, threshold=DEFAULT_THRESHOLD, alpha=DEFAULT_ALPHA,
                 word_ngram=(1, 2), char_ngram=(3, 5), remove_stopwords=True,
                 min_word_score=DEFAULT_MIN_WORD_SCORE,
                 min_vocab_coverage=DEFAULT_MIN_VOCAB_COVERAGE,
                 min_margin=DEFAULT_MIN_MARGIN):
        self.threshold = threshold
        self.min_word_score = min_word_score
        self.min_vocab_coverage = min_vocab_coverage
        self.min_margin = min_margin
        self.alpha = alpha
        self.remove_stopwords = remove_stopwords
        self.word_ngram = tuple(word_ngram)
        self.char_ngram = tuple(char_ngram)
        self.is_fitted = False

    # ---- training -------------------------------------------------------
    def fit(self, faq_path=DEFAULT_FAQ_PATH):
        df = pd.read_csv(faq_path, dtype=str, keep_default_na=False, encoding="utf-8")
        missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            raise ValueError(f"Kolom berikut tidak ada di {faq_path}: {missing}")
        df["id"] = df["id"].astype(int)
        if df["id"].duplicated().any():
            raise ValueError("Kolom id di faq.csv tidak unik.")

        docs, doc_faq_idx = [], []
        for i, row in enumerate(df.itertuples(index=False)):
            texts = [row.pertanyaan] + [v for v in row.variasi.split("|") if v.strip()]
            for t in texts:
                docs.append(normalize_for_retrieval(t, self.remove_stopwords))
                doc_faq_idx.append(i)

        # Teks sudah di-preprocess sendiri, jadi lowercase bawaan dimatikan.
        self.word_vec = TfidfVectorizer(analyzer="word", ngram_range=self.word_ngram,
                                        token_pattern=r"(?u)\b\w+\b",
                                        lowercase=False, sublinear_tf=True)
        self.char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=self.char_ngram,
                                        lowercase=False, sublinear_tf=True)
        self.word_matrix = self.word_vec.fit_transform(docs)
        self.char_matrix = self.char_vec.fit_transform(docs)
        self.doc_faq_idx = np.array(doc_faq_idx)
        # Kosakata domain = semua kata (setelah normalisasi) di pertanyaan + variasi FAQ.
        self.vocab = sorted({tok for d in docs for tok in d.split()})
        self._vocab_set = set(self.vocab)
        self.faq = df.to_dict(orient="records")
        self.faq_ids = df["id"].to_numpy()
        self.sklearn_version = sklearn.__version__
        self.is_fitted = True
        return self

    # ---- scoring --------------------------------------------------------
    def _per_faq(self, doc_scores):
        out = np.zeros(len(self.faq))
        np.maximum.at(out, self.doc_faq_idx, doc_scores)
        return out

    def analyze(self, text, k=3):
        """Skor retrieval + fitur untuk aturan penolakan (tanpa cek darurat)."""
        if not self.is_fitted:
            raise RuntimeError("Model belum dilatih. Panggil fit() atau load() dulu.")
        q = normalize_for_retrieval(text, self.remove_stopwords)
        word_sim = linear_kernel(self.word_vec.transform([q]), self.word_matrix).ravel()
        char_sim = linear_kernel(self.char_vec.transform([q]), self.char_matrix).ravel()
        faq_scores = self._per_faq(self.alpha * word_sim + (1 - self.alpha) * char_sim)
        word_faq = self._per_faq(word_sim)
        order = np.argsort(-faq_scores)
        best = order[0]
        tokens = q.split()
        coverage = (sum(t in self._vocab_set for t in tokens) / len(tokens)) if tokens else 0.0
        return {
            "best_idx": int(best),
            "top_ids": [int(self.faq_ids[i]) for i in order[:k]],
            "top_scores": [float(faq_scores[i]) for i in order[:k]],
            "score": float(faq_scores[best]),
            "word_score": float(word_faq[best]),
            "vocab_coverage": float(coverage),
            "margin": float(faq_scores[best] - faq_scores[order[1]]),
        }

    def rule_params(self):
        return {p: getattr(self, p) for p in self.RULE_PARAMS}

    def top_k(self, text, k=3):
        """Daftar (faq_id, skor) teratas, tanpa aturan penolakan dan tanpa cek darurat."""
        a = self.analyze(text, k)
        return list(zip(a["top_ids"], a["top_scores"]))

    # ---- menjawab -------------------------------------------------------
    def ask(self, text):
        """Jawab satu pertanyaan. Mengembalikan dict:
        type, answer, matched_question, score, source, kategori, disclaimer."""
        if not str(text).strip():
            return self._response("kosong", EMPTY_ANSWER)

        emergency = detect_emergency(text)
        if emergency:
            resp = self._response("darurat", EMERGENCY_ANSWER, kategori="darurat")
            resp["emergency_triggers"] = emergency
            return resp

        a = self.analyze(text)
        score = a["score"]
        flags = rejection_flags(a["score"], a["word_score"], a["vocab_coverage"], a["margin"],
                                **self.rule_params())
        reasons = [name for name, hit in flags.items() if hit]
        if reasons:
            resp = self._response("cadangan", FALLBACK_ANSWER, score=score)
            resp["reject_reasons"] = reasons
            return resp

        row = self.faq[a["best_idx"]]
        return self._response("faq", row["jawaban"], matched_question=row["pertanyaan"],
                              score=score, source=row["sumber"], kategori=row["kategori"],
                              faq_id=int(row["id"]))

    @staticmethod
    def _response(rtype, answer, matched_question=None, score=None, source=None,
                  kategori=None, faq_id=None):
        return {
            "type": rtype,
            "answer": answer,
            "matched_question": matched_question,
            "score": None if score is None else round(score, 4),
            "source": source,
            "kategori": kategori,
            "faq_id": faq_id,
            "disclaimer": DISCLAIMER,
        }

    # ---- simpan / muat --------------------------------------------------
    def save(self, path=DEFAULT_MODEL_PATH):
        if not self.is_fitted:
            raise RuntimeError("Model belum dilatih.")
        bundle = {k: getattr(self, k) for k in (
            "threshold", "min_word_score", "min_vocab_coverage", "min_margin",
            "alpha", "remove_stopwords", "word_ngram", "char_ngram", "word_vec", "char_vec",
            "vocab", "word_matrix", "char_matrix", "doc_faq_idx", "faq", "faq_ids", "sklearn_version")}
        joblib.dump(bundle, path)
        return path

    @classmethod
    def load(cls, path=DEFAULT_MODEL_PATH):
        bundle = joblib.load(path)
        if bundle["sklearn_version"] != sklearn.__version__:
            warnings.warn(
                f"Model disimpan dengan scikit-learn {bundle['sklearn_version']}, "
                f"tetapi versi terpasang {sklearn.__version__}. Latih ulang jika ada masalah.")
        bot = cls(threshold=bundle["threshold"], alpha=bundle["alpha"],
                  word_ngram=bundle["word_ngram"], char_ngram=bundle["char_ngram"],
                  remove_stopwords=bundle["remove_stopwords"])
        for k, v in bundle.items():
            setattr(bot, k, v)
        bot._vocab_set = set(bot.vocab)
        bot.is_fitted = True
        return bot


if __name__ == "__main__":
    if DEFAULT_MODEL_PATH.exists():
        bot = FAQChatbot.load(DEFAULT_MODEL_PATH)
    else:
        bot = FAQChatbot().fit(DEFAULT_FAQ_PATH)
        bot.save(DEFAULT_MODEL_PATH)
    print(f"Chatbot GrowWithMe! (ambang batas {bot.threshold}). Ketik 'keluar' untuk berhenti.\n")
    while True:
        try:
            q = input("Anda : ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q.lower() in {"keluar", "exit", "quit"}:
            break
        r = bot.ask(q)
        print(f"Bot  : {r['answer']}")
        if r["type"] == "faq":
            print(f"       [cocok: '{r['matched_question']}' | skor {r['score']} | sumber: {r['source']}]")
        elif r["type"] == "cadangan":
            print(f"       [ditolak: {', '.join(r['reject_reasons'])} | skor tertinggi {r['score']}]")
        print(f"       ({r['disclaimer']})\n")
