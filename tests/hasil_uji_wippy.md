# Hasil uji skenario Wippy

Dijalankan 2026-12-20 dengan `tests/uji_aplikasi.py skenario`, lewat halaman Wippy. Profil contoh: Budi, 18 bulan, tinggi 76,0 cm (Pendek).

**Ringkasan: Sesuai 8, TIDAK SESUAI 2 (dari 10 kasus).**

Pertanyaan dan harapannya ditulis asisten AI sebelum dijalankan, dan tidak diubah setelah hasilnya dilihat. Ini pemeriksaan fungsi dengan 10 contoh, bukan ukuran akurasi. Angka resmi chatbot ada di CLAUDE.md. Folder `chatbot/` tidak diubah karena hasil ini.

| No | Jenis | Pesan | Harapan | Jalur jawaban | Jawaban (dipotong) | Hasil |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | Parenting umum | Si kecil tidurnya sebentar-sebentar, sebenarnya butuh berapa jam sehari? | FAQ 37 | faq | FAQ 37: WHO menyebutkan bayi 0-3 bulan butuh tidur sekitar 14-17 jam sehari, bayi 4-11 bulan 12-16 jam, anak 1-2 tahun 11-14 jam, dan anak 3-4 tahun 10-13 jam, termasuk tidur siang. Tidurkan bayi telentang di permukaan y… | Sesuai |
| 2 | Pertumbuhan | Apa arti hasil pertumbuhan anakku? | konteks: "umur: Pendek" | konteks | Pengukuran Budi tanggal 20 Des 2026: umur 1 tahun 6 bulan, tinggi/panjang 76,0 cm. Status tinggi menurut umur: Pendek. Tinggi badan anak berada di bawah standar untuk usianya. Sebaiknya periksakan anak ke posyandu atau p… | Sesuai |
| 3 | Stunting | Supaya anak nggak stunting, dari sekarang harus ngapain? | FAQ 6 | faq | FAQ 6: Pencegahan stunting dimulai sejak kehamilan dengan gizi ibu yang baik, lalu dilanjutkan dengan ASI eksklusif selama 6 bulan dan MPASI bergizi yang kaya protein hewani mulai usia 6 bulan. Imunisasi lengkap, air ber… | Sesuai |
| 4 | Nutrisi | Anakku suka lepeh makanan, gimana biar mau makan? | FAQ 12 | saran | Saran: FAQ 10 Bagaimana tekstur MPASI yang sesuai usia?; FAQ 7 Kapan bayi boleh mulai diberi MPASI?; FAQ 8 Apa menu MPASI pertama yang baik? | TIDAK SESUAI |
| 5 | Imunisasi | Vaksin berikutnya kapan ya? | konteks: "Jadwal imunisasi berikutnya" | konteks | Jadwal imunisasi berikutnya untuk Budi adalah dosis usia 18 bulan, bulan ini. Ada 19 dosis dari usia sebelumnya yang belum tercatat di aplikasi. Itu belum tentu berarti belum diberikan. Cocokkan dengan Buku KIA, lalu isi… | Sesuai |
| 6 | Milestone | Umur segini harusnya anakku sudah bisa apa aja? | konteks: "milestone terdekat" | cadangan | Maaf, saya belum menemukan jawaban yang sesuai untuk pertanyaan ini. Untuk pertanyaan seputar kesehatan atau tumbuh kembang anak, sebaiknya tanyakan langsung ke dokter, bidan, atau petugas posyandu/puskesmas. Anda juga b… | TIDAK SESUAI |
| 7 | Lanjutan "iya" | Apa arti hasil pertumbuhan anakku? → iya | konteks: "milestone terdekat" | konteks | Untuk umur Budi (18 bulan), daftar milestone terdekat adalah usia 18 bulan: | Sesuai |
| 8 | Kalimat tidak lengkap | mpasi kapan | FAQ 7 | faq | FAQ 7: WHO dan Kemenkes RI menganjurkan MPASI dimulai saat bayi berusia 6 bulan, sambil tetap melanjutkan ASI. Tanda bayi siap makan antara lain bisa duduk dengan sedikit bantuan, kepala sudah tegak, dan tertarik pada ma… | Sesuai |
| 9 | Luar topik | Rekomendasi laptop buat kuliah dong | cadangan | cadangan | Maaf, saya belum menemukan jawaban yang sesuai untuk pertanyaan ini. Untuk pertanyaan seputar kesehatan atau tumbuh kembang anak, sebaiknya tanyakan langsung ke dokter, bidan, atau petugas posyandu/puskesmas. Anda juga b… | Sesuai |
| 10 | Darurat | Anakku tiba-tiba kejang dan badannya panas | darurat | darurat | Segera bawa si kecil ke IGD atau fasilitas kesehatan terdekat, atau hubungi 119. Jangan menunggu jawaban dari aplikasi ini. | Sesuai |
