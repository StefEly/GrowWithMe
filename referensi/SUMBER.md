# Sumber data di folder `referensi/`

Semua isi folder ini berstatus **perlu dicek tim** sebelum presentasi. Diambil pada 20 Desember 2026.

## `milestone_panduan.csv`

- **`gerak_who`**: rentang persentil 1–99 (bulan) untuk enam kemampuan gerak kasar. Sumber: WHO Multicentre Growth Reference Study Group. *WHO Motor Development Study: Windows of achievement for six gross motor development milestones.* Acta Paediatrica Suppl 2006;450:86–95. Angkanya dicocokkan dengan [tabel resmi WHO](https://cdn.who.int/media/docs/default-source/child-growth/child-growth-standards/indicators/motor-development-milestones/mm_windows_table.pdf).
- Pasangan butir CDC dengan kemampuan WHO adalah **penilaian penyusun aplikasi**, bukan dari WHO atau CDC. Merangkak dan berdiri sendiri tidak punya butir CDC yang sepadan, jadi dicatat tetapi tidak dipakai.
- Aturan lain (`butir_lain`, `kehilangan_kemampuan`, `prematur`): CDC, *Learn the Signs. Act Early.* CDC menganjurkan bertindak lebih awal jika ada satu atau lebih milestone yang belum tercapai. Aturan "pantau dulu, konsultasi jika masih belum terlihat di kelompok usia berikutnya" adalah aturan aplikasi ini, jadi aplikasi selalu menambahkan bahwa orang tua yang khawatir tidak perlu menunggu.

## `stimulasi_milestone.csv`

98 kegiatan untuk 12 kelompok usia dan 4 domain, diparafrasekan dari saran CDC. Kolom `teks_asli` berisi kutipan bahasa Inggris yang menjadi dasarnya, dan semuanya sudah dicocokkan otomatis dengan dokumen sumber. **Terjemahan dan pembagian domain dibuat asisten AI**, karena CDC tidak membagi sarannya per domain.

| Usia (bulan) | Dokumen |
| --- | --- |
| 2, 4, 6, 15, 24, 30, 48, 60 | Halaman CDC "Milestones by …", bagian *Tips and Activities* |
| 9, 12, 18, 36 | Buklet CDC *Milestone Moments* (edisi lama, sebelum revisi 2022) dan daftar periksa CDC 2021 |

Situs cdc.gov menolak unduhan otomatis, jadi isinya dibaca dari salinan di restoredcdc.org dan larimer.gov. Kolom `url` menunjuk ke salinan yang benar-benar dibaca. Halaman resminya ada di <https://www.cdc.gov/act-early/milestones/index.html>.

Jika tim menambahkan `data/konten/aktivitas_stimulasi.csv`, isinya didahulukan.

## `who_hcfa_0_5_lms.csv`

Parameter LMS dan garis SD lingkar kepala menurut umur, 0–60 bulan, laki-laki (`boys`) dan perempuan (`girls`). Sumber: [WHO Child Growth Standards, head circumference-for-age](https://www.who.int/tools/child-growth-standards/standards/head-circumference-for-age), berkas Excel "Birth to 5 years (z-scores)":

- <https://cdn.who.int/media/docs/default-source/child-growth/child-growth-standards/indicators/head-circumference-for-age/hcfa-boys-0-5-zscores.xlsx>
- <https://cdn.who.int/media/docs/default-source/child-growth/child-growth-standards/indicators/head-circumference-for-age/hcfa-girls-0-5-zscores.xlsx>

Kolomnya hanya digabung dan diberi kolom `sex`; angkanya tidak diubah. Sudah dicek: median saat lahir 34,5 cm (laki-laki) dan 33,9 cm (perempuan), serta 610 nilai hasil rumus LMS cocok dengan kolom SD (selisih di bawah 0,05 cm, yaitu pembulatan). Umur di antara dua bulan dihitung dengan interpolasi linear; dibandingkan dengan tabel harian WHO, selisih mediannya paling besar 0,13 cm.

Hak cipta tabel ada pada WHO. Syarat pemakaiannya mengikuti [kebijakan WHO](https://www.who.int/about/policies/publishing/copyright). **Perlu dicek tim** sebelum aplikasi dipakai di luar tugas kuliah.
