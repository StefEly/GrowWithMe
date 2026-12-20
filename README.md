# GrowWithMe!

Pendamping digital untuk orang tua baru dalam memantau tumbuh kembang anak usia 0–60 bulan. Dibuat untuk tugas AOL mata kuliah Artificial Intelligence.

**Bukan alat diagnosis.** Aplikasi ini untuk edukasi dan pemantauan. Untuk penilaian kondisi anak, hubungi Posyandu, Puskesmas, atau dokter anak.

## Fitur

- **Pertumbuhan:** status tinggi badan menurut umur dari model machine learning, Z-Score WHO, grafik, dan riwayat.
- **Lingkar kepala:** Z-Score dan kategori dari rumus WHO (bukan machine learning), grafik, dan riwayat.
- **Wippy:** chatbot tanya jawab seputar tumbuh kembang anak, dengan pesan khusus untuk tanda bahaya.
- **Imunisasi:** jadwal nasional 0–18 bulan dan catatan dosis.
- **Milestone:** checklist kemampuan per usia dari CDC, kesimpulan Hasil Perkembangan berbasis aturan, dan ide kegiatan di rumah.
- **Beberapa anak:** sampai 5 profil dengan catatan terpisah. Pilih anaknya di Beranda atau Profil.
- **Foto profil:** bisa diganti per anak. Foto diperkecil dan metadatanya (termasuk lokasi) dibuang sebelum disimpan.
- **Knowledge Hub:** 31 bacaan singkat beserta sumbernya.

Semuanya berjalan lokal, tanpa API AI eksternal.

## Cara memasang

Model dilatih dan diuji dengan Python 3.14.3 dan scikit-learn 1.9.1. Versi scikit-learn harus sama. Di PowerShell, dari folder proyek:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Untuk notebook dan eksperimen, pasang juga `requirements-dev.txt`.

## Cara menjalankan

```powershell
.venv\Scripts\python.exe -m streamlit run app.py
```

Buka `http://localhost:8501`, jangan langsung ke alamat halaman seperti `/imunisasi`. Font (Fredoka, Plus Jakarta Sans, Nunito; lisensi SIL OFL) ada di `static/fonts/`, jadi tidak butuh internet.

Uji otomatis: `.venv\Scripts\python.exe tests/uji_aplikasi.py <mode>`. Daftar mode ada di awal file tersebut.

## Deploy ke Streamlit Community Cloud

