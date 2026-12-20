"""Grafik tinggi dan lingkar kepala menurut umur: kurva WHO dan riwayat pengukuran anak."""

import altair as alt
import pandas as pd

# (z, label di ujung garis, warna, pola garis)
GARIS_WHO = [
    (2, "+2", "#7C8A80", [5, 4]),
    (0, "0 (median)", "#1F7A45", [1, 0]),
    (-2, "−2", "#CF8300", [1, 0]),
    (-3, "−3", "#B03A3A", [1, 0]),
]
GARIS_KEPALA = [
    (2, "+2", "#CF8300", [1, 0]),
    (0, "0 (median)", "#1F7A45", [1, 0]),
    (-2, "−2", "#CF8300", [1, 0]),
]


def who_curves(lms_tables, jenis_kelamin, umur_maks):
    """Kurva WHO dari tabel LMS: tinggi = M × (1 + z × S), karena L = 1 untuk tinggi menurut umur.

    Panjang badan (berbaring) dipakai untuk < 24 bulan dan tinggi badan (berdiri) untuk >= 24 bulan.
    Titik panjang badan bulan ke-24 hanya menjadi ujung garis. Kedua bagian tidak disambung karena
    standar WHO memang bergeser 0,7 cm di umur itu.
    """
    sex = "girls" if jenis_kelamin == "perempuan" else "boys"
    rows = []
    for ukuran, awal, akhir in [("length", 0, 24), ("height", 24, 60)]:
        if awal >= umur_maks:
            continue
        t = lms_tables[(sex, ukuran)]
        for bulan, m, s in zip(t["Month"], t["M"], t["S"]):
            if awal <= bulan <= min(akhir, umur_maks):
                for z, label, _, _ in GARIS_WHO:
                    rows.append({"umur": bulan, "ukuran": ukuran, "z": z, "garis": label,
                                 "tinggi": m * (1 + z * s),
                                 "umur_teks": f"{bulan:.0f} bulan",
                                 "tinggi_teks": f"{m * (1 + z * s):.1f} cm".replace(".", ",")})
    return pd.DataFrame(rows)


def head_curves(tabel, umur_maks):
    """Kurva lingkar kepala dari tabel LMS WHO (L = 1). tabel: load_table()[jenis kelamin] di core/lingkar_kepala.py."""
    return pd.DataFrame([
        {"umur": bulan, "ukuran": "kepala", "z": z, "garis": label, "tinggi": m * (1 + z * s),
         "umur_teks": f"{bulan:.0f} bulan", "tinggi_teks": f"{m * (1 + z * s):.1f} cm".replace(".", ",")}
        for bulan, m, s in zip(tabel["Month"], tabel["M"], tabel["S"]) if bulan <= umur_maks
        for z, label, _, _ in GARIS_KEPALA
    ])


def growth_chart(lms_tables, jenis_kelamin, titik, umur_maks=60):
    """titik: DataFrame kolom umur (bulan, desimal), tinggi, dan teks tooltip."""
    return _grafik(who_curves(lms_tables, jenis_kelamin, umur_maks), GARIS_WHO, titik, umur_maks, "Tinggi/panjang", 3)


def head_chart(tabel, titik, umur_maks=60):
    """Sama dengan growth_chart(), untuk lingkar kepala. Kolom "tinggi" di titik berisi lingkar kepala (cm)."""
    return _grafik(head_curves(tabel, umur_maks), GARIS_KEPALA, titik, umur_maks, "Lingkar kepala", 1.5)


def _grafik(kurva, garis_who, titik, umur_maks, nama_ukuran, jarak_y):
    label = [g[1] for g in garis_who]

    titik = titik[titik["umur"] <= umur_maks]
    y_min = min([kurva["tinggi"].min(), *titik["tinggi"]]) - jarak_y
    y_max = max([kurva["tinggi"].max(), *titik["tinggi"]]) + jarak_y

    x = alt.X("umur:Q", title="Umur (bulan)",
              # ruang kosong di kanan untuk label garis
              scale=alt.Scale(domain=[0, umur_maks * 1.36], nice=False),
              axis=alt.Axis(values=list(range(0, umur_maks + 1, 6 if umur_maks <= 24 else 12)), grid=False))
    y = alt.Y("tinggi:Q", title=None,
              scale=alt.Scale(domain=[y_min, y_max], nice=False, zero=False))

    area = (
        alt.Chart(kurva[kurva["z"] == -2])
        .mark_area(color="#F6D9B8", opacity=0.45)
        .encode(x=x, y=y, y2=alt.datum(y_min), detail="ukuran:N")
    )
    garis = (
        alt.Chart(kurva)
        .mark_line(strokeWidth=2)
        .encode(
            x=x, y=y, detail="ukuran:N",
            color=alt.Color("garis:N", legend=None,
                            scale=alt.Scale(domain=label, range=[g[2] for g in garis_who])),
            strokeDash=alt.StrokeDash("garis:N", legend=None,
                                      scale=alt.Scale(domain=label, range=[g[3] for g in garis_who])),
        )
    )
    nama_garis = (
        alt.Chart(kurva[kurva["umur"] == umur_maks])
        .mark_text(align="left", dx=5, fontSize=12, color="#2F3B33")
        .encode(x=x, y=y, text="garis:N")
    )
    # Titik tak terlihat di sepanjang garis supaya tooltip mudah muncul saat disentuh/hover
    sasaran_hover = (
        alt.Chart(kurva)
        .mark_point(filled=True, size=90, opacity=0)
        .encode(x=x, y=y, tooltip=[alt.Tooltip("garis:N", title="Garis WHO"),
                                   alt.Tooltip("umur_teks:N", title="Umur"),
                                   alt.Tooltip("tinggi_teks:N", title=nama_ukuran)])
    )
    lapisan = [area, garis, nama_garis, sasaran_hover]
    if not titik.empty:
        dasar = alt.Chart(titik).encode(
            x=x, y=y,
            tooltip=[alt.Tooltip("tanggal_teks:N", title="Tanggal"),
                     alt.Tooltip("umur_teks:N", title="Umur"),
                     alt.Tooltip("tinggi_teks:N", title=nama_ukuran),
                     alt.Tooltip("z_teks:N", title="Z-Score WHO")],
        )
        lapisan += [
            dasar.mark_line(color="#2F5D46", strokeWidth=1.5, opacity=0.6),
            dasar.mark_point(shape="circle", filled=True, size=110, color="#2F5D46",
                             stroke="#FFFFFF", strokeWidth=2, opacity=1),
        ]
    return (
        alt.layer(*lapisan)
        # Jangan mengisi padding dengan angka: Streamlit menulis padding.bottom dan grafik gagal tampil
        .properties(height=290, background="#FFFFFF")
        .configure(font="Nunito, sans-serif")
        .configure_view(strokeWidth=0)
        .configure_axis(labelColor="#55635A", titleColor="#2F3B33", gridColor="#ECEFEA",
                        domainColor="#C9D6CC", tickColor="#C9D6CC", titleFontWeight="normal")
    )
