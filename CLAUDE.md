# KONTEKS UTAMA PROYEK: GROWWITHME!

_Terakhir diperbarui: 20 Desember 2026_

## 0. Cara Menggunakan Dokumen Ini

Dokumen ini adalah satu-satunya sumber acuan utama proyek GrowWithMe!. Setiap asisten, termasuk Claude Code di repositori ini, wajib:

- Menggunakan dokumen ini sebagai konteks utama proyek.
- Tidak menganggap pekerjaan yang belum selesai sebagai pekerjaan yang sudah selesai. Ikuti label status: **Selesai**, **Sedang dikerjakan**, **Belum dimulai**, **Perlu diverifikasi**.
- Tidak mengarang hasil eksperimen, detail dataset, atau sumber. Jika ada informasi yang belum diketahui, tandai sebagai **Perlu diverifikasi**.
- Tidak mengulang tahapan yang sudah selesai tanpa alasan. Pertahankan hasil eksperimen sebelumnya sebagai pembanding.
- Tidak mengubah nama variabel, kolom, atau struktur dataset tanpa menjelaskan alasannya.
- Menjelaskan masalah metodologi sebelum melanjutkan ke tahap berikutnya.
- Berkomunikasi dalam bahasa Indonesia, menjelaskan konsep secara bertahap dan mudah dipahami, serta memberikan kode lengkap yang dapat langsung dijalankan beserta penjelasannya.

## 1. Identitas Proyek

**Nama Proyek:** GrowWithMe!

**Konsep:** Pendamping digital untuk orang tua baru dalam mengasuh anak.

GrowWithMe! adalah aplikasi digital yang membantu orang tua, terutama orang tua baru, memahami, memantau, dan mendukung pertumbuhan serta perkembangan anak sejak dini.

Aplikasi ini membuat informasi seputar pengasuhan anak lebih mudah diakses, tertata, dan dipahami. Aplikasi membantu orang tua memantau pertumbuhan fisik anak, milestone perkembangan, jadwal imunisasi, dan kebutuhan perawatan umum.

GrowWithMe! adalah pendamping edukasi dan pemantauan, bukan pengganti dokter anak, tenaga kesehatan, atau konsultasi medis.

## 2. Visi Utama

GrowWithMe! bertujuan menjadi pendamping digital yang tepercaya, yang membantu orang tua mengambil keputusan yang lebih tepat terkait pertumbuhan dan perkembangan anak.

Aplikasi ini bertujuan untuk:

- Membantu orang tua memahami progres pertumbuhan dan perkembangan anak.
- Memberikan informasi dan rekomendasi yang sesuai dengan usia anak.
- Mengingatkan jadwal kesehatan penting, terutama imunisasi.
- Mengidentifikasi potensi masalah melalui pemantauan pertumbuhan dan milestone yang terstruktur.
- Meningkatkan kesadaran orang tua tentang pentingnya pemantauan sejak dini dan layanan kesehatan yang tepat.
- Mengurangi kebingungan dan ketidakpastian orang tua baru dalam merawat anak.

Pengalaman pengguna harus informatif, suportif, mudah didekati, dan tidak menghakimi.

## 3. Fitur Utama Aplikasi

### Fitur 1: Chatbot Pengasuhan Anak — Sedang dikerjakan (v3 dikunci dan diuji dengan set buatan AI; penolakan luar topik belum memenuhi target; set uji tim belum ada; isi FAQ perlu diverifikasi; halaman chat Wippy sudah terhubung)

Chatbot interaktif untuk pertanyaan seputar tumbuh kembang anak, nutrisi dan pemberian makan, imunisasi, milestone perkembangan, perawatan anak secara umum, dan cara memahami hasil pemantauan pertumbuhan.

Jawaban harus mudah dipahami, empatik, dan edukatif. Chatbot tidak boleh memberikan diagnosis medis. Jika suatu kekhawatiran memerlukan penilaian profesional, chatbot harus menyarankan orang tua untuk berkonsultasi dengan tenaga kesehatan.

**Halaman chat Wippy (19 Desember 2026):** `pages/wippy.py`. Urutan per pesan: (1) tanda bahaya `core/darurat.py`, lalu `detect_emergency()` bawaan chatbot → kartu merah tanpa maskot; (2) lapisan konteks `core/wippy_context.py`; (3) `FAQChatbot.ask()` v3 apa adanya (tinggi → jawaban + sumber; sedang → 3 tombol saran; rendah → jawaban cadangan + tautan Knowledge Hub). Percakapan hanya ada di `st.session_state`, tidak ditulis ke file.

**Lapisan konteks adalah komponen TERPISAH dari chatbot v3 yang dievaluasi.** Angka evaluasi v3 di bawah hanya berlaku untuk `chatbot/`, bukan untuk lapisan ini.

- Berbasis regex, bukan generatif. Intent: `hasil_pertumbuhan`, `jadwal_imunisasi`, `milestone`, `aktivitas`, enam `panduan_*` (cara memakai aplikasi), serta `imunisasi_penting` (teks RISK018) dan `tentang_milestone` (teks RISK023). Dua yang terakhir ditambahkan karena FAQ tidak punya jawabannya.
- Tanpa profil, jawabannya meminta orang tua membuat profil. Umur yang ditulis di pesan ("milestone bayi 9 bulan") didahulukan daripada umur di profil untuk milestone dan aktivitas.
- `jadwal_imunisasi` memakai status tampilan dari Fitur 2: hanya dosis yang ditandai "Belum diberikan" dan sudah lewat usianya yang disebut perlu tindak lanjut; dosis "Belum tercatat" disebut belum tentu berarti belum diberikan. `milestone` menyebut progres checklist jika sudah diisi, kecuali jika umurnya ditulis di pesan.
- Tawaran di akhir jawaban dijalankan jika pesan berikutnya berupa persetujuan singkat ("iya", "mau"). Selain itu setiap pesan dijawab mandiri.
- Uji: mode `konteks` (30 contoh untuk 12 intent, semua dikenali; contohnya ditulis bersama polanya, jadi ini **uji fungsi, bukan ukuran akurasi**). Lapisan ini tidak mengambil alih satu pun dari pertanyaan `faq.csv` (termasuk variasi), `val_questions.csv`, dan `val2_questions.csv`. Dari `test_ai.csv`, 1 dari 75 pertanyaan diambil alih ("Baby udah ready for solids belum, patokannya usia atau milestone?" → daftar milestone, padahal FAQ 7); pola tidak diubah berdasarkan temuan ini.
- **Opsional, belum ada:** `data/konten/aktivitas_stimulasi.csv` (usia_bulan_min, usia_bulan_max, domain, aktivitas, sumber, url). Tanpa file ini Wippy menjawab belum punya datanya. Wippy belum memakai kegiatan di `referensi/stimulasi_milestone.csv`, yang hanya tampil di halaman Milestone.

**Komponen keselamatan aplikasi: `core/darurat.py` (19 Desember 2026). TERPISAH dari evaluasi chatbot v3.** Aturan regex yang dijalankan paling awal, sebelum deteksi bawaan chatbot, lapisan konteks, dan retrieval. Tanda mengikuti KB001–KB004, KB006, KB007, dan KB010; `chatbot/` tidak diubah.

- Kartu merah tanpa maskot berisi anjuran IGD/119, tanda yang terdeteksi, dan sumber dari `knowledge_base.csv`. Kartu tetap tampil jika file sumber tidak terbaca. "Bibir/wajah kebiruan" **tidak punya sumber** di data, jadi kartunya tanpa sumber. Tanda yang hanya dikenali deteksi bawaan chatbot (misalnya dehidrasi) juga tampil tanpa sumber.
- Penyangkalan ditangani per klausa ("tidak lemas", "sudah tidak sesak", "belum pernah kejang"); "pernah kejang" tetap darurat. Demam bayi < 2 bulan memakai umur di pesan, atau umur profil jika tidak disebut.

| Uji (kalimat ditulis asisten AI) | Darurat terdeteksi | Bukan darurat tanpa alarm |
| --- | ---: | ---: |
| Set A, percobaan pertama | 16/20 | 15/15 |
| **Set B (kalimat baru, setelah perbaikan dari A), percobaan pertama** | **8/12** | **8/8** |
| A + B setelah perbaikan (uji regresi, bukan ukuran kinerja) | 32/32 | 23/23 |

- **Angka yang layak dikutip adalah 8/12 dan 8/8**: sekitar sepertiga kalimat darurat dengan kata yang belum dikenal bisa lolos. Setnya kecil dan ditulis penulis polanya. Tidak terdeteksi bukan berarti aman.
- Pada set A, deteksi bawaan chatbot v3 sendirian mengenali 4 dari 20 kalimat darurat.
- Alarm baru pada teks yang sudah ada: 0 di `faq.csv`, `val_questions.csv`, dan `val2_questions.csv`; 1 dari 75 di `test_ai.csv` (pertanyaan luar topik tentang anjing lemas setelah vaksin). Pola tidak diubah karenanya.
- **Salah alarm yang tersisa berasal dari chatbot terkunci:** "belum pernah kejang" dan "tanpa demam atau sesak" tetap memunculkan kartu merah, karena `ask()` hanya memeriksa satu kata sebelum gejala. Umur seperti "2 hari" pada "demam 2 hari" juga dibaca chatbot sebagai umur bayi.

**Rencana pendekatan (lokal, tanpa API eksternal):**

- Menyusun basis pengetahuan berupa FAQ berbahasa Indonesia (target: 100–200 pasang tanya-jawab) dari sumber tepercaya: WHO, CDC, Kemenkes RI, IDAI.
- Menggunakan metode retrieval: vektorisasi TF-IDF + cosine similarity (scikit-learn) untuk mencari pertanyaan tersimpan yang paling mirip, lalu menampilkan jawaban yang sudah dikurasi.
- Jika skor kemiripan di bawah ambang batas, chatbot memberikan jawaban cadangan yang aman dan menyarankan konsultasi ke tenaga kesehatan.
- Tidak menggunakan LLM generatif, karena API AI eksternal dilarang.

**Catatan:** Dataset FHIRFly Medical Questions **tidak** cocok sebagai sumber jawaban (lihat Bagian 4).

**Implementasi (folder `chatbot/`, 18 Desember 2026):**

