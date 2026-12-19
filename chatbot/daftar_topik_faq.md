# Daftar Topik FAQ Chatbot GrowWithMe!

Panduan untuk anggota tim yang menulis set uji chatbot. Isi pertanyaan Anda di salinan
`TEMPLATE_test_tim.csv` (misalnya `test_tim_namaanda.csv`).

## Cara mengisi

1. **Jangan membuka** `faq.csv`, `val_questions.csv`, `val2_questions.csv`, atau folder arsip.
   Cukup lihat daftar topik di bawah. Tulis pertanyaan dengan kata-kata Anda sendiri, seperti
   orang tua sungguhan bertanya di aplikasi.
2. Kolom:
   - `penulis`: nama atau inisial Anda.
   - `pertanyaan`: satu pertanyaan per baris. Jika ada koma, apit dengan tanda kutip ganda.
   - `expected_id`: id topik di bawah yang seharusnya menjawab pertanyaan itu. **Kosongkan**
     untuk pertanyaan di luar topik (yang tidak dijawab oleh satu pun topik di bawah).
   - `gaya`: salah satu dari `pendek`, `kalimat_panjang`, `formal`, `informal`,
     `campur_inggris`, `salah_ketik`, `luar_topik`.
3. Usahakan setiap topik punya minimal 1–2 pertanyaan, dan sekitar 20–25% pertanyaan berada
   di luar topik (termasuk yang mirip topik bayi/anak, tetapi tidak dibahas di daftar ini).
4. Hindari menulis gejala darurat (kejang, sesak napas, tidak sadar, bibir biru, dehidrasi,
   muntah terus-menerus, demam pada bayi di bawah 3 bulan). Pertanyaan seperti itu langsung
   diarahkan ke IGD dan tidak menguji pencarian FAQ.
5. Setelah selesai, serahkan file Anda. Jangan menguji pertanyaan Anda ke chatbot sendiri
   lebih dulu. Setiap file hanya diuji **satu kali**.

## Daftar topik (id dan pertanyaan utama)

| id | Pertanyaan utama |
| ---: | --- |
| 1 | Apa itu stunting? |
| 2 | Bagaimana cara mengukur tinggi badan anak dengan benar? |
| 3 | Seberapa sering anak perlu ditimbang dan diukur? |
| 4 | Apa arti z-score pada hasil pertumbuhan anak? |
| 5 | Berat badan anak saya tidak naik, apa yang harus dilakukan? |
| 6 | Bagaimana cara mencegah stunting? |
| 7 | Kapan bayi boleh mulai diberi MPASI? |
| 8 | Apa menu MPASI pertama yang baik? |
| 9 | Berapa kali sehari bayi perlu makan MPASI? |
| 10 | Bagaimana tekstur MPASI yang sesuai usia? |
| 11 | Bolehkah MPASI diberi garam, gula, atau madu? |
| 12 | Anak susah makan, apa yang harus dilakukan? |
| 13 | Kapan anak boleh minum susu sapi? |
| 14 | Apa itu ASI eksklusif? |
| 15 | Bagaimana tahu bayi sudah cukup ASI? |
| 16 | Berapa kali bayi baru lahir perlu menyusu? |
| 17 | Bagaimana cara menyimpan ASI perah? |
| 18 | Sampai usia berapa anak sebaiknya disusui? |
| 19 | Apa itu Inisiasi Menyusu Dini (IMD)? |
| 20 | Apa saja imunisasi dasar untuk bayi? |
| 21 | Apakah normal anak demam setelah imunisasi? |
| 22 | Bolehkah anak diimunisasi saat sedang batuk pilek? |
| 23 | Imunisasi anak terlambat, apakah harus diulang dari awal? |
| 24 | Apakah vaksin aman untuk bayi? |
| 25 | Apakah normal bekas imunisasi BCG bernanah? |
| 26 | Kapan bayi mulai bisa tengkurap dan berguling? |
| 27 | Kapan bayi mulai bisa duduk sendiri? |
| 28 | Kapan anak mulai bisa berjalan? |
| 29 | Kapan anak mulai bisa bicara? |
| 30 | Bagaimana cara menstimulasi perkembangan bayi? |
| 31 | Berapa lama anak boleh menonton layar atau gawai? |
| 32 | Apa yang harus dilakukan saat anak demam? |
| 33 | Bagaimana menangani diare pada anak? |
| 34 | Bagaimana cara merawat tali pusat bayi baru lahir? |
| 35 | Apakah bayi kuning itu normal? |
| 36 | Bagaimana mengatasi ruam popok? |
| 37 | Berapa jam tidur yang dibutuhkan bayi dan balita? |
| 38 | Apa itu aplikasi GrowWithMe!? |
| 39 | Apakah hasil di aplikasi ini sama dengan diagnosis dokter? |
| 40 | Bagaimana aplikasi menentukan status pertumbuhan anak? |
