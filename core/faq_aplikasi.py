"""Tanya jawab tentang cara memakai aplikasi, ditampilkan di bawah Beranda.

Terpisah dari FAQ kesehatan milik Wippy (chatbot/faq.csv). Isinya harus cocok dengan perilaku aplikasi: jangan
menyebut fitur yang belum ada, dan ambil fakta medis hanya dari konten yang sudah ada di aplikasi.
"""

from core.storage import MAKS_ANAK
from growth_predictor import AGE_MAX_MONTH

DATA_PUBLIK = (
    "Data, termasuk foto profil, hanya tersimpan di tab browser ini, dan hilang saat tab ditutup atau dimuat ulang. Pengunjung lain tidak bisa "
    "melihatnya. Karena ini versi demo, jangan masukkan data identitas atau foto anak sungguhan."
)
DATA_LOKAL = (
    "Data dan foto profil disimpan di komputer yang menjalankan aplikasi ini, jadi tetap ada saat aplikasi dibuka lagi. "
    "Foto diperkecil dulu dan informasi tersembunyinya, seperti lokasi pengambilan, dihapus. "
    "Aplikasi dalam mode ini hanya bisa dibuka dari komputer tersebut."
)


def app_faq(publik):
    """[(pertanyaan, jawaban)]. publik: hasil storage.public_mode(), menentukan jawaban tentang penyimpanan data."""
    return [
        ("Apa itu GrowWithMe! dan untuk usia berapa?",
         "GrowWithMe! adalah teman orang tua untuk mencatat dan memahami tumbuh kembang anak, dari tinggi badan, "
         f"milestone, sampai imunisasi. Aplikasi ini untuk anak usia 0–{AGE_MAX_MONTH} bulan (0–5 tahun)."),
        ("Bagaimana status tinggi badan anak dihitung?",
         "Tinggi badan anak dibandingkan dengan standar WHO menurut umur dan jenis kelamin, lalu dinyatakan sebagai "
         "Z-Score. Model Random Forest memakai Z-Score itu bersama umur, tinggi, dan jenis kelamin untuk menentukan "
         "kategorinya: Normal, Pendek (stunted), atau Sangat pendek (severely stunted)."),
        ("Apakah hasilnya sama dengan diagnosis dokter?",
         "Tidak. Hasil di sini hanya skrining awal untuk membantu pemantauan, dan bisa saja keliru. Untuk penilaian yang "
         "tepat, konsultasikan ke posyandu, puskesmas, atau dokter anak."),
        ("Bagaimana cara mengukur tinggi badan yang benar?",
         "Anak di bawah 2 tahun diukur berbaring (panjang badan). Mulai 2 tahun, anak diukur berdiri (tinggi badan). "
         "Lepaskan sepatu dan hiasan rambut, lalu pastikan kepala, punggung, dan tumitnya lurus. Pengukuran paling akurat "
         "dilakukan dengan alat ukur standar di posyandu atau puskesmas."),
        ("Bagaimana lingkar kepala diukur dan dinilai?",
         "Pakai pita ukur yang tidak melar, lingkarkan di bagian kepala yang paling lebar: di atas alis dan telinga, melewati "
         "tonjolan belakang kepala. Hasilnya dibandingkan dengan standar WHO menurut umur dan jenis kelamin lewat rumus, bukan "
         "machine learning. Z-Score −2 sampai +2 termasuk rentang normal. Di luar itu, ukur ulang lalu periksakan ke tenaga "
         "kesehatan."),
        ("Apa arti Hasil Perkembangan di halaman Milestone?",
         "Hasilnya merangkum checklist yang Parents isi. \"Sesuai usia\" berarti kemampuan usia ini sudah terlihat atau masih "
         "dalam rentang wajar. \"Perlu dipantau\" berarti ada yang belum terlihat, jadi coba kegiatannya dan isi lagi bulan "
         "depan. \"Disarankan konsultasi\" berarti ada yang sebaiknya dibicarakan dengan tenaga kesehatan. \"Belum lengkap\" "
         "berarti masih ada yang belum dicek. Ini bukan diagnosis, dan setiap anak berkembang dengan kecepatannya sendiri."),
        ("Jadwal imunisasinya mengikuti apa?",
         "Jadwalnya mengikuti program pemerintah, yaitu Kepmenkes HK.01.07/MENKES/1098/2024, dari lahir sampai usia "
         "18 bulan. Jadwal ini belum diperbarui dengan keputusan yang lebih baru, termasuk peralihan ke vaksin heksavalen "
         "(gabungan DPT-HB-Hib dan IPV). Jika jadwal dari tenaga kesehatan atau Buku KIA berbeda, ikuti jadwal tersebut."),
        ("Apa itu Wippy, dan apa batasannya?",
         "Wippy menjawab pertanyaan dengan mencari jawaban yang paling cocok dari daftar tanya jawab yang sudah disiapkan. "
         "Wippy bukan dokter dan bisa salah memahami pertanyaan. Jika ada tanda bahaya, seperti kejang, sesak napas, atau "
         "anak sangat lemas, segera ke fasilitas kesehatan tanpa menunggu jawaban Wippy."),
        ("Bisakah mencatat lebih dari satu anak?",
         f"Bisa, sampai {MAKS_ANAK} anak. Buka Profil lalu ketuk \"Tambah anak\". Setelah itu, pilih nama anak di Beranda atau "
         "Profil, dan semua halaman mengikuti anak yang dipilih. Catatan dan foto setiap anak terpisah."),
        ("Di mana data saya disimpan?", DATA_PUBLIK if publik else DATA_LOKAL),
        ("Apa yang perlu dilakukan jika hasilnya Pendek atau Sangat pendek?",
         "Tetap tenang, karena hasil ini bukan diagnosis. Cek lagi tanggal lahir dan cara mengukurnya, lalu periksakan anak "
         "ke posyandu atau puskesmas. Jika hasilnya Sangat pendek, sebaiknya segera ke puskesmas atau dokter anak."),
    ]
