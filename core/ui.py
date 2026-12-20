"""Komponen tampilan dan format teks yang dipakai bersama oleh semua halaman."""

import base64
import calendar
import string
from contextlib import contextmanager
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

import streamlit as st

from core import storage
from growth_predictor import AGE_MAX_MONTH

MASKOT_DIR = Path(__file__).resolve().parent.parent / "assets" / "tippy"

# Ukuran maskot (px) untuk bingkai HP 430px
UKURAN_HEADER = 112  # diperkecil menjadi 92px di layar sempit, lihat style.css
UKURAN_KARTU = 84
UKURAN_ILUSTRASI = 160
UKURAN_THUMB = {"unggulan": 140, "baris": 78, "geser": 84}

# Status model -> (latar pastel, warna label)
STATUS_COLORS = {
    "Normal": ("#E3F0E3", "#2F6B45"),
    "Stunted": ("#FCE6CF", "#8F4A05"),
    "Severely Stunted": ("#F9DEDA", "#8F352D"),
    # Lingkar kepala (core/lingkar_kepala.py); di luar rentang tidak memakai merah
    "kepala_normal": ("#E3F0E3", "#2F6B45"),
    "kepala_luar": ("#FCE6CF", "#8F4A05"),
}

CATEGORY_COLORS = {
    "Pertumbuhan": "#E3F0E3",
    "Perkembangan": "#FBE3D3",
    "Imunisasi": "#E2ECF8",
    "Kesehatan": "#FBF1D6",
}

# SATU-SATUNYA pemetaan kategori artikel -> gambar kecil: (warna awal gradien, warna akhir, ikon, pose Wippy).
# Ikon dipakai jika posenya None atau artikelnya berlabel "Penting diketahui", karena maskot tidak boleh muncul di sana.
# Semuanya lokal, jadi tidak butuh internet. Jangan memakai merah: ini bacaan, bukan hasil anak.
ARTICLE_THUMBS = {
    "Pertumbuhan Anak": ("#E3F0E3", "#A9D0B0", "📏", "tippy_bermain"),
    "Nutrisi": ("#FCEBC8", "#F3CE8A", "🥣", "tippy_hati"),
    "Imunisasi": ("#E2ECF8", "#AECBEB", "💉", "wajah_senyum"),
    "Tahapan Perkembangan": ("#FBE3D3", "#F3BE9C", "🧩", "tippy_peluk_bayi"),
    "Kesehatan Anak": ("#DFF1F0", "#A3D3CF", "🩺", "tippy_tidur_bayi"),
    "Kapan harus segera ke fasilitas kesehatan": ("#E7E6F4", "#BDBBDD", "🏥", None),
    "Lainnya": ("#ECEAE4", "#CFCABD", "📖", "tippy_membaca"),
}
WARNA_PENTING = "#FBF1D6"

# Status dosis imunisasi -> (latar, warna teks, ikon, label). Status tidak boleh hanya dibedakan dengan warna.
DOSE_STYLE = {
    "Sudah diberikan": ("#E3F0E3", "#2F6B45", "✅", "Sudah diberikan"),
    "Jadwal bulan ini": ("#E2ECF8", "#2B5A8C", "🔔", "Jadwal bulan ini"),
    "Akan datang": ("#E2ECF8", "#2B5A8C", "📅", "Akan datang"),
    "Perlu tindak lanjut": ("#FCE6CF", "#8F4A05", "📌", "Perlu tindak lanjut"),
    "Belum tercatat": ("#ECEAE4", "#55605A", "📝", "Belum tercatat — cocokkan dengan Buku KIA"),
}

# Tingkat hasil perkembangan (core/perkembangan.py) -> (latar, warna teks, ikon, label, arti). Tidak memakai merah.
DEVELOPMENT_STYLE = {
    "sesuai": ("#E3F0E3", "#2F6B45", "✅", "Sesuai usia",
               "Kemampuan di checklist usia ini sudah terlihat, atau masih dalam rentang wajar."),
    "belum_lengkap": ("#ECEAE4", "#55605A", "📝", "Belum lengkap",
                      "Masih ada kemampuan yang belum dicek, jadi hasilnya belum bisa disimpulkan."),
    "pantau": ("#FBF1D6", "#6F5200", "👀", "Perlu dipantau",
               "Ada kemampuan usia ini yang belum terlihat. Coba kegiatan di bawah, lalu isi lagi bulan depan. "
               "Jika Parents khawatir, tidak perlu menunggu untuk bertanya."),
    "konsultasi": ("#FCE6CF", "#8F4A05", "🩺", "Disarankan konsultasi",
                   "Ada kemampuan yang sebaiknya dibicarakan dengan tenaga kesehatan di posyandu, puskesmas, atau dokter "
                   "anak. Parents bisa meminta skrining perkembangan. Ini belum tentu berarti ada masalah."),
}

_BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def _teks(s):
    return escape(s).replace("\n", "<br>")


@st.cache_data(show_spinner=False)
def _baca_png(path, mtime):
    """(isi base64, sisi terpendek dalam piksel). mtime membuat cache diperbarui jika file diganti."""
    isi = Path(path).read_bytes()
    if isi[:8] != b"\x89PNG\r\n\x1a\n" or len(isi) < 24:
        raise ValueError("bukan file PNG")
    sisi = min(int.from_bytes(isi[16:20], "big"), int.from_bytes(isi[20:24], "big"))
    return base64.b64encode(isi).decode(), sisi


