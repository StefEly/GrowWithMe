"""Memproses foto profil anak sebelum disimpan: potong persegi, perkecil, dan buang metadata (termasuk lokasi GPS)."""

from io import BytesIO

from PIL import Image, ImageOps
from starlette.formparsers import MultiPartParser

SISI = 256  # piksel
MAKS_MB = 5
JENIS = ["jpg", "jpeg", "png", "webp"]
MAKS_PIKSEL = 50_000_000  # gambar kecil di disk bisa menjadi sangat besar di memori

# Starlette menaruh unggahan di atas 1 MB di file sementara. Dinaikkan supaya foto anak hanya ada di memori server.
MultiPartParser.spool_max_size = max(MultiPartParser.spool_max_size, (MAKS_MB + 1) * 1024 * 1024)


class FotoDitolak(ValueError):
    """File bukan foto yang bisa dipakai; pesannya untuk ditampilkan ke orang tua."""


def process_photo(isi):
    """JPEG persegi SISI x SISI tanpa metadata dari isi file JPG, PNG, atau WEBP."""
    if len(isi) > MAKS_MB * 1024 * 1024:
        raise FotoDitolak(f"Ukuran fotonya lebih dari {MAKS_MB} MB. Coba pilih foto yang lebih kecil, ya.")
    try:
        with Image.open(BytesIO(isi), formats=("JPEG", "PNG", "WEBP")) as gambar:
            if gambar.width * gambar.height > MAKS_PIKSEL:
                raise FotoDitolak("Resolusi fotonya terlalu besar. Coba pilih foto yang lebih kecil, ya.")
            gambar.draft("RGB", (SISI * 2, SISI * 2))  # JPEG besar dibaca dalam ukuran kecil supaya hemat memori
            persegi = ImageOps.fit(ImageOps.exif_transpose(gambar).convert("RGBA"), (SISI, SISI), Image.Resampling.LANCZOS)
        # Kanvas baru: tidak ada EXIF, komentar, atau profil dari file asal yang ikut tersimpan
        kanvas = Image.new("RGB", (SISI, SISI), "white")
        kanvas.paste(persegi, mask=persegi.getchannel("A"))
        hasil = BytesIO()
        kanvas.save(hasil, "JPEG", quality=88, optimize=True)
    except FotoDitolak:
        raise
    except Exception as e:  # file rusak bisa memunculkan banyak jenis error dari Pillow
        raise FotoDitolak("File ini tidak bisa dibaca sebagai foto. Coba pilih foto lain (JPG, PNG, atau WEBP), ya.") from e
    return hasil.getvalue()
