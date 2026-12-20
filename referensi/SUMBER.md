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