def _gambar_tippy(nama):
    """(data URI, sisi terpendek), atau None jika gambar tidak ada atau tidak bisa dibaca."""
    path = MASKOT_DIR / f"{nama}.png"
    try:
        data, sisi = _baca_png(str(path), path.stat().st_mtime)
    except (OSError, ValueError):
        return None
    return f"data:image/png;base64,{data}", sisi


def tippy(nama, ukuran=UKURAN_HEADER):
    """HTML maskot dari assets/tippy/<nama>.png, selebar `ukuran` px; emoji 🐻 jika gambarnya tidak ada.

    Dipakai di dalam st.html(), misalnya st.html(tippy("tippy_membaca", 140)).
    Tidak pernah melebihi ukuran asli gambar, karena resolusinya rendah.
    """
    gambar = _gambar_tippy(nama)
    if gambar is None:
        return (
            f'<div class="gwm-maskot gwm-maskot-emoji" role="img" aria-label="Wippy si beruang" '
            f'style="width:{ukuran}px;height:{ukuran}px;font-size:{ukuran * 0.55:.0f}px">🐻</div>'
        )
    src, sisi = gambar
    ukuran = min(ukuran, sisi)
    return (
        f'<img class="gwm-maskot" style="width:{ukuran}px;height:{ukuran}px" src="{src}" alt="Wippy si beruang">'
    )


def avatar(nama):
    """Avatar st.chat_message dari assets/tippy/, atau ikon netral jika nama=None. Emoji 🐻 jika gambar tidak ada."""
    if nama is None:
        return ":material/info:"
    gambar = _gambar_tippy(nama)
    return gambar[0] if gambar else "🐻"


def tippy_icon(key, nama):
    """Ganti ikon emoji tombol ber-key `key` dengan Wippy (st.button tidak menerima gambar sebagai ikon).

    Jika gambarnya tidak ada, emoji asli tombol tetap tampil.
    """
    gambar = _gambar_tippy(nama)
    if gambar is not None:
        st.html(
            f'<style>.st-key-{key} [data-testid="stIconEmoji"] {{ font-size: 0 !important; '
            f'background-image: url("{gambar[0]}"); background-size: 44px; '
            f'background-position: center; background-repeat: no-repeat; }}</style>'
        )


def page_header(title, subtitle, maskot):
    """Judul halaman dengan maskot Wippy di kanan. maskot: nama file di assets/tippy/ tanpa .png."""
    st.html(
        f'<div class="gwm-header"><div><h1>{escape(title)}</h1><p>{_teks(subtitle)}</p></div>'
        f'{tippy(maskot, UKURAN_HEADER)}</div>'
    )


def empty_card(title, body):
    """Kartu keadaan kosong: ilustrasi Wippy di tengah, judul, dan penjelasan."""
    st.html(
        f'<div class="gwm-card gwm-empty">{tippy("tippy_tidur_bayi", UKURAN_ILUSTRASI)}'
        f'<div class="gwm-card-title">{escape(title)}</div>'
        f'<div class="gwm-card-body">{_teks(body)}</div></div>'
    )


def icon_card(icon, title, body, color=CATEGORY_COLORS["Pertumbuhan"], gambar="", sumber=()):
    """Kartu putih dengan ikon di lingkaran pastel, judul, dan deskripsi.

    gambar: HTML photo_html() pengganti ikon; sumber: [(nama, url)].
    """
    ikon = gambar or f'<div class="gwm-icon" style="background:{escape(color, quote=True)}">{escape(icon)}</div>'
    st.html(
        f'<div class="gwm-card gwm-icon-card">{ikon}'
        f'<div><div class="gwm-card-title">{escape(title)}</div>'
        f'<div class="gwm-card-body">{_teks(body)}</div>'
        + "".join(f'<div class="gwm-kecil">{source_links(nama, url)}</div>' for nama, url in sumber)
        + "</div></div>"
    )


def _foto_uri(isi):
    return f"data:image/jpeg;base64,{base64.b64encode(isi).decode()}"


def photo_html(isi, nama):
    """Foto profil bulat seukuran ikon kartu, atau "" jika isi=None. isi: JPEG dari storage.get_photo()."""
    return f'<img class="gwm-icon gwm-foto" src="{_foto_uri(isi)}" alt="{escape(f"Foto {nama}", quote=True)}">' if isi else ""


def child_label(anak, hari_ini):
    """"Nama · umur" untuk pilihan anak. Label pilihan dibaca sebagai Markdown, jadi tanda bacanya dinetralkan."""
    nama = anak["nama"] if len(anak["nama"]) <= 16 else anak["nama"][:15].rstrip() + "…"
    nama = "".join("\\" + c if c in string.punctuation else c for c in nama)
    lahir = anak["tanggal_lahir"]
    return f"{nama} · {format_age(lahir, hari_ini) if lahir <= hari_ini else 'cek tanggal lahir'}"