1. Unggah folder ini ke repositori GitHub. `.gitignore` sudah mengecualikan data anak, dataset mentah, dan `.venv`.
2. Di [share.streamlit.io](https://share.streamlit.io), buat aplikasi baru dari repositori itu. File utamanya `app.py`.
3. Di **Advanced settings**, pilih **Python 3.14**, sama dengan `.venv`. Versi Python hanya bisa diganti dengan menghapus dan membuat ulang aplikasinya.
4. Di kolom **Secrets**, isi:

   ```toml
   PUBLIC_MODE = true
   ```

5. Tekan **Deploy**, lalu pastikan baris "Versi demo" muncul di footer (bagian paling bawah halaman).

**Mode publik** menyimpan data di sesi browser tiap pengunjung, bukan di `data/profil.json`. Pengunjung tidak bisa melihat data satu sama lain, dan datanya hilang saat tab ditutup atau dimuat ulang. Foto profil juga hanya ada di sesi itu. Jangan memasukkan data identitas atau foto anak sungguhan.

Tanpa `PUBLIC_MODE`, aplikasi memakai mode lokal dan menolak pengunjung dari luar komputer yang menjalankannya. Untuk mencoba mode publik di komputer sendiri:

```powershell
$env:GWM_PUBLIC_MODE = "1"
.venv\Scripts\python.exe -m streamlit run app.py
```

## Data anak dan cadangan

Dalam mode lokal, semua catatan ada di `data/profil.json`. File dari versi lama (satu anak) tetap terbaca. Saat pertama kali ada data yang disimpan, file lamanya disalin ke `data/profil.sebelum-multi-anak.json`, lalu formatnya diperbarui.

- Versi aplikasi yang lama tidak bisa membaca format baru. Untuk kembali ke versi lama, pakai file cadangan itu.
- Foto profil ada di `data/foto/`, satu file per anak, dan tidak ikut ke Git. Untuk mencadangkan semuanya, salin `data/profil.json` dan `data/foto/`.
- Jika folder proyek berada di OneDrive, catatan dan foto anak bisa ikut tersinkron ke cloud.
- Menghapus profil di aplikasi ikut menghapus fotonya, tetapi tidak menghapus file cadangan. Hapus sendiri jika sudah tidak diperlukan.

## Struktur folder

| Lokasi | Isi |
| --- | --- |
| `app.py` | Titik masuk aplikasi |
| `pages/` | Tujuh halaman aplikasi |
| `core/` | Aturan, penyimpanan, komponen tampilan, dan FAQ cara memakai aplikasi |
| `assets/` | Gaya tampilan (CSS) dan gambar maskot Wippy |
| `static/fonts/` | File font dan lisensinya (SIL OFL) |
| `growth_predictor.py` | Prediksi status tinggi badan |
| `chatbot/` | Chatbot FAQ, data, dan hasil evaluasinya |
| `Notebook/` | Eksperimen model dan model terlatih |
| `data/konten/` | Data imunisasi, milestone, dan bacaan |
| `referensi/` | Tabel lingkar kepala WHO, aturan milestone, ide kegiatan, dan catatan sumbernya (`SUMBER.md`) |
| `data/profil.json` | Data anak, dibuat otomatis. Data pribadi: jangan dibagikan |
| `data/foto/` | Foto profil anak, dibuat otomatis. Data pribadi: jangan dibagikan |
| `tests/` | Uji otomatis dan hasil uji skenario Wippy |

## Sumber data

- **WHO Child Growth Standards:** tabel LMS untuk Z-Score dan grafik tinggi badan serta [lingkar kepala](https://www.who.int/tools/child-growth-standards/standards/head-circumference-for-age).
- **WHO Motor Development Study (2006):** [rentang usia](https://cdn.who.int/media/docs/default-source/child-growth/child-growth-standards/indicators/motor-development-milestones/mm_windows_table.pdf) kemampuan gerak, untuk Hasil Perkembangan.
- **Dataset pengukuran anak (39.847 baris setelah dibersihkan):** melatih model. Sumber aslinya masih perlu diverifikasi.
- **Kepmenkes HK.01.07/MENKES/1098/2024:** jadwal imunisasi.
- **CDC "Learn the Signs. Act Early.":** milestone dan ide kegiatan, diterjemahkan ke bahasa Indonesia. Rincian dokumennya ada di `referensi/SUMBER.md`.
- **Kemenkes dan WHO:** materi bacaan (parafrase). Sumber tercantum di tiap bacaan.

## Model pertumbuhan

Random Forest dengan fitur jenis kelamin, umur, tinggi badan, dan Z-Score WHO yang dihitung dari ketiganya. Hasil pada 7.970 data uji:

| Model | Akurasi | Macro F1 | Recall Severely Stunted |
| --- | ---: | ---: | ---: |
| Random Forest + Z-Score WHO (dipakai) | 94,22% | 92,93% | 94,17% |
| Rumus WHO tanpa training (pembanding) | 94,39% | 92,86% | 92,85% |

Label data dibuat dari standar WHO, jadi model meniru klasifikasi WHO dan tidak diklaim lebih baik daripada rumus WHO.

## Chatbot Wippy

Chatbot mencari jawaban di 40 pasang FAQ dengan TF-IDF dan cosine similarity, ditambah aturan untuk tanda bahaya dan data anak. Tidak ada jawaban yang dihasilkan model generatif.

Hasil uji resmi chatbot FAQ, 75 pertanyaan buatan AI (60 dalam topik, 15 luar topik), dijalankan satu kali:

| Ukuran | Hasil |
| --- | ---: |
| Dijawab benar langsung | 68,33% |
| Jawaban benar ada di 3 saran | 21,67% |
| Terbantu (gabungan keduanya) | 90,00% |
| Salah jawab langsung | 0,00% |
| Pertanyaan luar topik ditolak | 60,00% (target 80%, belum tercapai) |

Angka ini hanya untuk chatbot FAQ, tidak termasuk aturan tanda bahaya dan data anak.

## Keterbatasan

- Hasil bukan diagnosis, dan tanda bahaya yang tidak terdeteksi Wippy bukan berarti aman. Pada uji kecil, 8 dari 12 kalimat darurat baru dikenali.
- Wippy bisa salah memahami kalimat yang tidak mirip FAQ, dan belum bisa membedakan anak dari hewan atau benda.
- Isi 40 jawaban FAQ ditulis dengan bantuan AI dan masih perlu dicocokkan dengan dokumen resmi.
- Hasil Perkembangan memakai aturan buatan tim, bukan alat skrining yang sudah divalidasi. Hanya lima butir gerak yang punya batas usia dari WHO.
- Isi folder `referensi/` (terjemahan, pembagian domain, dan pasangan butir CDC dengan WHO) dibuat dengan bantuan AI dan masih perlu dicek tim.
- Jadwal imunisasi mengikuti Kepmenkes 1098/2024 dan belum diperbarui dengan keputusan terbaru, termasuk peralihan ke vaksin heksavalen. Halaman Imunisasi hanya menampilkan info tentang heksavalen. Perlu dicek tim.
- Berat badan hanya dicatat, tidak diklasifikasikan.
- Belum ada pengingat otomatis.

## Tips demo

1. Buka halaman Wippy dan kirim satu pertanyaan sebelum presentasi. Muat pertama butuh sekitar 16 detik, setelah itu cepat.
2. Siapkan profil contoh. Jangan memakai data anak sungguhan.
3. Untuk melihat pop up Milestone, tandai satu kemampuan "Belum terlihat", simpan, lalu tekan menu Milestone di Beranda.