- `faq.csv`: 40 pasang tanya-jawab (kolom: id, kategori, pertanyaan, variasi [8 sejak v3, 3 pada v1–v2; dipisah `|`], jawaban, sumber, perlu_cek). Kategori: pertumbuhan 6, gizi_mpasi 7, asi 6, imunisasi 6, perkembangan 6, kesehatan_umum 6, tentang_aplikasi 3. **Perlu diverifikasi: semua jawaban (`perlu_cek = ya`)** ditulis oleh asisten AI berdasarkan pengetahuan umum tentang panduan WHO/CDC/Kemenkes/IDAI, bukan dikutip langsung dari dokumen sumber. Setiap jawaban harus dicek tim terhadap dokumen resmi, terutama daftar imunisasi program (id 20), angka penyimpanan ASI (id 17), dan anjuran gula/garam MPASI (id 11). Kolom `sumber` untuk id 38–40 diisi "Tim GrowWithMe!" karena isinya tentang aplikasi.
- `synonyms.csv` (v3): kamus sinonim domain, 46 bentuk kanonik dan 244 varian (misalnya mpasi = makanan pendamping = suapan pertama; diare = mencret = bab encer; gawai = hp = tablet = layar = screen time; menyapih = berhenti asi). Diterapkan pada pertanyaan pengguna, pertanyaan/variasi FAQ, dan teks jawaban. Kata ambigu sengaja tidak dipetakan ("tinggi" saja, "sd"). Deteksi darurat tidak memakai sinonim.
- `chatbot.py` (`FAQChatbot`, v3): preprocessing (lowercase, hapus tanda baca, singkatan informal) → sinonim → hapus stopword ("tidak"/"belum" dipertahankan). Kemiripan = 0,5·cos(TF-IDF word 1–2 gram) + 0,5·cos(TF-IDF char_wb 3–5 gram). Skor per FAQ = 0,7 × skor pertanyaan (tertinggi di antara pertanyaan utama dan 8 variasi) + 0,3 × skor teks jawaban. **Tiga tingkat keyakinan (dikunci):** *rendah* jika skor < 0,24 atau cakupan kosakata < 0,30 → jawaban cadangan; *tinggi* jika skor ≥ 0,35 → langsung jawab; selain itu *sedang* → "Mungkin maksud Anda:" + 3 pertanyaan FAQ teratas untuk dipilih (`answer_by_id()`). Deteksi darurat sama seperti v1–v2 (kejang/step, sesak napas, tidak sadar/pingsan, muntah terus-menerus, dehidrasi, bibir biru, demam pada bayi < 3 bulan; dengan cek negasi) dan dijalankan **sebelum** retrieval → IGD/119. Model joblib membawa kamus sinonimnya sendiri. Coba interaktif: `python chatbot/chatbot.py`.
- `val_questions.csv` (validasi 1): 60 pertanyaan (50 dalam topik, 10 luar topik). Dulu bernama `eval_questions.csv`; #46 dan #47 diganti pada v2.
- `val2_questions.csv` (validasi 2): bekas `test_questions.csv` v2 (55 pertanyaan: 40 dalam topik, 15 luar topik). Sudah terpakai sebagai uji v2, sehingga sejak v3 hanya dipakai untuk validasi.
- Cek kebocoran v3: 200 variasi baru dibandingkan dengan kedua set validasi. 7 variasi diganti (3 dengan kemiripan karakter > 0,8; 4 identik setelah normalisasi sinonim), sehingga hasil akhirnya 0 bocor (kemiripan maksimum 0,784). Dua pertanyaan validasi (val #35 dan #38) menjadi identik dengan teks FAQ **lama** (dari v1) setelah normalisasi sinonim. Ini dicatat sebagai efek kamus sinonim, bukan penyalinan.
- `evaluate_chatbot.py` (v3): `tune` (val + val2 → `locked_config.json`, `val_results.csv`, `tune_comparison.csv`), `check --file` (cek format dan kebocoran set uji tim), `test --file` (sekali jalan per file → `test_results_<nama>.csv`, `test_log_<nama>.json`). Lingkungan: `.venv` (Python 3.14.3, scikit-learn 1.9.1).
- `TEMPLATE_test_tim.csv` (kolom penulis, pertanyaan, expected_id, gaya) dan `daftar_topik_faq.md` (40 id + pertanyaan utama + petunjuk): untuk set uji baru yang ditulis anggota tim. **Belum ada isinya.**
- `archive_v1/`, `archive_v2/`: kode, model, hasil, dan set pertanyaan versi lama.

**Hasil v3: HANYA set validasi (belum ada uji independen; angka optimis)**

Aturan pemilihan (ditetapkan sebelum melihat grid): tolak luar topik ≥ 80%, salah jawab langsung ≤ 5%, luar topik dijawab langsung ≤ 5% (validasi gabungan: 90 dalam + 25 luar topik). Tujuannya: maksimalkan jawab benar langsung, lalu benar di 3 saran. Grid: bobot jawaban 0–0,4, cakupan 0–0,5, ambang rendah 0,10–0,60, ambang tinggi 0,10–0,90.

| Metrik | v2 val | v3 val | v2 val2 | v3 val2 | v2 gabungan | v3 gabungan |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jawab benar langsung | 84,00% | 82,00% | 40,00% | 47,50% | 64,44% | 66,67% |
| Benar ada di 3 saran | – | 6,00% | – | 42,50% | – | 22,22% |
| Terbantu (langsung + saran) | 84,00% | 88,00% | 40,00% | 90,00% | 64,44% | 88,89% |
| Salah jawab langsung | 8,00% | 6,00% | 35,00% | 0,00% | 20,00% | 3,33% |
| Dalam topik ditolak | 8,00% | 4,00% | 25,00% | 7,50% | 15,56% | 5,56% |
| Tolak luar topik | 80,00% | 70,00% | 93,33% | 86,67% | 88,00% | 80,00% |
| Luar topik → saran | – | 30,00% | – | 6,67% | – | 16,00% |
| Luar topik → dijawab langsung | 20,00% | 0,00% | 6,67% | 6,67% | 12,00% | 4,00% |
| % semua pertanyaan: tinggi / sedang / rendah | 80 / 0 / 20 | 73,3 / 11,7 / 15,0 | 56,4 / 0 / 43,6 | 36,4 / 34,5 / 29,1 | 68,7 / 0 / 31,3 | 55,7 / 22,6 / 21,7 |

Angka v2 val2 adalah hasil uji v2 yang sebenarnya, saat set itu masih independen. Angka v3 val2 berasal dari tuning pada set yang sama.

| Ablasi (validasi gabungan, masing-masing dituning dengan aturan yang sama) | Langsung benar | Di 3 saran | Terbantu | Salah langsung | Tolak luar |
| --- | ---: | ---: | ---: | ---: | ---: |
| v2 (arsip) | 64,44% | – | 64,44% | 20,00% | 88,00% |
| v3 tanpa sinonim | 48,89% | 38,89% | 87,78% | 3,33% | 80,00% |
| v3 tanpa variasi tambahan (3 variasi) | 70,00% | 14,44% | 84,44% | 4,44% | 80,00% |
| v3 tanpa indeks jawaban | 58,89% | 27,78% | 86,67% | 4,44% | 80,00% |
| v3 lengkap, 2 tingkat (tanpa saran) | 66,67% | – | 66,67% | 3,33% | 96,00% |
| **v3 lengkap (dikunci)** | **66,67%** | **22,22%** | **88,89%** | **3,33%** | **80,00%** |

- Estimasi CV 5-fold (gabungan; parameter dipilih di 4 fold): langsung benar 67,78%, di 3 saran 21,11%, terbantu 88,89%, salah langsung 4,44%, tolak luar 76,00%. Uji darurat 12/12. Waktu respons sekitar 2,9 ms.
- Kontributor terbesar untuk jawaban langsung adalah sinonim (+17,8 poin dibanding tanpa sinonim), disusul indeks jawaban (+7,8 poin). Tingkat "sedang" menambah 22,2 poin pada "terbantu".
- **Variasi tambahan tidak menaikkan jawab benar langsung** (70,00% tanpa vs 66,67% dengan), tetapi menaikkan "terbantu" (84,44% → 88,89%) dan menurunkan salah jawab langsung (4,44% → 3,33%). Manfaatnya belum jelas dan perlu dilihat di set uji tim.
- Trade-off batas salah jawab langsung: 0% → langsung benar 34,44% (terbantu 93,33%); ≤ 2,5% → 58,89%; ≤ 5% (dipilih) → 66,67%; ≤ 10% → 75,56%.
- Kesalahan terpenting yang tersisa: val #10 dijawab dengan FAQ 18, val #49 dengan FAQ 38, val #50 dengan FAQ 1, dan pertanyaan luar topik "Kucing saya tidak mau makan…" dijawab langsung dengan FAQ 12 (lewat sinonim "tidak mau makan" → susah makan). Di val, tolak luar topik turun dari 80% ke 70%, tetapi pertanyaan luar topik tidak ada lagi yang dijawab langsung (v2: 2 dari 10). Ketiga sisanya kini masuk ke tingkat saran.
- **Mengapa optimis:** val2 adalah set uji v2 yang kesalahannya sudah dilihat. Kamus sinonim dan variasi baru ditulis setelah itu, dan beberapa contoh sinonim berasal langsung dari kesalahan val2. Kenaikan val2 (40% → 47,5% langsung + 42,5% saran) terutama mencerminkan hal ini. CV hanya mengoreksi pemilihan parameter, bukan pilihan desain. **Angka resmi v3 baru ada setelah set uji tim dijalankan**; sampai saat itu, satu-satunya hasil uji independen adalah hasil uji v2 di bawah.

**Versi kode v3 yang dipakai untuk uji** (dicatat sebelum uji `test_ai.csv`; model `faq_chatbot.joblib` dan `locked_config.json` dikunci 18-12-2026 20.57.04):

- `chatbot/chatbot.py` sha256 `b08c4b269ff697683cadbb5deefbe3e28a0e17aff340d1cd4a4b56e23e763145`
- `chatbot/evaluate_chatbot.py` sha256 `28fb61be11e01075b035a02c4d459f19d3339de777ceb8e73582792b9d1dece3`
- Catatan: kedua file diubah sedikit setelah lock (konstanta default di `chatbot.py` disamakan dengan parameter terkunci; penjagaan file kosong di mode `check`). Model terkunci terbukti berperilaku identik dengan saat dikunci (115/115 pertanyaan validasi: tingkat dan jawaban/saran sama). sha256 `faq.csv` dan `synonyms.csv` sama dengan yang tercatat di lock.

**HASIL RESMI v3: uji `test_ai.csv`, dijalankan satu kali (18 Desember 2026)**

- **Asal set uji:** dibuat oleh AI di **sesi terpisah** (4 "persona" AI: `AI-persona-1` sampai `-4`), bukan oleh anggota tim atau calon pengguna. Isinya 75 pertanyaan: 60 dalam topik (12 per gaya: campur Inggris, formal, informal, kalimat panjang, salah ketik) dan 15 luar topik (3 per gaya). Cek kebocoran: 0 bocor terhadap faq.csv (kemiripan maksimum 0,774) dan terhadap kedua set validasi (0,768); tidak ada yang memicu jalur darurat. Model, kode (sha256 di atas), faq.csv, dan synonyms.csv tidak diubah sebelum maupun sesudah uji.

| Metrik | Validasi gabungan (tuning) | **Uji test_ai (resmi)** |
| --- | ---: | ---: |
| Jawab benar langsung | 66,67% | **68,33%** |
| Benar ada di 3 saran | 22,22% | **21,67%** |
| Terbantu (langsung + saran) | 88,89% | **90,00%** |
| Salah jawab langsung | 3,33% | **0,00%** |
| Saran tanpa jawaban benar | 2,22% | 1,67% |
| Dalam topik ditolak | 5,56% | 8,33% |
| Tolak luar topik | 80,00% | **60,00%** |
| Luar topik → saran | 16,00% | 20,00% |
| Luar topik → dijawab langsung | 4,00% | **20,00%** |
| % semua pertanyaan: tinggi / sedang / rendah | 55,7 / 22,6 / 21,7 | 58,7 / 22,7 / 18,7 |
| Rata-rata waktu respons | 2,90 ms | 3,34 ms |

Per gaya, dalam topik (n = 12 per gaya):

| Gaya | Langsung benar | Di 3 saran | Terbantu | Ditolak | Top-1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Campur Inggris | 66,7% | 16,7% | 83,3% | 8,3% | 91,7% |
| Formal | 58,3% | 33,3% | 91,7% | 8,3% | 100% |
| Informal | 83,3% | 8,3% | 91,7% | 8,3% | 100% |
| Kalimat panjang | 33,3% | 50,0% | 83,3% | 16,7% | 91,7% |
| Salah ketik | 100% | 0% | 100% | 0% | 100% |

Luar topik per gaya (n = 3 per gaya), tolak / saran / dijawab langsung: formal 100/0/0; campur Inggris 66,7/0/33,3; salah ketik 66,7/0/33,3; informal 33,3/33,3/33,3; kalimat panjang 33,3/66,7/0 (%).

Dua belas pertanyaan tidak terbantu atau tidak ditolak dengan benar:

- **Dalam topik, ditolak** (5): #2 "suapan pertama… gampang dicerna" (FAQ 8), #20 "tetap dapat ASI sampai umur berapa" (FAQ 18), #32 "cuma mau nasi putih dan susu, sayur ditolak" (FAQ 12), #35 "belum banyak kosakata di usia dua tahun" (FAQ 29), dan #47 "GrowWithMe semacam parenting tracker, fiturnya include apa aja?" (FAQ 38). Skor #47 sebenarnya 0,54, tetapi ditolak oleh aturan cakupan kosakata karena banyak kata bahasa Inggris.
- **Dalam topik, 3 saran salah** (1): #50 "Baby udah ready for solids belum" (FAQ 7) mendapat saran 26/27/28.
- **Luar topik, dijawab langsung** (3): #14 "Kucing saya susah makan…" → FAQ 12; #60 "Sambal tomat… disimpan di kulkas" → FAQ 17 (penyimpanan ASI perah); #73 "cara daftar bpjs bayi baru lahir" → FAQ 20.
- **Luar topik, diberi saran** (3): #15 kucing hamil, #43 ibu hamil ngidam, #45 anjing setelah vaksin.

Interpretasi:

- Untuk pertanyaan dalam topik, hasil uji setara dengan validasi (terbantu 90% vs 88,9%) dan **tidak ada jawaban langsung yang salah**. Kesenjangan validasi→uji yang terjadi di v2 (84% → 40%) tidak terulang pada set ini.
- **Penolakan luar topik gagal memenuhi target** (60% < 80%), dan 20% pertanyaan luar topik dijawab langsung. Penyebab utamanya: chatbot belum bisa membedakan anak dari hewan atau benda, dan kata seperti "kulkas", "bayi baru lahir", atau "susah makan" langsung mengarah ke FAQ tertentu.
- Kalimat panjang lebih sering masuk ke tingkat "sedang" (50% lewat saran) daripada dijawab langsung (33%).
- **Batasan:** set ini dibuat AI, bukan manusia, dan jumlahnya kecil (12 per gaya dalam topik, 3 per gaya luar topik), sehingga angka per gaya sangat kasar. Set ini kini **sudah terpakai** dan tidak boleh dipakai untuk tuning. Set uji dari anggota tim (`TEMPLATE_test_tim.csv`) tetap diperlukan.

**Riwayat v2: uji akhir v2, dijalankan satu kali (18 Desember 2026).**

| Metrik | Validasi (dipakai tuning) | **Uji akhir (resmi)** |
| --- | ---: | ---: |
| Jumlah pertanyaan (dalam / luar topik) | 50 / 10 | 40 / 15 |
| Top-1 accuracy | 84,00% | **52,50%** |
| Top-3 accuracy | 90,00% | **80,00%** |
| Jawab benar dalam topik | 84,00% | **40,00%** |
| Dalam topik salah ditolak | 8,00% | **25,00%** |
| Tolak luar topik | 80,00% | **93,33%** |
| Akurasi keseluruhan | 83,33% | **54,55%** |
| Rata-rata waktu respons | 3,25 ms | 1,63 ms |

- Target tim (tolak luar topik ≥ 80% dan jawab benar ≥ 85%): **penolakan tercapai, jawab benar TIDAK tercapai** (40% di uji, 84% di validasi).
- Per gaya pertanyaan (jawab benar dalam topik): campur Inggris 75% (n=4), formal 41,67% (n=12), kalimat panjang 40% (n=20), salah ketik 0% (n=4).
- 25 pertanyaan uji salah: 14 menghasilkan FAQ yang salah, 10 pertanyaan dalam topik ditolak (6 karena skor rendah, 3 karena cakupan kosakata, 1 karena keduanya; 5 di antaranya sebenarnya sudah benar di top-1), dan 1 pertanyaan luar topik dijawab ("noda tinta di baju" → FAQ tali pusat). Rincian di `test_results.csv`.
- Uji deteksi darurat (12 kasus buatan): 12/12 benar. Tidak ada pertanyaan uji yang memicu jalur darurat.
- **Kejadian crash:** run uji pertama berhenti karena error pandas 3.x (`Series & list`) di kode pelaporan, **sebelum** metrik apa pun dihitung atau dilihat; `test_run_log.json` belum tertulis. Dengan persetujuan tim, hanya perhitungan kolom benar/salah yang diperbaiki (dipindah ke fungsi `score_set()`). Model, ambang, faq.csv, dan test_questions.csv tidak diubah. Kode perbaikan diverifikasi dulu di set validasi (keenam metrik identik dengan hasil tuning: jawab benar 84%, tolak 80%), lalu set uji dijalankan satu kali. Setelah itu tidak ada perubahan lagi.

**Pemilihan aturan penolakan di set validasi (v2)**

| Pendekatan | Parameter | Jawab benar | Tolak luar | Keseluruhan | CV 5-fold jawab / tolak |
| --- | --- | ---: | ---: | ---: | ---: |
| A. Ambang skor saja (v1) | ambang 0,34 | 84% | 40% | 76,67% | 84% / 30% |
| B. + skor word minimum | word ≥ 0,12 | 84% | 40% | 76,67% | 82% / 30% |
| C. + min. 1 kata dikenal | — | 84% | 40% | 76,67% | 84% / 30% |
| **D. + cakupan kosakata (dikunci)** | cakupan ≥ 0,30 | **84%** | **80%** | **83,33%** | **82% / 70%** |
| E. + selisih skor #1–#2 | tidak membantu | 84% | 40% | 76,67% | 82% / 40% |
| F. + word + cakupan | word ≥ 0,12, cakupan ≥ 0,30 | 84% | 80% | 83,33% | 80% / 70% |

- Di validasi, D menaikkan penolakan dari 40% ke 80% tanpa kehilangan jawaban benar. Target 85% tidak bisa dicapai di validasi karena top-1 retrieval sudah 84% sebelum aturan penolakan diterapkan (pertanyaan #46/#47 yang baru gagal di tahap retrieval).

**Riwayat v1** (`archive_v1/`; set `eval_questions.csv` yang dipakai juga untuk pengembangan, sehingga angkanya optimis): top-1 88%, top-3 92%, ambang 0,34, tolak luar topik 40%, keseluruhan 80%.

**Interpretasi dan keterbatasan:**

- Selisih besar antara validasi dan uji (jawab benar 84% → 40%) menunjukkan model **overfit terhadap gaya pertanyaan validasi**. Pertanyaan validasi pendek dan mirip variasi FAQ, sedangkan pertanyaan uji panjang dan memakai sinonim yang tidak ada di FAQ (misalnya "suapan pertama" vs MPASI, "BAB encer" vs diare, "kartun di tablet" vs layar/gawai). TF-IDF hanya mencocokkan kata dan potongan kata, tidak memahami makna. Kalimat panjang menambah kata yang tidak relevan, sehingga skor turun dan lebih sering ditolak.
- Penolakan 93% di uji sebagian "mudah", karena aturan yang sama juga menolak 25% pertanyaan yang sah. Chatbot cenderung terlalu sering menjawab "tanyakan ke tenaga kesehatan". Ini aman, tetapi kurang membantu.
- Set uji kecil (40 + 15) dan ditulis oleh asisten AI, sehingga angkanya kasar. Set uji ini **sudah terpakai**: perbaikan berikutnya harus dievaluasi dengan set uji baru, idealnya ditulis oleh anggota tim atau calon pengguna.
- **Chatbot belum bisa membedakan anak dari hewan atau benda.** Contoh: "Kucing saya tidak mau makan" (val2) dan "Kucing saya susah makan…" (test_ai) dijawab langsung dengan FAQ 12 (anak susah makan); "Sambal tomat… disimpan di kulkas" dijawab dengan FAQ penyimpanan ASI perah. TF-IDF dan kamus sinonim hanya mencocokkan kata, tanpa memahami siapa atau apa subjek kalimatnya.
- Arah perbaikan tersebut dikerjakan di v3 (kamus sinonim, 8 variasi per FAQ, indeks jawaban, tiga tingkat keyakinan; lihat di atas). Yang belum dikerjakan: memperbanyak FAQ sampai 100–200 pasang dan menjalankan set uji tim.

### Fitur 2: Pengingat Imunisasi — Sedang dikerjakan (jadwal, catatan tiga status, dan imunisasi kejar selesai serta lulus uji otomatis; pengingat/notifikasi dan deskripsi vaksin belum ada)

Berbasis aturan (bukan ML). Rencana fitur:

- Menghitung jadwal imunisasi yang direkomendasikan berdasarkan tanggal lahir anak.
- Menampilkan jadwal imunisasi berikutnya, mencatat imunisasi yang sudah dilakukan, dan mengingatkan imunisasi yang akan datang atau terlambat.
- Menjelaskan tujuan setiap vaksin berdasarkan referensi kesehatan tepercaya.

Rekomendasi WHO digunakan sebagai referensi. Jadwal yang ditampilkan di aplikasi harus mengikuti jadwal imunisasi nasional Indonesia (Kemenkes RI / IDAI) dan rekomendasi tenaga kesehatan.

**Implementasi (19 Desember 2026):** `pages/imunisasi.py` (tampilan) dan `core/immunization.py` (data dan aturan).

- **Data:** `data/konten/imunisasi.csv` (21 dosis, usia 0–18 bulan, Kepmenkes HK.01.07/MENKES/1098/2024) dan `data/konten/risk_awareness.csv` (RISK018–RISK021 imunisasi, RISK008–RISK011 KIPI; kolom `teks_untuk_chatbot` tidak dipakai).
- **Status yang disimpan** (dipilih orang tua di expander kartu): "Belum tercatat" (bawaan), "Sudah diberikan" (tanggal opsional), "Belum diberikan".
- **Status tampilan** (`dose_status()`; dibedakan dengan ikon, label, dan warna):

| Status tampilan | Syarat | Warna |
| --- | --- | --- |
| Sudah diberikan | ditandai sudah | hijau |
| Jadwal bulan ini / Akan datang | belum ditandai sudah, usia jadwal belum lewat | biru |
| Perlu tindak lanjut | ditandai belum diberikan dan usia jadwal sudah lewat | oranye |
| Belum tercatat — cocokkan dengan Buku KIA | belum diisi dan usia jadwal sudah lewat | abu-abu |

- **"Sudah lewat"** memakai batas atas `usia_pemberian` (`is_past()`): "0-1 bulan" lewat pada umur 2 bulan, "1 bulan" juga pada umur 2 bulan, dan "< 24 jam" setelah umur 1 hari. Keterbatasan b-OPV dosis 1 pada umur 1 bulan sudah teratasi.
- **Penyimpanan:** field `imunisasi` di `data/profil.json`, berisi `{id dosis: {"status": "sudah" | "belum", "tanggal": ... | null}}`. Dosis yang belum diisi tidak ada di sana. Centang lama tanpa `status` dibaca sebagai "sudah"; file tidak ditulis ulang hanya karena dibuka.
- **Tata letak:** kartu ringkasan dengan batang progres, garis waktu per usia, satu kartu per dosis. Tiap kelompok usia adalah expander dengan ringkasan di judulnya ("2 bulan · 4 dosis · 2 sudah"; 📌 = jumlah perlu tindak lanjut). Kelompok jadwal bulan ini, jadwal berikutnya, dan yang perlu tindak lanjut terbuka otomatis; "Lompat ke usia" membuka satu kelompok saja. Status buka/tutup disimpan sendiri di `st.session_state` (`imun_terbuka_…`), karena Streamlit menutup expander yang judulnya berubah. Pemberitahuan untuk melengkapi catatan muncul mulai 3 dosis "Belum tercatat".
- **Imunisasi Kejar** hanya muncul jika ada dosis "Perlu tindak lanjut": satu kartu berisi daftar dosis dan satu kalimat langkah; RISK019 dan RISK018 lengkap ada di pop up "Apa itu imunisasi kejar?". Aplikasi **tidak** menyusun jadwal kejar; orang tua diarahkan ke Puskesmas/dokter dengan membawa Buku KIA.
- **Materi lain:** RISK020 dan RISK021 di expander untuk umur sesuai kolom usianya; KIPI di expander bawah (RISK010 bergaya peringatan, tanpa maskot). Kalimat yang menyebut "pengingat aplikasi" disembunyikan karena fiturnya belum ada.
- Volume dosis tidak ditampilkan. Cara pemberian hanya "tetes" atau "suntik".
- **Opsional:** `data/konten/vaksin_deskripsi.csv` (kolom: vaksin, deskripsi_singkat, sumber). Jika ada, deskripsi tampil di bawah nama vaksin; dosis "(booster)" memakai deskripsi vaksin dasarnya. **File ini belum dibuat.**
- **Keterbatasan jadwal:** data mengikuti Kepmenkes 1098/2024 dan **belum diperbarui** terhadap keputusan terbaru. Sumber tidak resmi (artikel blog; hasil pencarian Pasal.id) menyebut Kepmenkes HK.01.07/MENKES/1450/2026 mengganti DPT-HB-Hib usia 2, 3, 4 bulan dengan heksavalen dan menghapus IPV terpisah usia 4 dan 9 bulan. Dokumen resminya belum bisa dibuka (JDIH 503 pada 20 Desember 2026): **Perlu diverifikasi tim** sebelum data diubah. Yang mungkin terdampak: IMN04, IMN08, IMN12, IMN13, IMN17.
- **Info heksavalen:** kartu netral di atas "Jadwal per usia" (teks dan dua sumber Kemenkes di `pages/imunisasi.py`), juga disebut di FAQ aplikasi. Hanya info: data jadwal dan aturan status tidak berubah, jadi anak yang mendapat heksavalen tetap dicatat per dosis DPT-HB-Hib dan IPV.
- **Petunjuk tautan:** `source_links()` di `core/ui.py` menambahkan teks kecil di bawah tautan ke `jdih.kemkes.go.id` dan `regulasi.bkpk.kemkes.go.id`, di semua halaman, karena situs itu tidak bisa dibuka saat dicek (20 Desember 2026).
- **Perlu diverifikasi:** kecocokan 21 dosis dengan dokumen Kepmenkes 1098/2024 dan perubahannya (catatan RISK019 menyebut Kepmenkes 35/2025); pedoman KIPI yang dirujuk berasal dari 2005; isi folder `Dataset/raw_data/Immunization/`.

### Fitur 3: Milestone Perkembangan & Pemantauan Pertumbuhan

**A. Pemantauan Pertumbuhan Fisik**

- Mencatat berat badan dan tinggi/panjang badan, memantau perubahan dari waktu ke waktu, dan menampilkan grafik pertumbuhan.
- **Status Tinggi Badan menurut Umur (H/A) diklasifikasikan oleh model ML yang dilatih sendiri oleh tim** (lihat Bagian 5). Status: **Sedang dikerjakan** (model sudah dipilih dan terhubung ke halaman Pertumbuhan di Streamlit; tampilan di browser perlu diverifikasi tim).
- Z-Score WHO juga dihitung dan ditampilkan sebagai informasi pendukung (contoh: "Z-Score tinggi badan menurut umur: −2,48") serta digunakan untuk grafik pertumbuhan. Z-Score WHO tidak menggantikan model ML.
- Berat Badan menurut Umur dan Berat Badan menurut Panjang/Tinggi Badan: **Belum dimulai.** Keduanya tidak memerlukan ML dan dapat dihitung langsung dari tabel LMS WHO. Garis pada grafik pertumbuhan dapat menggunakan kolom SD pada tabel WHO.
- **Lingkar kepala menurut umur (sesi G, 20 Desember 2026): Selesai (lulus uji otomatis dan Chrome headless; data perlu dicek tim).** `core/lingkar_kepala.py`, **rumus LMS WHO, bukan ML**, dengan tabel `referensi/who_hcfa_0_5_lms.csv` (0–60 bulan) dan interpolasi linear antarbulan. Kategori: z < −2 di bawah, −2 sampai 2 dalam, z > 2 di atas rentang normal. |z| > 5 ditolak sebagai kemungkinan salah ukur. Label tidak memakai istilah diagnosis dan tidak berwarna merah.
  - Wajib diisi bersama tinggi badan; ubah `WAJIB_LINGKAR_KEPALA` untuk menjadikannya opsional. Pengukuran lama tanpa lingkar kepala tetap terbaca dan tampil "–".
  - Tampil di kartu hasil, grafik (median, −2, +2), riwayat, kartu anak di Beranda, dan jawaban Wippy `hasil_pertumbuhan`.

**B. Pemantauan Milestone Perkembangan — Sedang dikerjakan (halaman checklist selesai dan lulus uji otomatis; pengingat check-in belum ada)**

Berbasis aturan (bukan ML).

- Rencana: check-in berkala, awalnya setiap dua minggu. **Belum ada** pengingatnya.
- Milestone CDC menggambarkan kemampuan yang dimiliki sebagian besar anak pada usia tersebut. Hasil "belum terlihat" harus diikuti saran yang suportif untuk berdiskusi dengan tenaga kesehatan, bukan diagnosis.

**Implementasi (19 Desember 2026):** `pages/milestone.py`, data `data/konten/milestone_cdc_per_usia.csv` (157 milestone berbahasa Indonesia, 12 kelompok usia 2–60 bulan, 4 domain CDC). Dibuka dari Beranda.

- Kelompok bawaan adalah usia terdekat yang ≤ umur anak. Kelompok yang lebih muda bisa dilihat dan diisi; kelompok yang lebih tua dari umur anak **hanya bisa dibaca**, supaya kemampuan yang belum waktunya tidak tercatat "belum terlihat". Anak di bawah 2 bulan melihat daftar usia 2 bulan sebagai bacaan.
- **Versi resmi data:** tim memperbaiki manual 2 terjemahan usia 9 bulan (19 Desember 2026). sha256 `milestone_cdc_per_usia.csv` = `ae3487757e73808a5142d4ba37670059c8d16b906dbb87eceaf14aa424ceb5c9`.
- Pilihan: "Sudah terlihat", "Belum terlihat", atau tidak diisi. Disimpan lewat tombol "Simpan check-in"; pilihan yang belum disimpan hilang jika pindah halaman atau kelompok usia.
- **Penyimpanan:** field `milestone` di `data/profil.json`: `checklist` (`{usia: {teks milestone: "terlihat" | "belum"}}`) dan `riwayat` (tanggal, usia, jumlah). Satu check-in per tanggal dan kelompok usia. Data tidak punya id, jadi kuncinya teks milestone: **jika teks di CSV diubah, jawaban lamanya tidak terbaca lagi**.
- Jika ada "Belum terlihat" di kelompok yang sedang dibuka, tampil dua kartu ringkas: (1) RISK022 + RISK023 digabung, isi lengkap di pop up; (2) "Kapan perlu konsultasi?" berisi 2–3 poin dari kolom `kapan_ke_tenaga_kesehatan` (RISK022, RISK024, RISK025), dengan pop up berisi RISK024, RISK025, dan `milestone_kapan_konsultasi.csv`. RISK025 hanya untuk umur 9–30 bulan, sesuai kolom usianya. RISK023 memuat kata "keterlambatan" karena teks data ditampilkan apa adanya; kata-kata aplikasi sendiri tidak memakainya.
- Domain gerak tidak dipecah karena data CDC tidak membedakan motorik kasar dan halus. Label domain di jawaban Wippy ikut berubah.
- Kartu "Ide aktivitas" di Checklist hanya tampil jika `aktivitas_stimulasi.csv` ada. Kegiatan di Hasil Perkembangan dan bantuan per butir memakai file itu jika ada; jika tidak, memakai `referensi/stimulasi_milestone.csv`.

**Hasil Perkembangan (sesi G, 20 Desember 2026):** tab kedua di halaman Milestone dan kartu di Beranda. Aturannya di `core/perkembangan.py`, datanya di `referensi/` (lihat `referensi/SUMBER.md`). **Berbasis aturan buatan aplikasi, belum divalidasi secara klinis.**

| Tingkat | Syarat |
| --- | --- |
| Sesuai usia | semua butir usia ini dicek; yang belum terlihat masih dalam rentang WHO |
| Belum lengkap | masih ada butir usia ini yang belum dicek, tanpa tanda di bawah |
| Perlu dipantau | ada butir usia ini yang belum terlihat dan tidak punya batas WHO |
| Disarankan konsultasi | batas atas WHO (persentil 99) terlewati, butir kelompok usia sebelumnya masih belum terlihat, atau kemampuan yang dulu ada kini hilang |

- Lima butir gerak CDC dipasangkan dengan empat kemampuan WHO. Pasangan ini dibuat asisten AI: **Perlu diverifikasi**. Pada kelompok 12 bulan ("Berdiri dengan berpegangan", batas 11,4) dan 18 bulan ("Berjalan sendiri", batas 17,6), batasnya sudah lewat saat anak masuk kelompok itu, jadi "belum terlihat" langsung berarti konsultasi.
- **Catatan metodologi:** CDC menganjurkan bertindak jika ada milestone yang belum tercapai. Tingkat "Perlu dipantau" lebih longgar dari itu, sehingga aplikasi selalu menambahkan bahwa orang tua yang khawatir tidak perlu menunggu.
- Catatan lama yang tidak diperbarui (masih "belum" di kelompok usia sebelumnya) ikut memicu konsultasi, kecuali kemampuan yang sama sudah ditandai terlihat di kelompok yang lebih tua.
- Pilihan "Dulu sudah bisa, sekarang tidak lagi" disimpan sebagai `"hilang"`. Riwayat check-in menyimpan `hasil` saat itu; check-in lama tidak memilikinya.
- `stimulasi_milestone.csv` (tautan RestoredCDC diganti halaman resmi cdc.gov pada 20 Desember 2026, lihat `SUMBER.md`): 98 kegiatan dari saran CDC; kutipan aslinya dicocokkan dengan dokumen sumber, tetapi terjemahan dan pembagian domain dibuat asisten AI: **Perlu diverifikasi**. Usia 9, 12, 18, dan 36 bulan memakai buklet CDC edisi lama dan daftar periksa 2021.

**C. Rekomendasi Artikel Edukasi — Belum dimulai**

Merekomendasikan artikel edukasi berdasarkan hasil check-in milestone (misalnya aktivitas untuk kemampuan yang ditandai "belum tercapai", atau panduan untuk tahap perkembangan berikutnya). Konten harus edukatif, suportif, dan berdasarkan referensi tepercaya.

### Fitur 4: Kesadaran Risiko (Risk Awareness) — Sedang dikerjakan (bacaan tersedia di Knowledge Hub; pemicu otomatis ada di Beranda, Imunisasi, Milestone, dan chat)

**Parenting Knowledge Hub (19 Desember 2026):** `pages/info.py` dan `core/konten.py`. Menampilkan 31 bacaan dari `risk_awareness.csv` (26) dan `knowledge_base.csv` (5). Tiga belas entri knowledge base lainnya tidak ditampilkan karena judul dan isinya sama dengan risk_awareness. Kategori: Pertumbuhan Anak 7, Nutrisi 4, Imunisasi 4, Tahapan Perkembangan 5, Kesehatan Anak 4 (KIPI), dan "Kapan harus segera ke fasilitas kesehatan" 7 (RISK001–RISK007, `tanda_bahaya_darurat`). Tidak ada halaman Risk Awareness terpisah. Ada kotak cari dan saringan umur; artikel tanpa rentang usia selalu lolos saringan. Tata letak portal berita: satu artikel unggulan (berganti tiap hari, bukan tanda bahaya), daftar kartu bergambar kecil, dan pop up isi lengkap. Semua artikel bergaya netral, **tanpa merah**, dan pop up isinya tanpa maskot; entri tanda bahaya hanya diberi chip "Penting diketahui". Gambar kecil memakai pose Wippy di atas gradien kategori (sesi D); pemetaannya hanya ada di `ARTICLE_THUMBS` (`core/ui.py`). Kategori tanda bahaya dan artikel "Penting diketahui" tetap memakai emoji tanpa maskot. RISK023 dan RISK024 menyebut check-in milestone di aplikasi, yang kini ada di halaman Milestone.

**Kartu "Perlu diperhatikan" di Beranda (sesi C2, diubah di sesi D dan H):** `core/dashboard.py`, menurut urutan ini; isi lengkapnya di pop up. Letaknya di bawah grid menu (sesi H). Deskripsi kartu adalah kalimat pertama `langkah_selanjutnya` dari materinya, sedangkan keadaan anak ada di baris terpisah "Catatan si kecil". Kalimat pembuka materi tidak dipakai, karena pembuka RISK016 menyebut kematian.

| Pemicu | Materi | Gaya |
| --- | --- | --- |
| Pengukuran bertanggal terbaru berstatus Pendek / Sangat pendek | RISK012 | merah lembut, tanpa maskot |
| Ada dosis "Perlu tindak lanjut" | RISK018 | netral, tanpa maskot |
| Belum ada pengukuran, atau yang terakhir lebih dari 30 hari lalu (tidak berlaku di atas 60 bulan) | RISK016 | netral |

Milestone tidak lagi tampil di sini (lihat pop up di bawah). Materi yang sudah tampil di sini tidak diulang di "Tahukah kamu?" dan "Artikel untukmu".

Berbasis konten, dipicu oleh fitur lain (misalnya status Stunted/Severely Stunted, imunisasi terlambat, atau milestone yang ditandai "belum tercapai").

Setiap informasi menjelaskan:

1. Masalah yang teridentifikasi.
2. Mengapa hal itu penting.
3. Potensi risiko jika dibiarkan.
4. Langkah yang disarankan.
5. Kapan orang tua perlu mencari bantuan profesional.

Tujuannya meningkatkan kesadaran dan mendorong tindakan yang tepat, bukan menakut-nakuti, menyalahkan, atau mempermalukan orang tua.

**Pop up Milestone di Beranda (sesi D, 19 Desember 2026):** menekan menu "Milestone" membuka pop up jika ada milestone "Belum terlihat" di kelompok usia mana pun yang sudah dilewati; jika tidak ada, halaman Milestone langsung terbuka. Pop up bergaya netral: kartu RISK022 berisi jumlah kemampuan, "Baca selengkapnya" (RISK022 + RISK023, berupa expander karena `st.dialog` tidak bisa bertumpuk), dan "Buka Milestone". Pemicunya `milestone_notice()` di `core/dashboard.py`; isi artikelnya `milestone_article()` di `core/konten.py`, dipakai juga halaman Milestone.

## 4. Sumber Data dan Referensi

Setiap dataset dievaluasi berdasarkan relevansi, kualitas data, lisensi, batasan akses, dan kesesuaian dengan fitur yang dituju. Tabel referensi, statistik populasi, microdata survei, dan data pengukuran individu memiliki fungsi yang berbeda.

| Sumber                                             | Jenis               | Status                            | Digunakan untuk                                                       | Catatan                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| -------------------------------------------------- | ------------------- | --------------------------------- | --------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| WHO Child Growth Standards (tabel LMS)             | Tabel referensi     | Tersedia                          | Perhitungan Z-Score WHO, fitur `HAZ_WHO`, grafik pertumbuhan          | File di `Dataset/raw_data/Data_dasar_bayi/csv` dan `excel`: HCFA 0–5 tahun, LHFA 0–2 tahun, WFA 0–5 tahun, WFL 0–2 tahun. CSV memakai pemisah `;` dan desimal `,` (`pd.read_csv(path, sep=';', decimal=',')`). LHFA lengkap 0–60 bulan ada di `who_lhfa_0_5_lms.csv` (kolom: sex, measure, Month, L, M, S; `length` untuk 0–24 bulan, `height` untuk 24–60 bulan), diambil dari tabel WHO yang disertakan dalam paket Python `pygrowup`; bagian 0–24 bulan sudah dicek dan identik dengan file WHO. **Belum ada:** Weight-for-Height 2–5 tahun. |
| CDC Developmental Milestones                       | Checklist referensi | Tersedia, bersih                  | Fitur milestone (berbasis aturan)                                     | `CDC_Milestones_2_to_24_Months.csv/.xlsx`, 99 milestone, usia 2–24 bulan, kolom: milestone_id, age_months, category, milestone_en, source, source_file, checked_by_parent, notes. Hanya berbahasa Inggris. Sumber: CDC Milestone Moments Checklist (2021).                                                                                                                                                                                                                                                                                      |
| Rekomendasi Imunisasi WHO                          | Referensi           | Sudah dikumpulkan                 | Referensi imunisasi                                                   | Harus dikombinasikan dengan jadwal imunisasi nasional Indonesia.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Jadwal imunisasi nasional (`data/konten/imunisasi.csv`) | Tabel referensi | **Digunakan** | Halaman Imunisasi | 21 dosis, 0–18 bulan, Kepmenkes HK.01.07/MENKES/1098/2024. **Perlu diverifikasi** terhadap dokumen asli dan perubahannya. |
| Materi risiko (`data/konten/risk_awareness.csv`) | Konten edukasi | Digunakan sebagian | Halaman Imunisasi (RISK008–011 dan RISK018–021) | Parafrase dari sumber Kemenkes/WHO; sumber dan URL ada di tiap baris. |
| UNICEF Early Initiation of Breastfeeding (2025)    | Indikator populasi  | Tidak digunakan                   | Kemungkinan untuk konten Risk Awareness / edukasi (data agregat saja) | Tidak cocok untuk klasifikasi pertumbuhan individu.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| DHS Indonesia 2017 (`IDKR71FL.DTA`)                | Microdata survei    | Tidak digunakan                   | —                                                                     | 17.848 baris, 1.678 kolom; variabel antropometri ada dalam struktur file, tetapi nilainya kosong. **Bersifat rahasia: tidak boleh didistribusikan ulang** melalui aplikasi, dashboard, atau repositori publik. Jangan dimasukkan ke Git.                                                                                                                                                                                                                                                                                                        |
| FHIRFly Medical Questions (`dataset.csv`)          | Klasifikasi teks    | Tidak cocok untuk jawaban chatbot | Paling jauh: filter "pertanyaan medis vs bukan medis"                 | 25.011 baris, kolom `label` dan `text`; label 1 = pertanyaan medis, 0 = bukan medis (12.257 vs 12.754). **Tidak berisi jawaban**, terdapat 2.953 baris duplikat, dan hanya sekitar 236 baris yang menyebut bayi/anak (baby/infant/child/toddler).                                                                                                                                                                                                                                                                                               |
| Dataset pengukuran anak (`Preprocessed Data.xlsx`) | Data individu       | **Digunakan untuk ML**            | Training model H/A                                                    | Lihat Bagian 5. **Sumber asli: Perlu diverifikasi.**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |

## 5. Pengembangan Machine Learning

### 5.1 Tugas

Klasifikasi terawasi (supervised) 3 kelas untuk status pertumbuhan anak berdasarkan Tinggi Badan menurut Umur (Height-for-Age): **Normal**, **Stunted**, **Severely Stunted**.

Model harus dilatih dan dievaluasi oleh tim serta dijalankan secara lokal.

### 5.2 Dataset

File: `Dataset/raw_data/Umum/Preprocessed Data.xlsx` — 40.071 baris, 11 kolom:
`No.`, `Gender`, `Age (Month)`, `Weight`, `Height`, `Weight for Age`, `Z-Score  W/A` (perhatikan: dua spasi), `Height for Age`, `Z-Score H/A`, `Weight for Height`, `Z-Score W/H`.

Fakta yang sudah diverifikasi:

- **Encoding gender: 0 = perempuan, 1 = laki-laki.** Diverifikasi terhadap tabel WHO: untuk anak usia ≤ 23 bulan, sekitar 89% baris cocok dengan Z-Score WHO menggunakan encoding ini, dibandingkan hanya sekitar 7–9% dengan encoding sebaliknya.
- `Age (Month)` dicatat dalam bulan penuh (dibulatkan ke bawah). Z-Score asli tampaknya dihitung dengan umur persis (dalam hari). Menggunakan umur + 0,5 bulan memberikan kecocokan terbaik pada data train (median |selisih| 0,053, kesesuaian label 94,00%).
- Kolom `Height for Age` bersifat biner: 0 = Z ≥ −2, 1 = Z < −2.
- `Weight` tersimpan sebagai campuran teks dan angka, serta kosong pada 20.158 baris (sekitar 50%).
- `Z-Score  W/A` dan `Z-Score W/H` berisi nilai yang mustahil (maksimum 4.622,49 dan 7.657,39). **Jangan digunakan sebelum dibersihkan.**
- Populasi: rata-rata Z-Score H/A −1,75 dan sekitar 40% anak tergolong stunted, yang menunjukkan populasi dengan prevalensi stunting tinggi. Hasil model mungkin tidak berlaku umum untuk populasi lain.

### 5.3 Preprocessing — Selesai

- Mengonversi kolom Z-Score menjadi numerik; menghapus baris dengan `Age (Month)`, `Height`, atau `Z-Score H/A` yang kosong.
- Menghapus 6 baris dengan |Z-Score H/A| > 6 (WHO menandai nilai ini sebagai tidak masuk akal secara biologis).
- Data akhir untuk model: **39.847 baris**, tanpa nilai kosong pada fitur maupun target.
- Target `Growth Status` dibuat dari Z-Score H/A menggunakan batas WHO: z < −3 Severely Stunted; −3 ≤ z < −2 Stunted; z ≥ −2 Normal.

| Kelas            | Jumlah | Persentase |
| ---------------- | -----: | ---------: |
| Normal           | 23.651 |     59,35% |
| Stunted          | 11.651 |     29,23% |
| Severely Stunted |  4.545 |     11,42% |

### 5.4 Fitur dan Pembagian Data — Selesai

- Fitur: `Gender`, `Age (Month)`, `Height`. Experiment 5 menambahkan `HAZ_WHO`.
- `HAZ_WHO` dihitung hanya dari Gender, Age, dan Height menggunakan tabel LMS WHO yang bersifat publik. Fitur ini tidak menggunakan kolom label atau Z-Score dari dataset, sehingga bukan data leakage; ini adalah feature engineering berbasis pengetahuan domain.
- **Jangan pernah menggunakan `Z-Score H/A` atau `Height for Age` sebagai fitur**, karena keduanya adalah target dalam bentuk lain.
- `Weight` tidak digunakan (sekitar 50% kosong).
- `train_test_split(test_size=0.2, random_state=42, stratify=y)` → train 31.877, test 7.970.

### 5.5 Hasil Eksperimen (test set yang sama, 7.970 baris)

Urutan kelas pada confusion matrix: Normal, Severely Stunted, Stunted.

| Model                                    |   Accuracy |   Macro F1 | Weighted F1 | Precision Sev. Stunted | Recall Sev. Stunted | F1 Sev. Stunted | Accuracy 0–23 bln | Accuracy 24–60 bln |
| ---------------------------------------- | ---------: | ---------: | ----------: | ---------------------: | ------------------: | --------------: | ----------------: | -----------------: |
| WHO Baseline (rumus LMS, tanpa training) |     0,9439 |     0,9286 |      0,9437 |                 0,8988 |              0,9285 |          0,9134 |            0,9121 |             0,9585 |
| Exp1 Decision Tree                       |     0,8243 |     0,7594 |      0,8178 |                 0,8806 |              0,5193 |          0,6533 |            0,6387 |             0,9093 |
| Exp2 Balanced Decision Tree              |     0,8433 |     0,8068 |      0,8421 |                 0,7443 |              0,7943 |          0,7685 |            0,6795 |             0,9183 |
| Exp3 Random Forest                       |     0,9174 |     0,9004 |      0,9185 |                 0,8358 |              0,9406 |          0,8851 |            0,8681 |             0,9400 |
| Exp4 Logistic Regression                 |     0,7744 |     0,7272 |      0,7809 |                 0,5620 |              0,7778 |          0,6525 |            0,6599 |             0,8268 |
| **Exp5 Random Forest + HAZ_WHO**         | **0,9422** | **0,9293** |  **0,9424** |             **0,8982** |          **0,9417** |      **0,9194** |        **0,9117** |         **0,9561** |

Konfigurasi:

- Exp1: `DecisionTreeClassifier(criterion="gini", max_depth=10, random_state=42)`
- Exp2: sama dengan Exp1 + `class_weight="balanced"`
- Exp3: `RandomForestClassifier(n_estimators=100, max_depth=10, class_weight="balanced", random_state=42, n_jobs=-1)`
- Exp4: `StandardScaler` + `LogisticRegression(class_weight="balanced", max_iter=2000, random_state=42)`
- Exp5: sama dengan Exp3, dengan tambahan fitur `HAZ_WHO` (offset umur 0,5 bulan)

Confusion matrix:

- WHO Baseline: `[[4612, 0, 119], [0, 844, 65], [168, 95, 2067]]`
- Exp1: `[[4425, 0, 306], [189, 472, 248], [593, 64, 1673]]`
- Exp2: `[[4319, 15, 397], [117, 722, 70], [417, 233, 1680]]`
- Exp3: `[[4398, 13, 320], [1, 855, 53], [116, 155, 2059]]`
- Exp4: `[[3857, 199, 675], [0, 707, 202], [370, 352, 1608]]`
- Exp5: `[[4538, 0, 193], [0, 856, 53], [118, 97, 2115]]`

Status: hasil ini diperoleh dengan menjalankan `growwithme_ha_experiments.py` pada `Preprocessed Data.xlsx`. Hasil Exp1 dan Exp2 sama persis dengan hasil tim sebelumnya. **Selesai:** eksperimen sudah dijalankan ulang di notebook proyek (`Notebook/model_experiments.ipynb`) dan angkanya sama dengan tabel di atas.

### 5.6 Temuan Utama

- Random Forest adalah model ML murni terbaik (Exp3). Logistic Regression memiliki performa terburuk karena batas antarkelas mengikuti kurva pertumbuhan yang tidak linear.
- Decision Tree lemah untuk bayi usia 0–23 bulan (akurasi 64–68%). Exp1 tidak mendeteksi satu pun bayi Severely Stunted pada kelompok usia ini (recall 0,00).
- Tidak ada model yang melampaui rumus WHO. Label dibuat dari Z-Score WHO menggunakan input yang sama, sehingga model belajar meniru klasifikasi WHO. **Jangan mengklaim model lebih baik daripada WHO.** Sisa error WHO baseline (sekitar 5,6%) sebagian besar disebabkan umur yang dicatat dalam bulan penuh, bukan hari.
- Recall Severely Stunted adalah metrik prioritas: gagal mendeteksi anak Severely Stunted (false negative) lebih berbahaya daripada peringatan yang keliru (false positive).
- Baseline kelas mayoritas (selalu menebak Normal): akurasi 59,35%.

### 5.7 Pemilihan Model

- **Model final (kandidat): Exp5 — Random Forest + `HAZ_WHO`.** Recall dan precision Severely Stunted terbaik, serta akurasi terbaik untuk usia 0–23 bulan (kelompok pengguna utama).
- **Cadangan: Exp3 — Random Forest murni**, jika dosen menganggap fitur `HAZ_WHO` tidak diperbolehkan. **Perlu dikonfirmasi ke dosen.**
- Tidak direncanakan: deep learning atau SVM (tidak diharapkan memberi keuntungan dengan 3 fitur tabular, dan lebih sulit dijelaskan).

### 5.8 Keterbatasan

- Label dibuat dari rumus WHO, sehingga model meniru standar yang sudah ada.
- Umur hanya tersedia dalam bulan penuh, sehingga menimbulkan error untuk anak dengan Z-Score di dekat batas −2 dan −3.
- Cara pengukuran tidak tercatat di dataset (panjang badan/berbaring untuk < 24 bulan, tinggi badan/berdiri untuk ≥ 24 bulan), sehingga koreksi 0,7 cm dari WHO tidak dapat diterapkan.
- Sumber dataset belum terverifikasi, dan populasinya memiliki prevalensi stunting tinggi.

### 5.9 Artefak yang Disimpan (dihasilkan oleh notebook eksperimen) — Selesai

Ketiga artefak tersimpan di folder `Notebook/` (sejajar dengan `model_experiments.ipynb`):

- `model_rf_who_ha.joblib` — model Exp5
- `who_lhfa_0_5_lms_backend.csv` — tabel LMS WHO untuk backend
- `model_metadata.json` — fitur, encoding gender, offset umur, urutan kelas, batas kategori, dan metrik test

## 6. Batasan Teknis

**Arsitektur aplikasi (disetujui tim, 19 Desember 2026):** frontend memakai **Streamlit** dan memanggil model secara langsung di proses yang sama (`growth_predictor.py` dan `chatbot/chatbot.py`). **Backend Flask/REST API dibatalkan.**

**API AI/ML eksternal dilarang**, termasuk OpenAI API, Gemini API, API prediksi AI eksternal, dan layanan inferensi ML yang di-hosting pihak ketiga.

Model ML harus dilatih oleh tim dan dijalankan secara lokal. Teknologi lokal yang dapat digunakan antara lain Python, Pandas, NumPy, Scikit-learn, Matplotlib, dan Joblib.

Aturan tambahan:

- Model `.joblib` harus dimuat dengan versi scikit-learn yang sama dengan saat training. Simpan `requirements.txt`.
- Aplikasi (lewat `growth_predictor.py`) harus memvalidasi input (umur 0–60 bulan, rentang tinggi badan yang wajar) dan selalu menampilkan disclaimer bahwa hasil bukan diagnosis.

**Perlu dikonfirmasi ke dosen:**

1. Apakah fitur `HAZ_WHO` (Exp5) dapat diterima, atau harus menggunakan model murni (Exp3).

Pertanyaan tentang REST API buatan sendiri tidak lagi relevan, karena backend Flask dibatalkan.

### 6.1 Aplikasi Streamlit: Tahap 1, 1.5, dan sesi C1–H — Sedang dikerjakan (kode selesai dan lulus uji otomatis; tampilan di browser perlu diverifikasi)

Menjalankan dari folder proyek: `.venv\Scripts\python.exe -m streamlit run app.py`

- **Layar pembuka dan pengenalan (sesi C2):** `core/pembuka.py`, dipanggil `app.py` sebelum halaman. Splash adalah lapisan CSS di atas halaman (1,5 detik + pudar 0,4 detik, tombol "Mulai"), sekali per sesi; memuat ulang browser memunculkannya lagi karena `st.session_state` baru. Waktunya dihitung di browser, bukan di server: versi dengan `st.fragment(run_every=...)` bisa habis sebelum sempat terlihat. Pengenalan 4 langkah hanya jika belum ada profil (3 langkah tanpa formulir jika dibuka lagi dari Profil).
- **Profil:** nama, tanggal lahir, dan jenis kelamin. Formulir dan validasinya di `core/profile_form.py`, dipakai juga oleh pengenalan. Tanggal lahir wajib dan tidak boleh di masa depan. Umur ditulis "1 tahun 3 bulan", atau "5 bulan 3 hari" di bawah 1 tahun. **Beberapa anak (sesi G):** paling banyak 5 (`MAKS_ANAK`), dengan catatan terpisah. `child_picker()` di Beranda dan Profil hanya tampil jika anaknya lebih dari satu; semua halaman memakai anak yang aktif. Mengganti anak juga mengosongkan percakapan Wippy dan isian yang belum disimpan. Tambah dan hapus anak ada di Profil. Halaman lain menampilkan tombol ke Profil jika profil belum diisi.
- **Batas usia 0–60 bulan:** mulai genap 61 bulan (`is_over_age()`), semua halaman menampilkan `st.info`; formulir pengukuran dan kartu hasil hilang, sedangkan riwayat, grafik, imunisasi, dan milestone tetap bisa dibuka.
- **Pesan galat:** `app.py` menampilkan `error_card()` jika halaman gagal dimuat (rincian di terminal). `saving()` menampilkan toast "Tersimpan ✓" atau pesan ramah jika file tidak bisa ditulis. Tanggal rusak di `profil.json` diperlakukan seperti JSON rusak (dicadangkan).
- **Pertumbuhan:** umur dihitung dalam hari → `GrowthPredictor.predict(age_days=...)`; kartu hasil, Z-Score WHO, keyakinan model, disclaimer, grafik WHO (z = −3, −2, 0, +2; rentang 0–24 atau 0–60 bulan), dan riwayat yang bisa dihapus per baris. Kartu hasil memuat kategori, arti, saran, tanggal, "Standar: WHO Child Growth Standards 2006", disclaimer, dan tombol "Tanya Wippy tentang hasil ini" (menjelaskan pengukuran di kartu itu). Berat badan hanya dicatat dan diberi label belum dinilai. Jika status model berbeda dari rumus WHO, perbedaan itu ditampilkan. Satu tanggal hanya boleh punya satu pengukuran.
- **Beranda:** kartu anak (umur, status tinggi terakhir, imunisasi berikutnya, progres milestone; `core/dashboard.py`), "Perlu diperhatikan" (lihat Fitur 4), chip kategori (menekannya membuka Knowledge Hub dengan kategori itu terpilih, lewat `st.session_state["kategori_hub"]`), grid menu 2 kolom (6 tombol), "Tahukah kamu?" (berganti tiap hari; nutrisi, pertumbuhan, atau perkembangan), dan "Artikel untukmu" (sampai 3 kartu geser, satu per kategori). Keduanya sesuai umur, bukan tanda bahaya, dan diambil dari `data/konten/` (`home_articles()` di `core/konten.py`).
- **Interaksi (sesi C1, 19 Desember 2026):** efek hover/tekan dan animasi masuk ada di bagian akhir `style.css` dan mati jika `prefers-reduced-motion` aktif. Pop up memakai `article_dialog()`, kartu ringkas memakai `notice_card()`, konfirmasi simpan memakai `toast_saved()` ("Tersimpan ✓"). Tombol "← Kembali" (`back_link()` di `app.py`) muncul di setiap halaman selain Beranda dan selalu menuju Beranda.
- **Imunisasi:** lihat Fitur 2 di Bagian 3. **Milestone:** lihat Fitur 3B. **Wippy:** lihat Fitur 1. **Knowledge Hub:** lihat Fitur 4.
- **Navigasi bawah:** Beranda, Tumbuh, Wippy, Imunisasi, Profil. Milestone dan Knowledge Hub dibuka dari Beranda atau dari chat.
- **Alamat langsung:** buka aplikasi lewat `http://localhost:8501`. Jika alamat halaman (misalnya `/imunisasi`) dibuka langsung sebelum Beranda pernah dimuat sejak server menyala, Streamlit memakai mode lama folder `pages/`, sehingga CSS, navigasi bawah, dan tombol Kembali tidak muncul. Belum diperbaiki.
- **Format penyimpanan versi 2 (sesi G):** `{"versi": 2, "aktif": id, "anak": [{"id", "foto", "profil", "pengukuran", "imunisasi", "milestone"}]}`, sama untuk mode lokal dan publik. File versi 1 dimigrasi di memori; saat pertama kali ditulis ulang, aslinya disalin ke `data/profil.sebelum-multi-anak.json` (tidak pernah ditimpa; masuk `.gitignore`). Jika penyalinan gagal, data tidak ditulis. Kode lama tidak bisa membaca versi 2 dan akan menganggapnya rusak.
  - Anak aktif berlaku per sesi browser. Jika anak yang sedang dibuka dihapus dari tab lain, penyimpanan dibatalkan dengan pesan (`AnakTidakAda`), bukan ditulis ke anak lain.
- **Penyimpanan:** `data/profil.json` hanya berisi data mentah; umur, status, dan Z-Score dihitung ulang saat ditampilkan. File ini berisi data pribadi anak: jangan dimasukkan ke Git. Folder proyek berada di OneDrive, sehingga file ini dapat ikut tersinkron ke cloud.
- Pengaturan: `.streamlit/config.toml` mematikan statistik penggunaan Streamlit. Akses dari luar komputer ini ditolak oleh `core/storage.py` dalam mode lokal (lihat "Siap deploy" di bawah). Font disimpan di `static/fonts/` (tidak butuh internet; lihat sesi F).
- **Desain (Tahap 1.5):** bingkai HP 430px, navigasi bawah tetap (`st.navigation(position="hidden")` + `bottom_nav()`), header dengan maskot Tippy, kartu ikon, chip kategori, dan kartu status pastel. Maskot memakai gambar dari `assets/tippy/` (lihat Bagian 6.2). `toolbarMode = "minimal"` menyembunyikan tombol Deploy.
- **Keputusan warna (sesi D):** merah hanya untuk pesan darurat Wippy, peringatan KIPI gawat, serta hasil Pendek/Sangat pendek (kartu hasil dan RISK012 di Beranda; kartu hasil "Pendek" bernada oranye). Artikel, milestone, dan imunisasi di Beranda netral. Warna utama tombol `#2F6B45` (sebelumnya `#6B9E78`, kontras teks putihnya kurang). Teks caption, sudut kolom isian, dan expander diseragamkan di `style.css`; ruang kanan grafik ditambah supaya "0 (median)" tidak terpotong.
- **Bug grafik (Tahap 1.5):** `padding=12` membuat Streamlit gagal menggambar grafik ("Cannot create property 'bottom' on number '12'"). Padding sudah dihapus; jangan mengisi padding Altair dengan angka tunggal. Sudah dicek lewat Chrome headless (19 Desember 2026): grafik tergambar dan tidak ada error JavaScript. AppTest sendiri tidak menjalankan JavaScript.
- **Penanganan input tidak wajar (diperbaiki 19 Desember 2026):** halaman menangkap `ValueError`, bukan `InputError`. Setelah Streamlit memuat ulang modul, predictor di cache masih memakai kelas `InputError` lama sehingga `except InputError` tidak cocok. Pengukuran yang ditolak tidak disimpan.
- **Uji otomatis (`tests/uji_aplikasi.py`, mode `predict`, `pages`, `maskot`, `imunisasi`, `milestone`, `konteks`, `darurat`, `wippy`, `info`, `pembuka`, `beranda`, `skenario`, `publik`, `tampilan`, `milestone_hasil`, `lingkar_kepala`, `multi_anak`, `foto_profil`, dan `form_reset`; 20 Desember 2026, 19 mode lulus):** semua halaman berjalan tanpa error (Streamlit AppTest), alur simpan/hapus/validasi, contoh prediksi, dan kurva WHO cocok dengan rumus di `growth_predictor.py`, dan spesifikasi grafik tanpa padding berupa angka. Mode `info` juga memeriksa bahwa Knowledge Hub bebas warna merah. Perpindahan halaman di AppTest melewati `app.py`, kecuali lewat `buka()` di mode `tampilan` dan `publik`, yang memaksanya memakai `st.navigation`; tombol Kembali dan footer diuji dengan cara itu. Navigasi bawah tetap dicek di browser. Cek Chrome headless sesi C1 (lebar 430 dan 360px, profil contoh): tanpa error, tanpa geser samping, dan pop up berhenti di atas navigasi bawah. Jangan menjalankan semua mode sekaligus: 12 proses bersamaan menghabiskan memori (maksimal sekitar 4). Sesi D dicek dengan cara yang sama di 430 dan 360px: semua halaman, pop up Milestone, chip kategori, tombol Kembali, dan navigasi bawah tidak menutupi isi. Sesi C2 dicek dengan cara yang sama pada salinan aplikasi (splash, pengenalan, Beranda, Pertumbuhan, Wippy, Knowledge Hub, anak di atas 60 bulan). Sesi G: alur tambah anak, ganti anak, ukur, check-in, Hasil Perkembangan, dan hapus anak, pada mode lokal dan publik, 430 dan 360px. Sesi H: urutan Beranda, unggah dan hapus foto, ubah data, tambah anak, dan pengukuran, dengan kombinasi yang sama.

- **Uji skenario Wippy (sesi D):** 10 kasus, hasil apa adanya di `tests/hasil_uji_wippy.md`: 8 sesuai, 2 tidak sesuai ("Anakku suka lepeh makanan…" mendapat saran MPASI, bukan FAQ 12; "Umur segini harusnya anakku sudah bisa apa aja?" dijawab cadangan karena lapisan konteks tidak mengenalinya). Pola dan chatbot tidak diubah karenanya. Ini uji fungsi, bukan ukuran akurasi.

**Polish tampilan (sesi F, 20 Desember 2026):**

- **Teks:** tiga lapis, yaitu Fredoka 600 (judul halaman, "Halo, nama!"), Plus Jakarta Sans 600–700 (heading, judul kartu, tombol), dan Nunito 400 (isi; penekanan 700). Semuanya berlisensi SIL OFL, subset latin dari Google Fonts, didaftarkan di `.streamlit/config.toml` (`[[theme.fontFaces]]`, `enableStaticServing`). Ukuran, warna teks, jarak, sudut, dan bayangan diatur lewat variabel di awal `style.css`.
- **Kontras:** dihitung di browser untuk semua teks di tujuh halaman; semuanya minimal 4,5:1 (teks besar 3:1). Warna terracotta `#A3532B` hanya untuk label kecil, bukan peringatan.
- **Footer** (`footer()` di `core/ui.py`): nama pembuat di setiap halaman dan pengenalan. Dibuat sebelum isi halaman dan diletakkan paling bawah lewat CSS `order`, supaya tetap ada saat halaman memanggil `st.stop()`.
- **FAQ aplikasi** (`core/faq_aplikasi.py`): 11 pertanyaan tentang cara memakai aplikasi, di bawah Beranda (juga tanpa profil). Terpisah dari `chatbot/faq.csv`. Jawaban tentang penyimpanan data mengikuti mode yang aktif.
- **Tab:** chip Beranda, kategori Knowledge Hub, dan "Lompat ke usia" berupa satu baris yang digeser ke samping; ukurannya tidak berubah saat dipilih. Skrip kecil di footer (`GESER_TAB`) menggeser tab yang baru dipilih ke tengah. Kelompok usia Milestone tetap berupa kotak pilihan.
- **Animasi:** isi halaman masuk 220 ms (`page_transition()`). Pembungkus navigasi bawah dan splash harus dikecualikan, karena `transform` merusak `position: fixed`. Semua animasi mati jika `prefers-reduced-motion` aktif.

**Foto profil dan formulir (sesi H, 20 Desember 2026):**

- **Halaman Profil** menampilkan kartu profil; "Ubah data", "Ganti foto", dan "Tambah anak" membuka pop up dengan tombol Batal. Formulir hanya terbuka langsung jika belum ada profil.
- **Formulir setelah simpan:** berhasil → pop up tertutup atau kolom kosong lagi; ditolak → isian tetap ada beserta pesannya. Caranya dengan nomor di kunci widget (`fresh_form()` di `core/profile_form.py`, `ukur_form_ke` di `pages/pertumbuhan.py`), bukan `clear_on_submit`, yang juga mengosongkan isian yang ditolak. Checklist Milestone dan status Imunisasi sengaja tidak dikosongkan, karena pilihannya memang menampilkan catatan yang tersimpan.
- **Pemrosesan foto** (`core/foto.py`, Pillow): JPG/PNG/WEBP sampai 5 MB dan 50 megapiksel, orientasi diperbaiki, dipotong persegi dari tengah, 256×256 px, lalu disimpan sebagai JPEG baru tanpa EXIF, lokasi GPS, komentar, dan profil warna.
- **Penyimpanan foto:** mode lokal di `data/foto/<id anak>.jpg` (masuk `.gitignore`), dan `profil.json` hanya berisi nama filenya di field `foto`. Mode publik hanya di `st.session_state["gwm_foto"]`. Menghapus anak ikut menghapus fotonya; jika fotonya tidak bisa dihapus, anaknya juga tidak dihapus.
- **Batas file sementara:** bawaannya Starlette menaruh unggahan di atas 1 MB di file sementara server. `core/foto.py` menaikkan `MultiPartParser.spool_max_size` supaya foto tetap di memori. Periksa lagi jika Streamlit atau Starlette diperbarui.
- Foto tampil di kartu Profil, pemilih anak (lewat CSS, karena labelnya hanya menerima teks), dan kartu anak di Beranda.

**Siap deploy (sesi E, 19 Desember 2026): Streamlit Community Cloud lewat GitHub.** Push dan deploy dilakukan sendiri oleh tim; **belum pernah dijalankan di Community Cloud**.

- **Mode publik** (`public_mode()` di `core/storage.py`): aktif jika secrets berisi `PUBLIC_MODE = true` atau variabel lingkungan `GWM_PUBLIC_MODE=1`. Semua data (profil, pengukuran, imunisasi, milestone) hanya ada di `st.session_state` per pengunjung; tidak ada yang ditulis ke disk, dan cadangan `profil.rusak-*` tidak berjalan. Data hilang saat tab ditutup atau dimuat ulang. Banner "Mode demo publik" dihapus pada sesi F; gantinya satu baris "Versi demo · data hanya tersimpan di tab ini" di footer (`footer()` di `core/ui.py`), hanya dalam mode publik.
- **Mode lokal** (bawaan) tetap memakai `data/profil.json`. `address = "localhost"` dihapus dari `.streamlit/config.toml` karena berisiko membuat aplikasi tidak terjangkau di Community Cloud (belum terbukti, hanya kehati-hatian). Gantinya, `core/storage.py` menolak pengunjung yang alamat IP-nya bukan localhost sebelum data dibaca. Ini juga pengaman jika `PUBLIC_MODE` lupa diisi, tetapi jangan diandalkan: jika proxy server tampil sebagai localhost, pengaman ini tidak aktif.
- **Git:** `.gitignore` mengecualikan data pribadi, `Dataset/`, dan notebook (kecuali tiga artefak model). `.gitattributes` (`* -text`) menjaga isi file tetap sama byte demi byte, supaya sha256 di dokumen ini tetap cocok.
- **Paket:** `requirements.txt` hanya untuk aplikasi (ditambah `scipy` dan `starlette` yang dikunci); paket notebook ada di `requirements-dev.txt`. Python 3.14.3. Semua paket punya wheel Linux untuk Python 3.14.
- **Cek:** salinan dari indeks git (sekitar 10 MB, 95 file) dijalankan dalam mode publik di folder yang membedakan huruf besar-kecil, lalu dibuka lewat Chrome headless 430px: tujuh halaman tanpa error, dua pengunjung terpisah, tanpa file baru di disk.
- **Diketahui:** tanggal memakai jam server. Di Community Cloud (kemungkinan UTC), "hari ini" bisa tertinggal satu hari antara pukul 00.00 dan 07.00 WIB. Belum diperbaiki.

### 6.2 Maskot Wippy

**Nama tampilan asisten/maskot adalah "Wippy"** (sebelumnya Tippy). Nama file gambar, folder `assets/tippy/`, dan helper `tippy()` tidak diganti.

Gambar: 19 PNG transparan di `assets/tippy/` (184–270 px). Jangan diubah, dihapus, atau dipindahkan. `tippy.png` dan `tippy_melambai.png` adalah file yang identik.

Helper di `core/ui.py`: `tippy(nama, ukuran)` menghasilkan HTML untuk dipakai di `st.html()`. Jika gambar tidak ada atau rusak, yang tampil emoji 🐻. Ukuran tidak pernah melebihi ukuran asli gambar. `tippy_icon(key, nama)` memasang Tippy sebagai ikon tombol lewat CSS, karena `st.button` tidak menerima gambar. Ukuran (sesi D): header 112px (92px di layar ≤ 400px, lewat `style.css`), kartu hasil Normal 84px, ilustrasi 160px, gambar kecil artikel 78–140px.

| Tempat | Gambar | Status |
| --- | --- | --- |
| Header Beranda | `tippy_melambai` | Terpasang |
| Header Pertumbuhan | `tippy_bermain` | Terpasang |
| Splash / langkah 1 pengenalan | `tippy_melambai` / `tippy_peluk_bayi` | Terpasang |
| Header Profil | `wajah_gembira` | Terpasang |
| Keadaan kosong (profil atau pengukuran belum ada) | `tippy_tidur_bayi` | Terpasang |
| Kartu hasil Normal | `wajah_berbinar` | Terpasang |
| Kartu hasil Stunted / Severely Stunted | tanpa maskot (jangan ekspresi lucu) | Terpasang |
| Tombol menu Tanya Wippy | `wajah_senyum` | Terpasang |
| Chat: header dan avatar | `wajah_senyum` | Terpasang |
| Chat: hasil Pendek / Sangat pendek | tanpa maskot (ikon info netral) | Terpasang |
| Chat: menawarkan saran (tingkat sedang) | `wajah_bingung` | Terpasang |
| Chat: tidak menemukan jawaban (tingkat rendah) | `wajah_sedih` | Terpasang |
| Header Knowledge Hub | `tippy_membaca` | Terpasang |
| Header Milestone | `tippy_peluk_bayi` | Terpasang |
| Header Imunisasi | `tippy_hati` | Terpasang |
| Gambar kecil artikel: Pertumbuhan / Nutrisi / Imunisasi | `tippy_bermain` / `tippy_hati` / `wajah_senyum` | Terpasang |
| Gambar kecil artikel: Perkembangan / KIPI / Lainnya | `tippy_peluk_bayi` / `tippy_tidur_bayi` / `tippy_membaca` | Terpasang |
| Gambar kecil artikel tanda bahaya atau "Penting diketahui" | tanpa maskot (emoji) | Terpasang |

**Pesan darurat TIDAK BOLEH memakai maskot**, termasuk avatar chat pada pesan tersebut.

## 7. Prinsip Pengalaman Pengguna

Aplikasi harus:

- Tidak membebani orang tua baru dengan istilah medis yang terlalu teknis.
- Menyajikan informasi pertumbuhan dan milestone dalam bahasa yang mudah dipahami.
- Menggunakan grafik visual dan ringkasan progres yang jelas.
- Memberikan informasi yang dapat ditindaklanjuti dan sesuai usia anak.
- Menghindari bahasa yang menakut-nakuti atau menghakimi.
- Membedakan dengan jelas antara informasi edukasi dan diagnosis medis.
- Mendorong orang tua mencari bantuan profesional bila diperlukan.

## 8. Ringkasan Status Proyek

**Selesai**

- Konsep proyek dan perencanaan fitur
- Pengumpulan dan evaluasi dataset
- Pembersihan data, preprocessing, EDA, pemilihan fitur, pembuatan target, dan train-test split untuk H/A
- Experiment 1–5 dan perbandingan dengan WHO baseline
- Pemilihan model (kandidat: Exp5; cadangan: Exp3)
- Menjalankan ulang eksperimen di `Notebook/model_experiments.ipynb` (angka sama dengan Bagian 5.5) dan menyimpan artefak model di `Notebook/`
- Fungsi prediksi H/A dengan validasi input dan disclaimer (`growth_predictor.py`)
- `requirements.txt` (versi persis dari `.venv`)
- Persiapan deploy publik: mode publik, `.gitignore`, dan simulasi dari salinan bersih (lihat Bagian 6.1); deploy-nya sendiri belum dilakukan

**Sedang dikerjakan**

- Aplikasi Streamlit Tahap 1 dan 1.5 (Profil, Pertumbuhan, grafik H/A, desain bergaya HP): kode selesai dan lulus uji otomatis; tampilan perlu diverifikasi tim di browser (lihat Bagian 6.1)
- Halaman Imunisasi (jadwal, tiga status dosis, imunisasi kejar, info KIPI) dan halaman Milestone (checklist, progres, riwayat check-in): kode selesai dan lulus uji otomatis; tampilan sudah dicek lewat Chrome headless (lebar 430 dan 360px), perlu dilihat tim; isi data perlu diverifikasi tim; pengingat dan deskripsi vaksin belum ada (lihat Fitur 2 dan 3B)
- Halaman chat Wippy, lapisan konteks, dan Parenting Knowledge Hub: kode selesai dan lulus uji otomatis; tampilan sudah dicek lewat Chrome headless, perlu dilihat tim (lihat Fitur 1 dan Fitur 4)
- Chatbot FAQ (`chatbot/`): v3 dikunci (kamus sinonim, 8 variasi per FAQ, indeks jawaban, tiga tingkat keyakinan). Validasi gabungan (optimis): jawab benar langsung 66,67%, benar di 3 saran 22,22%, terbantu 88,89%, salah jawab langsung 3,33%, tolak luar topik 80%. **Angka resmi v3 (uji `test_ai.csv`, dibuat AI di sesi terpisah, sekali jalan): jawab benar langsung 68,33%, benar di 3 saran 21,67%, terbantu 90%, salah jawab langsung 0%, tolak luar topik 60% (target 80% belum tercapai; 20% luar topik dijawab langsung).** Sisa pekerjaan: memperbaiki penolakan luar topik (termasuk membedakan anak dari hewan/benda), anggota tim menulis set uji baru (`TEMPLATE_test_tim.csv`, `daftar_topik_faq.md`), verifikasi isi 40 jawaban terhadap sumber resmi, dan memperbanyak FAQ (target 100–200 pasang).

**Belum dimulai**

- Tambahan ML opsional: 5-fold stratified CV untuk RF, feature importance, GridSearchCV kecil (scoring `f1_macro`, hanya pada data train)
- Perhitungan Berat Badan menurut Umur dan Berat Badan menurut Panjang/Tinggi Badan, beserta grafiknya
- Pengingat check-in milestone
- Pengingat/notifikasi imunisasi dan `vaksin_deskripsi.csv`
- `aktivitas_stimulasi.csv` (opsional; kegiatan dari CDC di `referensi/` sudah dipakai sebagai bawaan)
- Pengujian aplikasi dengan pengguna

## 9. Langkah Berikutnya (berurutan)

1. Mengonfirmasi pertanyaan `HAZ_WHO` di Bagian 6 kepada dosen.
2. Memeriksa tampilan Streamlit Tahap 1.5 di browser (termasuk grafik), termasuk Beranda dan interaksi sesi C1.
3. Chatbot FAQ: (a) anggota tim menulis set uji baru tanpa membuka faq.csv atau set validasi (`chatbot/TEMPLATE_test_tim.csv` + `chatbot/daftar_topik_faq.md`), lalu menjalankan `python chatbot/evaluate_chatbot.py check --file ...` dan, jika bersih, `test --file ...` **satu kali**. Hasilnya menjadi angka resmi v3. (b) Memverifikasi 40 jawaban di `chatbot/faq.csv` terhadap sumber resmi. (c) Memperbanyak FAQ hingga 100–200 pasang. Ini pekerjaan paling lama, karena kontennya tidak bisa dibuat otomatis dengan kode. `val_questions.csv` dan `val2_questions.csv` hanya untuk validasi.
4. Memverifikasi isi `referensi/` (lihat `SUMBER.md`) dan data milestone terhadap dokumen CDC dan WHO, memverifikasi data imunisasi terhadap Kepmenkes, dan mengisi `vaksin_deskripsi.csv`.
5. Membuat perhitungan dan grafik Berat Badan menurut Umur dan Berat Badan menurut Panjang/Tinggi Badan.
6. Push ke GitHub dan deploy ke Streamlit Community Cloud (langkah di README.md), lalu memastikan baris "Versi demo" muncul di footer.
7. Memeriksa tampilan sesi C2, D, F, G, dan H di browser (foto profil, splash, pengenalan, Beranda, pop up Milestone, Hasil Perkembangan, lingkar kepala, pilihan anak, font, tab, FAQ, footer).

## 10. Struktur Repositori (bagian utama)

```
ML/
├── CLAUDE.md                      # dokumen ini
├── README.md                      # cara memasang, menjalankan, dan ringkasan proyek
├── app.py                         # titik masuk Streamlit: konfigurasi, CSS, navigasi
├── pages/                         # beranda.py, pertumbuhan.py, wippy.py, imunisasi.py, milestone.py, profil.py, info.py
├── core/
│   ├── models.py                  # memuat GrowthPredictor dan FAQChatbot sekali (cache)
│   ├── immunization.py            # jadwal, status dosis, dan materi risiko imunisasi
│   ├── dashboard.py               # ringkasan Beranda dan pemicu "Perlu diperhatikan"
│   ├── pembuka.py                 # splash dan pengenalan aplikasi
│   ├── profile_form.py            # formulir dan validasi profil serta foto
│   ├── foto.py                    # potong, perkecil, dan buang metadata foto profil
│   ├── konten.py                  # artikel Knowledge Hub, milestone per usia, aktivitas (opsional)
│   ├── darurat.py                 # tanda bahaya lapisan aplikasi, dijalankan paling awal
│   ├── wippy_context.py           # lapisan konteks Wippy (regex), terpisah dari chatbot v3
│   ├── faq_aplikasi.py            # FAQ cara memakai aplikasi (Beranda)
│   ├── perkembangan.py            # aturan Hasil Perkembangan dan kegiatan stimulasi
│   ├── lingkar_kepala.py          # Z-Score dan kategori lingkar kepala (rumus WHO)
│   ├── storage.py                 # simpan/muat data/profil.json, atau session_state saja (mode publik)
│   ├── ui.py                      # header, kartu, chip, navigasi bawah, format teks, cek profil
│   └── growth_chart.py            # kurva WHO dan grafik Altair
├── assets/style.css               # tema
├── static/fonts/                  # font dan lisensi OFL, disajikan di /app/static/fonts/
├── assets/tippy/                  # 19 PNG maskot Wippy (jangan diubah atau dipindahkan)
├── tests/uji_aplikasi.py          # uji otomatis aplikasi (data sementara)
├── tests/hasil_uji_wippy.md       # hasil 10 skenario Wippy, ditulis oleh mode `skenario`
├── .streamlit/config.toml         # warna tema dan pengaturan server
├── data/konten/                   # CSV konten (imunisasi, risk_awareness, milestone, dll.)
├── referensi/                     # tabel lingkar kepala WHO, aturan milestone, kegiatan stimulasi, SUMBER.md
├── data/profil.json               # dibuat saat profil disimpan; data pribadi, jangan masuk Git
├── data/foto/                     # foto profil anak; data pribadi, jangan masuk Git
├── requirements.txt               # paket aplikasi, versi persis dari .venv
├── requirements-dev.txt           # tambahan untuk notebook dan eksperimen
├── .gitignore, .gitattributes     # aturan Git
├── growth_predictor.py            # prediksi status H/A + validasi input
├── growwithme_ha_experiments.py   # sumber kode untuk notebook eksperimen
├── who_lhfa_0_5_lms.csv           # tabel LMS WHO LHFA, 0–60 bulan
├── chatbot/                       # chatbot FAQ retrieval (Fitur 1)
│   ├── faq.csv                    # 40 pasang tanya-jawab, 8 variasi (perlu diverifikasi)
│   ├── synonyms.csv               # kamus sinonim domain (v3)
│   ├── chatbot.py                 # class FAQChatbot v3 + deteksi darurat
│   ├── val_questions.csv          # validasi 1, 60 pertanyaan
│   ├── val2_questions.csv         # validasi 2, 55 pertanyaan (bekas uji v2)
│   ├── evaluate_chatbot.py        # mode tune / check --file / test --file
│   ├── locked_config.json         # konfigurasi v3 terkunci + hasil validasi
│   ├── faq_chatbot.joblib         # model v3 terkunci
│   ├── val_results.csv, tune_comparison.csv
│   ├── test_ai.csv                # set uji buatan AI (sesi terpisah), 75 pertanyaan, sudah terpakai
│   ├── test_results_test_ai.csv, test_log_test_ai.json   # hasil uji resmi v3
│   ├── TEMPLATE_test_tim.csv      # template set uji untuk anggota tim
│   ├── daftar_topik_faq.md        # 40 topik FAQ + petunjuk menulis set uji
│   ├── archive_v1/                # hasil, kode, dan model v1
│   └── archive_v2/                # hasil, kode, model, faq.csv, dan set uji v2
├── Dataset/
│   ├── processed_data/
│   └── raw_data/
│       ├── Data_dasar_bayi/       # tabel pertumbuhan WHO (csv/, excel/)
│       ├── Immunization/
│       ├── Milestones/            # CDC_Milestones_2_to_24_Months.csv/.xlsx
│       └── Umum/                  # dataset.csv (FHIRFly), Preprocessed Data.xlsx
├── Notebook/
│   ├── dataset_eval.ipynb
│   ├── model_experiments.ipynb
│   ├── model_rf_who_ha.joblib         # artefak: model Exp5
│   ├── who_lhfa_0_5_lms_backend.csv   # artefak: tabel LMS WHO untuk backend
│   └── model_metadata.json            # artefak: metadata model
└── who_tables/
```

Jangan pernah memasukkan microdata DHS atau folder `data/` ke Git.