def child_picker():
    """Pilihan anak aktif (sekali ketuk), hanya tampil jika anaknya lebih dari satu."""
    anak = {a["id"]: a for a in storage.get_children()}
    if len(anak) < 2:
        return
    st.session_state["pilih_anak"] = storage.active_id()
    st.pills(
        "Pilih anak", list(anak), key="pilih_anak", required=True, width="stretch", wrap=False,
        format_func=lambda i: child_label(anak[i], date.today()),
        on_change=lambda: storage.set_active(st.session_state["pilih_anak"]),
    )
    # Foto atau emoji di depan nama, lewat CSS karena label pilihan hanya menerima teks
    gaya = ""
    for i, id_anak in enumerate(anak, 1):
        foto = storage.get_photo(id_anak)
        isi = f'content: ""; background-image: url("{_foto_uri(foto)}")' if foto else 'content: "👶"'
        gaya += f'.st-key-pilih_anak button:nth-of-type({i}) p::before {{ {isi}; }} '
    st.html(f"<style>{gaya}</style>")


def category_chips(kategori):
    """Chip pastel yang bisa ditekan. Mengembalikan nama yang baru ditekan, atau None. Warnanya ada di style.css."""
    dipilih = None
    with st.container(key="chip_kategori", horizontal=True, wrap=False, gap=None):
        for k in kategori:
            if st.button(k, key=f"chipkat_{k.lower()}"):
                dipilih = k
    return dipilih


def status_card(status, label, bagian, meta, catatan=""):
    """Kartu hasil berlatar pastel sesuai status model, dengan label besar.

    bagian: [(subjudul, teks)]; catatan: teks kecil di bawah (standar yang dipakai dan disclaimer).

    Maskot hanya untuk status Normal; status lain sengaja tanpa maskot supaya tidak terkesan bercanda.
    """
    maskot = tippy("wajah_berbinar", UKURAN_KARTU) if status == "Normal" else ""
    latar, warna = STATUS_COLORS[status]
    st.html(
        f'<div class="gwm-card gwm-status" style="background:{latar}">'
        f'<div class="gwm-status-head"><div><div class="gwm-status-meta">{_teks(meta)}</div>'
        f'<div class="gwm-status-label" style="color:{warna}">{escape(label)}</div></div>{maskot}</div>'
        + "".join(f'<div class="gwm-card-body"><b>{escape(j)}</b><br>{_teks(t)}</div>' for j, t in bagian)
        + (f'<div class="gwm-kecil">{_teks(catatan)}</div>' if catatan else "")
        + "</div>"
    )


def emergency_card(body, tanda=(), sumber=()):
    """Kartu pesan darurat: merah dan TANPA maskot. tanda: yang terdeteksi; sumber: [(nama, url)]."""
    rincian = ""
    if tanda:
        rincian = (f'<div class="gwm-balon-daftar gwm-card-body"><b>Tanda yang terdeteksi</b>'
                   f'<ul>{"".join(f"<li>{escape(t)}</li>" for t in tanda)}</ul></div>')
    rincian += "".join(f'<div class="gwm-kecil">{source_links(nama, url)}</div>' for nama, url in sumber)
    st.html(
        f'<div class="gwm-card gwm-gawat" role="alert"><div class="gwm-card-title">⚠️ Perlu pertolongan segera</div>'
        f'<div class="gwm-card-body">{_teks(body)}</div>{rincian}'
        f'<div class="gwm-kecil">Pesan ini bukan diagnosis.</div></div>'
    )


def chat_text(teks):
    """Teks balon chat. Di-escape, jadi tulisan pengguna tidak diproses sebagai HTML atau Markdown."""
    st.html(f'<div class="gwm-balon">{_teks(teks)}</div>')


def chat_details(daftar=(), catatan="", sumber=(), ajakan=""):
    """Bagian bawah balon Wippy. daftar: [(judul, [isi])]; sumber: [(nama, url)]."""
    bagian = [
        f'<div class="gwm-balon-daftar"><b>{escape(judul)}</b><ul>{"".join(f"<li>{escape(i)}</li>" for i in isi)}</ul></div>'
        for judul, isi in daftar
    ]
    if catatan:
        bagian.append(f'<div class="gwm-kecil">{_teks(catatan)}</div>')
    bagian += [f'<div class="gwm-kecil">{source_links(nama, url)}</div>' for nama, url in sumber]
    if ajakan:
        bagian.append(f'<div class="gwm-balon gwm-ajakan">{_teks(ajakan)}</div>')
    if bagian:
        st.html("".join(bagian))


def _bagian_artikel(bagian):
    """Bagian artikel: [(subjudul atau "", teks atau daftar teks)]."""
    return "".join(
        (f"<h3>{escape(label)}</h3>" if label else "")
        + (f"<p>{_teks(teks)}</p>" if isinstance(teks, str) else _daftar(teks))
        for label, teks in bagian
    )


def article_body(judul, bagian, sumber, chip=(), meta="", pembuka=""):
    """Isi artikel di dalam pop up: netral, tanpa maskot dan tanpa merah.

    judul="" jika judulnya sudah tampil di atasnya; chip: [(teks, warna latar)]; pembuka: kalimat pertama yang ditonjolkan; sumber: [(nama, url)].
    """
    kepala = "".join(f'<span class="gwm-chip" style="background:{w}">{escape(t)}</span>' for t, w in chip)
    st.html(
        '<div class="gwm-artikel">'
        + (f'<div class="gwm-chips">{kepala}</div>' if kepala else "")
        + (f"<h2>{escape(judul)}</h2>" if judul else "")
        + (f'<div class="gwm-kecil">{escape(meta)}</div>' if meta else "")
        + (f'<p class="gwm-pembuka">{_teks(pembuka)}</p>' if pembuka else "")
        + _bagian_artikel(bagian)
        + '<div class="gwm-artikel-sumber">'
        + "".join(f'<div class="gwm-kecil">{source_links(nama, url)}</div>' for nama, url in dict.fromkeys(sumber))
        + "</div></div>"
    )


article_dialog = st.dialog("Bacaan")(article_body)


def _chip_artikel(a):
    chip = [(a["kategori"], ARTICLE_THUMBS[a["kategori"]][0])]
    return [*chip, ("Penting diketahui", WARNA_PENTING)] if a["penting"] else chip


def open_article(a):
    """Buka satu artikel dari load_articles() sebagai pop up."""
    sisa = a["isi"].strip()[len(a["deskripsi"]):].strip()
    article_dialog(
        a["judul"], ([("", sisa)] if sisa else []) + a["bagian"], [(a["sumber"], a["url"])],
        _chip_artikel(a), f"{a['usia_teks']} · {a['menit']} menit baca", a["deskripsi"],
    )


def article_thumb(a, gaya="baris"):
    """HTML gambar kecil artikel: pose Wippy di atas gradien kategori; ikon saja untuk bacaan tanda bahaya."""
    awal, akhir, ikon, pose = ARTICLE_THUMBS[a["kategori"]]
    isi = tippy(pose, UKURAN_THUMB[gaya]) if pose and not a["penting"] else ikon
    return (f'<div class="gwm-thumb" aria-hidden="true" '
            f'style="background:linear-gradient(135deg,{awal},{akhir})">{isi}</div>')


def article_card(a, gaya="baris"):
    """Kartu artikel yang seluruh permukaannya bisa diklik. gaya: "unggulan", "baris", atau "geser".

    Semua artikel bergaya netral, termasuk tanda bahaya (hanya ditambah chip "Penting diketahui").
    """
    chip = "".join(f'<span class="gwm-chip" style="background:{w}">{escape(t)}</span>' for t, w in _chip_artikel(a))
    with st.container(key=f"hub_{gaya}_{a['id']}"):
        st.html(
            f'<div class="gwm-berita gwm-berita-{gaya}">{article_thumb(a, gaya)}'
            f'<div class="gwm-berita-isi"><div class="gwm-chips">{chip}</div>'
            f'<div class="gwm-berita-judul">{escape(a["judul"])}</div>'
            f'<div class="gwm-berita-ringkas">{escape(a["ringkas"])}</div>'
            f'<div class="gwm-kecil">{a["menit"]} menit baca</div></div></div>'
        )
        # Tombol transparan yang menutupi kartu (lihat style.css); labelnya dibaca pembaca layar
        if st.button(f"Baca: {a['judul']}", key=f"baca_{a['id']}"):
            open_article(a)


def notice_card(key, ikon, judul, teks="", tombol="Baca selengkapnya", daftar=(), chip=(), sumber="", merah=False,
                gambar="", status=""):
    """Kartu ringkas dengan satu tombol (tombol=None: tanpa tombol). Mengembalikan True saat tombolnya ditekan.

    merah: hanya untuk hasil pertumbuhan Pendek/Sangat pendek, bukan untuk artikel, imunisasi, atau milestone.
    gambar: HTML article_thumb() sebagai pengganti ikon, hanya untuk kartu bacaan.
    status: keadaan anak yang memunculkan kartu ini, ditulis di baris terpisah dari isi materinya.
    daftar: poin pendek; chip: baris pendek seperti nama dosis; sumber: nama sumber tanpa tautan.
    """
    isi = ""
    if daftar:
        isi += f'<div class="gwm-balon-daftar">{_daftar(daftar)}</div>'
    if chip:
        label = "".join(f'<span class="gwm-chip">{escape(c)}</span>' for c in chip)
        isi += f'<div class="gwm-chips gwm-notis-chip">{label}</div>'
    if teks:
        isi += f'<div class="gwm-card-body">{_teks(teks)}</div>'
    if sumber:
        isi += f'<div class="gwm-kecil">Sumber: {escape(sumber)}</div>'
    if status:
        isi += f'<div class="gwm-notis-status"><b>Catatan si kecil:</b> {escape(status)}</div>'
    with st.container(key=f"notis_{'merah_' if merah else ''}{key}"):
        st.html(
            f'<div class="gwm-notis">{gambar or f'<div class="gwm-icon" aria-hidden="true">{escape(ikon)}</div>'}'
            f'<div class="gwm-notis-isi"><div class="gwm-card-title">{escape(judul)}</div>{isi}</div></div>'
        )
        return bool(tombol) and st.button(tombol, key=f"buka_{key}", width="stretch")


def history_header():
    """Baris judul tabel riwayat; kolomnya sama dengan history_row()."""
    with st.container(key="riwayat_kepala"):
        st.html('<div class="gwm-baris"><span>Tanggal</span><span>Tinggi (cm)</span><span>Berat (kg)</span><span>Kepala (cm)</span><span>Status tinggi</span></div>')


def history_row(id_baris, sel):
    """Satu baris riwayat dengan tombol hapus. Mengembalikan True saat tombol hapus ditekan."""
    with st.container(key=f"riwayat_baris_{id_baris}", horizontal=True, wrap=False, vertical_alignment="center", gap=None):
        st.html(f'<div class="gwm-baris">{"".join(f"<span>{_teks(s)}</span>" for s in sel)}</div>')
        return st.button("🗑️", key=f"hapus_{id_baris}", help="Hapus pengukuran ini")


TERSIMPAN = "Tersimpan ✓"
TOAST_TUNDA = "gwm_toast_tunda"


def toast_saved():
    """Konfirmasi singkat setelah data disimpan."""
    st.toast(TERSIMPAN)


def toast_later(pesan=TERSIMPAN):
    """Toast untuk run berikutnya, karena toast sebelum st.rerun() bisa tidak sempat terlihat."""
    st.session_state[TOAST_TUNDA] = pesan


def show_pending_toast():
    if pesan := st.session_state.pop(TOAST_TUNDA, None):
        st.toast(pesan, duration="short" if pesan == TERSIMPAN else "long")


GAGAL_SIMPAN = "Data belum tersimpan karena filenya sedang tidak bisa ditulis. Coba lagi sebentar lagi, ya."


@contextmanager
def saving(tunda=False):
    """Bungkus penyimpanan data: toast "Tersimpan ✓" jika berhasil, pesan ramah jika file tidak bisa ditulis.

    tunda: pemanggil akan menjalankan st.rerun(), jadi toast-nya ditampilkan pada run berikutnya.
    Jika anak yang sedang dibuka sudah dihapus dari tab lain, halaman digambar ulang dengan anak yang tersisa.
    """
    try:
        yield
    except storage.AnakTidakAda as e:
        toast_later(str(e))
        st.rerun()
    except OSError:
        st.toast(GAGAL_SIMPAN, icon="⚠️", duration="long")
    else:
        (toast_later if tunda else toast_saved)()


def page_transition(nama):
    """Animasi masuk isi halaman. Nama animasinya berbeda per halaman, supaya browser mengulangnya setiap pindah halaman."""
    kode = "".join(c for c in nama.lower() if c.isalnum())
    st.html(
        f"<style>@keyframes gwm-halaman-{kode} {{ from {{ opacity: 0; transform: translateY(10px); }} }} "
        f":root {{ --animasi-halaman: gwm-halaman-{kode}; }}</style>"
    )


# Tab yang baru dipilih digeser ke tengah barisnya. Dipasang sekali per pemuatan browser; tanpa ini tab tetap berfungsi.
GESER_TAB = """<script>
if (!window.gwmGeserTab) {
  window.gwmGeserTab = true;
  document.addEventListener("click", (e) => {
    const tab = e.target.closest('[data-testid="stButtonGroup"] button[data-variant="pills"]');
    if (!tab) return;
    const halus = !matchMedia("(prefers-reduced-motion: reduce)").matches;
    tab.scrollIntoView({ behavior: halus ? "smooth" : "auto", inline: "center", block: "nearest" });
  });
}
</script>"""

PEMBUAT = "Made with care by Emerentiana Sundrawan, Stefanie Elysia, and Celine Johana Anggita."


def footer():
    """Catatan kecil di bawah setiap halaman. Baris "Versi demo" hanya dalam mode publik."""
    demo = "<div>Versi demo · data hanya tersimpan di tab ini</div>" if storage.public_mode() else ""
    with st.container(key="footer"):
        st.html(f'<footer class="gwm-footer"><div>{escape(PEMBUAT)}</div>{demo}</footer>{GESER_TAB}',
                unsafe_allow_javascript=True)  # isinya teks tetap, tanpa masukan pengguna


def faq_list(isi):
    """Daftar tanya jawab yang bisa dibuka-tutup. isi: [(pertanyaan, jawaban)]."""
    st.header("Pertanyaan yang Sering Diajukan")
    with st.container(key="faq", gap="small"):
        for tanya, jawab in isi:
            with st.expander(tanya):
                st.html(f'<div class="gwm-faq">{_teks(jawab)}</div>')


def error_card():
    """Pengganti halaman yang gagal dimuat. Rincian teknisnya hanya dicatat di terminal."""
    st.html(
        '<div class="gwm-card gwm-galat" role="alert"><div class="gwm-card-title">Halaman ini belum bisa ditampilkan</div>'
        '<div class="gwm-card-body">Ada kendala saat memuat data. Coba muat ulang, atau buka halaman lain lewat menu '
        'di bawah. Data si kecil yang sudah tersimpan tidak diubah.</div></div>'
    )
    st.button("Muat ulang", type="primary", width="stretch", key="muat_ulang")


def back_link(page):
    """Tautan "← Kembali" ke Beranda, di atas judul setiap halaman selain Beranda."""
    with st.container(key="kembali"):
        st.page_link(page, label="Kembali", icon=":material/arrow_back:")


def bottom_nav(pages, current):
    """Navigasi tetap di bawah layar. pages: daftar st.Page."""
    with st.container(key="bottom_nav", horizontal=True, gap=None):
        for i, page in enumerate(pages):
            aktif = "_aktif" if page.title == current.title else ""
            with st.container(key=f"nav_{i}{aktif}"):
                st.page_link(page, width="stretch")


def card(title, body, badge=None, badge_color=None):
    """Kartu putih. Semua teks di-escape; baris baru pada body dipertahankan."""
    badge_html = ""
    if badge:
        warna = escape(badge_color or "#6B9E78", quote=True)
        badge_html = f'<span class="gwm-card-badge" style="background:{warna}">{escape(badge)}</span>'
    st.html(
        f'<div class="gwm-card"><div class="gwm-card-head">'
        f'<span class="gwm-card-title">{escape(title)}</span>{badge_html}</div>'
        f'<div class="gwm-card-body">{_teks(body)}</div></div>'
    )


SITUS_SERING_GANGGUAN = ("jdih.kemkes.go.id", "regulasi.bkpk.kemkes.go.id")
PETUNJUK_TAUTAN = (
    "Jika tautan tidak bisa dibuka, situs pemerintah mungkin sedang gangguan. Cari nomor dokumen ini di jdih.kemkes.go.id."
)


def source_links(sumber, url):
    """HTML 'Sumber: ...' dengan tautan. url boleh berisi beberapa alamat yang dipisah ' ; '.

    Jika ada tautan ke situs hukum Kemenkes, di bawahnya ditambahkan petunjuk saat situs itu tidak bisa dibuka.
    """
    alamat = [u.strip() for u in url.split(";") if u.strip().startswith(("https://", "http://"))]
    tautan = " · ".join(
        f'<a href="{escape(u, quote=True)}" target="_blank" rel="noopener noreferrer">'
        f'Buka sumber{f" {i}" if len(alamat) > 1 else ""}</a>'
        for i, u in enumerate(alamat, 1)
    )
    petunjuk = PETUNJUK_TAUTAN if any(urlsplit(u).hostname in SITUS_SERING_GANGGUAN for u in alamat) else ""
    return (f"Sumber: {escape(sumber)}" + (f"<br>{tautan}" if tautan else "")
            + (f'<br><span class="gwm-petunjuk">{petunjuk}</span>' if petunjuk else ""))


def progress_bar(nilai, total, label):
    """HTML batang progres; label dibaca oleh pembaca layar."""
    persen = 100 * nilai / total if total else 0
    return (f'<div class="gwm-progres" role="img" aria-label="{escape(label, quote=True)}">'
            f'<div style="width:{persen:.1f}%"></div></div>')


def _daftar(isi):
    return f'<ul>{"".join(f"<li>{escape(t)}</li>" for t in isi)}</ul>' if isi else ""


def dose_summary(sudah, total, kapan, dosis, tindak_lanjut):
    """Kartu ringkasan imunisasi. kapan, dosis: waktu dan nama dosis berikutnya; tindak_lanjut: jumlah dosis."""
    judul = f"{sudah} dari {total} dosis sudah diberikan"
    latar, warna, ikon, _ = DOSE_STYLE["Perlu tindak lanjut"]
    gaya = f' style="background:{latar};color:{warna}"' if tindak_lanjut else ""
    st.html(
        f'<div class="gwm-card"><div class="gwm-card-title">💉 {judul}</div>{progress_bar(sudah, total, judul)}'
        f'<div class="gwm-card-body gwm-balon-daftar"><b>Dosis berikutnya</b><br>{escape(kapan)}{_daftar(dosis)}</div>'
        f'<div class="gwm-ringkasan-baris"{gaya}>{ikon} <b>{tindak_lanjut}</b> dosis perlu tindak lanjut</div></div>'
    )


def dose_card(nama, status, rincian, tindakan):
    """Isi kartu satu dosis. rincian: daftar (label, isi); tindakan: langkah selanjutnya."""
    latar, warna, ikon, label = DOSE_STYLE[status]
    baris = "".join(f"<div><span>{escape(k)}</span><b>{escape(v)}</b></div>" for k, v in rincian)
    st.html(
        f'<div class="gwm-dosis"><div class="gwm-dosis-nama">{escape(nama)}</div>'
        f'<span class="gwm-chip" style="background:{latar};color:{warna}">{ikon} {escape(label)}</span>'
        f'<div class="gwm-rincian">{baris}</div>'
        f'<div class="gwm-kecil"><b>Selanjutnya:</b> {escape(tindakan)}</div></div>'
    )


def dose_info(d, deskripsi=None):
    """Info vaksin di dalam expander. d: baris jadwal; deskripsi: (teks, sumber) atau None."""
    tambahan = ""
    if deskripsi:
        teks, sumber = deskripsi
        tambahan = f'<div class="gwm-card-body">{_teks(teks)}</div>'
        if sumber:
            tambahan += f'<div class="gwm-kecil">Sumber: {escape(sumber)}</div>'
    st.html(
        f'{tambahan}<div class="gwm-kecil">Jadwal: {escape(d["usia_pemberian"])} · Cara pemberian: {escape(d["cara"])}'
        f'<br>{source_links(d["sumber"], d["url"])}</div>'
    )


def text_card(judul, bagian, sumber=()):
    """Kartu teks tanpa maskot. bagian: [(label atau "", teks atau daftar teks)]; sumber: [(nama, url)]."""
    isi = ""
    for label, teks in bagian:
        kepala = f"<b>{escape(label)}</b><br>" if label else ""
        teks = _teks(teks) if isinstance(teks, str) else _daftar(teks)
        isi += f'<div class="gwm-card-body gwm-balon-daftar">{kepala}{teks}</div>'
    isi += "".join(f'<div class="gwm-kecil">{source_links(nama, url)}</div>' for nama, url in sumber)
    st.html(f'<div class="gwm-card gwm-risiko"><div class="gwm-card-title">{escape(judul)}</div>{isi}</div>')


def child_dashboard(nama, umur, baris, foto=None):
    """Kartu anak di Beranda. foto: isi JPEG atau None; baris: [(ikon, warna ikon, judul, isi, keterangan)]."""
    isi = "".join(
        f'<div class="gwm-dasbor-baris"><div class="gwm-icon" aria-hidden="true" style="background:{warna}">{ikon}</div>'
        f'<div><div class="gwm-kecil">{escape(judul)}</div><b>{escape(teks)}</b>'
        + (f'<div class="gwm-kecil">{escape(ket)}</div>' if ket else "") + "</div></div>"
        for ikon, warna, judul, teks, ket in baris
    )
    st.html(
        f'<div class="gwm-card gwm-dasbor"><div class="gwm-dasbor-kepala">{photo_html(foto, nama)}'
        f'<div><div class="gwm-dasbor-nama">Halo, {escape(nama)}! 👋</div>'
        f'<div class="gwm-card-body">Umur hari ini: <b>{escape(umur)}</b></div></div></div>{isi}</div>'
    )


def milestone_summary(judul, progres):
    """Kartu progres per domain. progres: hasil milestone_progress() di core/konten.py."""
    baris = ""
    for nama, terlihat, belum, total in progres:
        teks = f"{terlihat} dari {total} sudah terlihat"
        sisa = [f"{n} {k}" for n, k in ((belum, "belum terlihat"), (total - terlihat - belum, "belum diisi")) if n]
        baris += (
            f'<div class="gwm-domain"><b>{escape(nama)}</b><span>{teks}</span>'
            f'{progress_bar(terlihat, total, f"{nama}: {teks}")}<div class="gwm-kecil">{" · ".join(sisa)}</div></div>'
        )
    st.html(f'<div class="gwm-card"><div class="gwm-card-title">{escape(judul)}</div>{baris}</div>')


def _chip_hasil(tingkat):
    latar, warna, ikon, label, _ = DEVELOPMENT_STYLE[tingkat]
    return f'<span class="gwm-chip" style="background:{latar};color:{warna}">{ikon} {label}</span>'


def development_card(teks, tingkat):
    """Kartu ringkas di Beranda. Mengembalikan True saat tombolnya ditekan. Tanpa maskot."""
    with st.container(key="hasil_beranda"):
        st.html(
            f'<div class="gwm-hasil"><div class="gwm-card-title">Hasil Perkembangan</div>{_chip_hasil(tingkat)}'
            f'<div class="gwm-card-body">{escape(teks)}</div></div>'
        )
        return st.button("Lihat hasil", key="buka_hasil", width="stretch")


def development_summary(tingkat, meta):
    """Kartu kesimpulan keseluruhan. Maskot hanya untuk "Sesuai usia"."""
    latar, warna, ikon, label, arti = DEVELOPMENT_STYLE[tingkat]
    maskot = tippy("wajah_berbinar", UKURAN_KARTU) if tingkat == "sesuai" else ""
    st.html(
        f'<div class="gwm-card gwm-hasil-utama" style="background:{latar}"><div class="gwm-status-head"><div>'
        f'<div class="gwm-status-meta">{_teks(meta)}</div>'
        f'<div class="gwm-hasil-label" style="color:{warna}">{ikon} {label}</div></div>{maskot}</div>'
        f'<div class="gwm-card-body">{arti}</div></div>'
    )


def development_domain(d, kegiatan):
    """Kartu hasil satu domain. d: isi evaluate()["domain"]; kegiatan: daftar teks, ditampilkan jika ada yang belum terlihat."""
    def butir(isi, rincian):
        return _daftar([f"{b['teks']} ({rincian(b)})" if rincian(b) else b["teks"] for b in isi])

    batas = lambda b: f"masih dalam rentang WHO sampai {format_number(b['batas'])} bulan"
    isi = "".join(
        f'<div class="gwm-card-body gwm-balon-daftar"><b>{judul}</b>{daftar}</div>'
        for judul, daftar in (
            ("Bicarakan dengan tenaga kesehatan", butir(d["konsultasi"], lambda b: b["alasan"])),
            ("Pantau dan latih", butir(d["pantau"], lambda b: "")),
            ("Belum terlihat, masih wajar", butir(d["wajar"], batas)),
            ("Kegiatan yang bisa dicoba", _daftar(kegiatan) if d["konsultasi"] or d["pantau"] or d["wajar"] else ""),
        ) if daftar
    )
    st.html(
        f'<div class="gwm-card gwm-hasil-domain"><div class="gwm-card-head"><span class="gwm-card-title">{escape(d["nama"])}</span>'
        f'{_chip_hasil(d["tingkat"])}</div><div class="gwm-kecil">{d["terlihat"]} terlihat · {d["belum"]} belum terlihat · '
        f'{d["belum_dicek"]} belum dicek</div>{isi}</div>'
    )


def development_history(perubahan):
    """Urutan hasil antar check-in. perubahan: [(tanggal, tingkat)] dari yang paling lama."""
    baris = "".join(
        f'<div class="gwm-hasil-riwayat"><span>{format_date(t)}</span>{_chip_hasil(tingkat)}</div>' for t, tingkat in perubahan
    )
    st.html(f'<div class="gwm-card"><div class="gwm-card-title">Perubahan hasil</div>{baris}</div>')


def milestone_help(bagian, konsultasi=False):
    """Kotak kecil di bawah butir yang belum terlihat. bagian: [(label, teks atau daftar)]; konsultasi: nada terracotta."""
    isi = "".join(
        f'<div><b>{escape(label)}:</b> {escape(teks)}</div>' if isinstance(teks, str)
        else f'<div class="gwm-balon-daftar"><b>{escape(label)}</b>{_daftar(teks)}</div>'
        for label, teks in bagian
    )
    st.html(f'<div class="gwm-bantu{" gwm-bantu-konsultasi" if konsultasi else ""}">{isi}</div>')


def risk_card(r):
    """Kartu materi risk_awareness.csv. Tingkat "gawat" bergaya peringatan; semuanya tanpa maskot."""
    gawat = r["tingkat_urgensi"] == "gawat"
    bagian = "".join(
        f'<div class="gwm-card-body"><b>{label}</b><br>{_teks(r[kolom])}</div>'
        for label, kolom in (
            ("Langkah selanjutnya", "langkah_selanjutnya"),
            ("Kapan ke tenaga kesehatan", "kapan_ke_tenaga_kesehatan"),
        ) if r[kolom]
    )
    st.html(
        f'<div class="gwm-card gwm-risiko{" gwm-gawat" if gawat else ""}">'
        f'<div class="gwm-card-title">{"⚠️ " if gawat else ""}{escape(r["judul"])}</div>'
        f'<div class="gwm-card-body">{_teks(r["penjelasan_risiko"])}</div>{bagian}'
        f'<div class="gwm-kecil">{source_links(r["sumber"], r["url"])}</div></div>'
    )


def usable_profile():
    """Profil aktif, atau None jika belum ada atau tanggal lahirnya di masa depan."""
    profil = storage.get_profile()
    return profil if profil and profil["tanggal_lahir"] <= date.today() else None


def require_profile(sebelum_berhenti=None):
    """Profil aktif. Jika belum bisa dipakai, arahkan pengguna ke halaman Profil dan hentikan halaman ini.

    sebelum_berhenti: fungsi untuk menampilkan isi yang tidak butuh profil, di bawah ajakan mengisi profil.
    """
    profil = usable_profile()
    if profil is None:
        if storage.get_profile():
            empty_card("Cek tanggal lahirnya, yuk!", "Tanggal lahir di profil ada di masa depan, jadi umurnya belum bisa dihitung.")
            label = "Perbaiki profil anak"
        else:
            empty_card("Kenalan dulu, yuk!", "Isi profil anak terlebih dahulu supaya hasilnya sesuai dengan usianya.")
            label = "Isi profil anak"
        if st.button(label, type="primary", width="stretch"):
            st.switch_page("pages/profil.py")
        if sebelum_berhenti:
            sebelum_berhenti()
        st.stop()
    return profil


def is_over_age(lahir, pada=None):
    """True jika umur anak sudah lewat 60 bulan (mulai genap 61 bulan), di luar cakupan aplikasi."""
    return age_parts(lahir, pada or date.today())[0] > AGE_MAX_MONTH


def age_limit_info(profil, tambahan=""):
    """Info ramah jika umur anak di luar 0–60 bulan. Mengembalikan True jika info ditampilkan."""
    if not is_over_age(profil["tanggal_lahir"]):
        return False
    # Nama anak tidak disebut, karena st.info memproses Markdown
    st.info(
        f"Umur si kecil sekarang {format_age(profil['tanggal_lahir'], date.today())}. GrowWithMe! saat ini baru "
        f"mendukung anak usia 0–{AGE_MAX_MONTH} bulan (0–5 tahun). {tambahan}".strip(), icon="🌱",
    )
    return True


def date_at_age(lahir, bulan):
    """Tanggal saat anak genap berumur `bulan` bulan (akhir bulan jika tanggalnya tidak ada)."""
    tahun, indeks = divmod(lahir.month - 1 + bulan, 12)
    tahun += lahir.year
    return date(tahun, indeks + 1, min(lahir.day, calendar.monthrange(tahun, indeks + 1)[1]))


def age_parts(lahir, pada):
    """Umur kalender sebagai (bulan penuh, sisa hari)."""
    bulan = (pada.year - lahir.year) * 12 + pada.month - lahir.month
    if pada.day < lahir.day:
        bulan -= 1
    return bulan, (pada - date_at_age(lahir, bulan)).days


def format_age(lahir, pada):
    """'12 hari', '5 bulan 3 hari', atau '1 tahun 3 bulan' (hari tidak ditulis mulai umur 1 tahun)."""
    bulan, hari = age_parts(lahir, pada)
    tahun, sisa = divmod(bulan, 12)
    bagian = [(tahun, "tahun"), (sisa, "bulan")] + ([(hari, "hari")] if tahun == 0 else [])
    return " ".join(f"{n} {satuan}" for n, satuan in bagian if n) or "0 hari"


def format_date(d):
    return f"{d.day} {_BULAN[d.month - 1]} {d.year}"


def format_number(x, desimal=1):
    """Format angka Indonesia: koma desimal dan tanda minus yang jelas."""
    return f"{x:.{desimal}f}".replace(".", ",").replace("-", "−")
