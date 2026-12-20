"""Uji otomatis aplikasi Streamlit. Jalankan dari folder proyek:
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py predict   (model, kurva WHO, spesifikasi grafik, umur)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py pages     (alur semua halaman lewat AppTest)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py maskot    (helper tippy: gambar ada, tidak ada, dan rusak)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py imunisasi (jadwal, expander usia, 3 status simpanan, migrasi centang lama, imunisasi kejar, KIPI)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py milestone (checklist CDC, progres, riwayat check-in, kartu dan pop up konsultasi)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py milestone_hasil (tiga tingkat kesimpulan, bantuan per butir, kehilangan kemampuan, data lama)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py lingkar_kepala (Z-Score terhadap tabel WHO, wajib diisi, tidak wajar, data lama)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py multi_anak (data per anak terpisah, ganti/tambah/hapus anak, migrasi format lama dan cadangannya, tab lain, mode publik)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py foto_profil (256px tanpa metadata, file ditolak, ganti dan hapus, per anak, mode publik tanpa tulisan ke disk)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py form_reset (formulir kosong setelah tersimpan, isian tetap ada saat ditolak, kartu profil, tambah dan ubah anak)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py konteks   (lapisan konteks Wippy: intent, umur, tanpa profil, tawaran)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py darurat   (tanda bahaya lapisan aplikasi: kalimat darurat dan bukan darurat)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py wippy     (halaman chat: urutan jawaban, saran, darurat, privasi)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py info      (Knowledge Hub: kategori, cari, umur, pop up, tanpa merah)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py pembuka   (splash, pengenalan, validasi profil, batas usia, tanggal dan file rusak)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py beranda   (ringkasan anak, "Perlu diperhatikan", pop up Milestone, chip kategori, tanya Wippy dari hasil)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py skenario  (10 pertanyaan ke Wippy; hasilnya ditulis apa adanya ke tests/hasil_uji_wippy.md)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py tampilan  (footer, FAQ di Beranda, tombol Kembali, file font)
    .venv\\Scripts\\python.exe tests/uji_aplikasi.py publik    (mode publik: tidak menulis ke disk, pengunjung terpisah, tanpa banner, baris "Versi demo" di footer; mode lokal menolak akses luar)

Memakai data sementara, bukan data/profil.json. AppTest tidak menjalankan JavaScript, jadi error
yang hanya muncul di browser (misalnya saat grafik digambar) tetap harus dicek secara manual.
"""
import json, os, sys, tempfile, time, warnings
from datetime import date, timedelta
from pathlib import Path
root, part = Path(__file__).resolve().parent.parent, sys.argv[1]
os.chdir(root); sys.path.insert(0, str(root)); sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding="utf-8")
assert part in ("predict", "pages", "maskot", "imunisasi", "milestone", "konteks", "darurat", "wippy", "info", "pembuka", "beranda", "skenario", "publik", "tampilan", "milestone_hasil", "lingkar_kepala", "multi_anak", "foto_profil", "form_reset"), part
os.environ.pop("GWM_PUBLIC_MODE", None)  # uji lain selalu memakai mode lokal
from unittest.mock import PropertyMock, patch
from streamlit.runtime.context import ContextProxy
patch.object(ContextProxy, "ip_address", new_callable=PropertyMock, return_value=None).start()  # localhost; bawaan AppTest berupa Mock
from core import storage
storage.DATA_PATH = Path(tempfile.mkdtemp()) / "data" / "profil.json"
from streamlit.runtime.scriptrunner import get_script_run_ctx
def di_luar_halaman(f):  # uji memanggil storage langsung; salinan data di session_state proses uji tidak ikut diperbarui halaman
    def jalankan(*a, **k):
        if get_script_run_ctx(suppress_warning=True) is None:
            import streamlit as st; st.session_state.pop(storage.SESSION_KEY, None)
        return f(*a, **k)
    return jalankan
for _n in ("save_profile", "get_profile", "add_measurement", "delete_measurement", "get_measurements", "get_children", "add_child", "active_id", "delete_child", "set_active"): setattr(storage, _n, di_luar_halaman(getattr(storage, _n)))
def anak_aktif(d): return next((a for a in d["anak"] if a["id"] == d["aktif"]), None) if "anak" in d else d  # format lama: datanya sendiri
def tersimpan(at):  # toast yang ditunda sampai setelah st.rerun(); yang menampilkannya app.py, yang dilewati AppTest setelah pindah halaman
    from core.ui import TOAST_TUNDA
    ada = [t.value for t in at.toast] + ([at.session_state[TOAST_TUNDA]] if TOAST_TUNDA in at.session_state else []); return "Tersimpan ✓" in ada
def isi_file(): return json.loads(storage.DATA_PATH.read_text(encoding="utf-8"))

if part == "predict":
    warnings.simplefilter("error", UserWarning)
    from core.models import get_growth_predictor, get_chatbot
    from core.growth_chart import who_curves
    from core.ui import age_parts
    from growth_predictor import InputError
    p = get_growth_predictor(); assert p is get_growth_predictor()
    for c in [("laki-laki", 76.0, 548), ("perempuan", 66.0, 190), ("perempuan", 68.0, 400), ("laki-laki", 60.0, 1100)]:
        try: print(c, p.predict(gender=c[0], height_cm=c[1], age_days=c[2]))
        except InputError as e: print(c, "InputError:", e)
    # every curve point must give back its z with the predictor's own formula
    worst = 0
    for sex, g in [("perempuan", 0), ("laki-laki", 1)]:
        k = who_curves(p.lms_tables, sex, 60)
        assert set(k[k.ukuran == "length"].umur) == set(range(25)) and set(k[k.ukuran == "height"].umur) == set(range(24, 61))
        for r in k[~((k.ukuran == "length") & (k.umur == 24))].itertuples():
            worst = max(worst, abs(p.who_haz(g, r.umur, r.tinggi) - r.z))
    print("curve round-trip max |dz|", worst); assert worst < 1e-9
    import pandas as pd
    from core.growth_chart import growth_chart, head_chart
    from core.lingkar_kepala import load_table
    cols = ["umur", "tinggi", "tanggal_teks", "umur_teks", "tinggi_teks", "z_teks"]
    for isi in ([], [[18.0, 76.0, "a", "b", "c", "d"]]):
        for maks in (24, 60):
            spec = growth_chart(p.lms_tables, "laki-laki", pd.DataFrame(isi, columns=cols), maks).to_dict()
            def walk(o):
                if isinstance(o, dict):
                    assert not isinstance(o.get("padding"), (int, float)), "padding berupa angka"
                    for v in o.values(): walk(v)
                elif isinstance(o, list):
                    for v in o: walk(v)
            walk({k: v for k, v in spec.items() if k != "datasets"})
            spec = head_chart(load_table()["perempuan"], pd.DataFrame(isi, columns=cols), maks).to_dict(); walk({k: v for k, v in spec.items() if k != "datasets"})
    print("padding grafik ok")
    assert age_parts(date(2026,1,31), date(2026,2,28)) == (0, 28)
    assert age_parts(date(2026,1,31), date(2026,3,1)) == (1, 1)
    assert age_parts(date(2024,2,29), date(2026,12,19)) == (33, 20)
    assert age_parts(date(2026,12,19), date(2026,12,19)) == (0, 0)
    b = get_chatbot(); assert b is get_chatbot()
    r = b.ask("kapan mulai mpasi?"); print("chatbot:", r["type"], r["matched_question"])
elif part == "maskot":
    import re
    from streamlit.testing.v1 import AppTest
    from core import ui
    asli = ui.MASKOT_DIR
    lebar = lambda h: int(re.search(r"width:(\d+)px", h)[1])
    dipakai = ["tippy_melambai", "tippy_bermain", "tippy_tidur_bayi", "wajah_gembira", "wajah_berbinar", "wajah_senyum", "tippy_hati", "tippy_membaca", "tippy_peluk_bayi", "wajah_bingung", "wajah_sedih"]
    for nama in dipakai:
        h = ui.tippy(nama, 64); assert "<img" in h and "🐻" not in h and lebar(h) == 64, nama
    assert lebar(ui.tippy("wajah_berbinar", 9999)) == 201  # tidak melebihi ukuran asli
    assert 96 <= ui.UKURAN_HEADER <= 120  # header; layar sempit diperkecil lewat style.css
    for nama, batas in [(n, ui.UKURAN_HEADER) for n in dipakai] + [("wajah_berbinar", ui.UKURAN_KARTU), ("tippy_tidur_bayi", ui.UKURAN_ILUSTRASI)]:
        assert lebar(ui.tippy(nama, batas)) == batas, nama  # masih di bawah ukuran asli gambarnya
    for nama, (_, _, ikon, pose) in ui.ARTICLE_THUMBS.items():  # pose Wippy hanya untuk bacaan yang bukan tanda bahaya
        assert (pose is None) == (nama == "Kapan harus segera ke fasilitas kesehatan")
        for gaya, ukuran in ui.UKURAN_THUMB.items():
            if pose: h = ui.article_thumb({"kategori": nama, "penting": False}, gaya); assert "<img" in h and lebar(h) == ukuran, nama
            h = ui.article_thumb({"kategori": nama, "penting": True}, gaya); assert "<img" not in h and ikon in h, nama
    print("ok gambar ada, ukuran header dan thumbnail")
    h = ui.tippy("tidak_ada", 64); assert "🐻" in h and "<img" not in h and lebar(h) == 64
    print("ok gambar tidak ada")
    rusak = Path(tempfile.mkdtemp()); (rusak / "wajah_senyum.png").write_bytes(b"bukan png")
    ui.MASKOT_DIR = rusak; assert "🐻" in ui.tippy("wajah_senyum", 64); print("ok gambar rusak")
    # Halaman tetap berjalan, dengan maupun tanpa folder gambar
    storage.save_profile("Budi", date.today() - timedelta(days=548), "laki-laki")
    for folder, ada in ((asli, True), (rusak / "kosong", False)):
        ui.MASKOT_DIR = folder
        at = AppTest.from_file(str(root / "app.py"), default_timeout=50); at.session_state["gwm_splash_selesai"] = True
        for hal in ("beranda", "pertumbuhan", "wippy", "imunisasi", "milestone", "profil", "info"):
            at.run() if hal == "beranda" else at.switch_page(f"pages/{hal}.py").run()
            h = " ".join(x.proto.body for x in at.get("html"))
            assert not at.exception and ("<img" in h) == ada and ("🐻" in h) != ada, (hal, ada)
        print("ok semua halaman", "dengan gambar" if ada else "tanpa gambar")
elif part in ("imunisasi", "milestone"):
    import re
    from streamlit.testing.v1 import AppTest
    from core import immunization as im, konten
    from core.ui import DOSE_STYLE
    asli = root / "data" / "profil.json"
    sebelum = asli.read_bytes() if asli.exists() else None
    tmp = storage.DATA_PATH; tmp.parent.mkdir(parents=True)
    im.DESKRIPSI_PATH = tmp.parent / "vaksin_deskripsi.csv"  # belum ada
    konten.AKTIVITAS_PATH = tmp.parent / "aktivitas_stimulasi.csv"  # belum ada
    hari_ini = date.today()
    def lahir(bulan):  # tanggal 1, sehingga umur hari ini tepat `bulan` bulan penuh
        if bulan == 0: return hari_ini
        t, b = divmod(hari_ini.year * 12 + hari_ini.month - 1 - bulan, 12); return date(t, b + 1, 1)
    def tulis(bulan, **lain):  # bawaan: format lama, tanpa field "imunisasi" dan "milestone"
        tmp.write_text(json.dumps({"profil": {"nama": "Budi", "tanggal_lahir": lahir(bulan).isoformat(),
            "jenis_kelamin": "laki-laki"}, "pengukuran": [{"id": "a", "tanggal": hari_ini.isoformat(),
            "tinggi_cm": 60.0, "berat_kg": None}], **lain}), encoding="utf-8")
    def simpanan(): return anak_aktif(isi_file())
    def baik(at): assert not at.exception, [e.value for e in at.exception]; return at
    def buka(): return baik(AppTest.from_file(str(root / "app.py"), default_timeout=50).run().switch_page(f"pages/{part}.py").run())
    def potongan(at): return [h.proto.body for h in at.get("html")]
    def html(at): return " ".join(potongan(at))
    def klik(at, key): return baik(at.button(key=key).click().run())
    def artikel(at):  # isi pop up artikel; harus tepat satu, tanpa maskot dan tanpa merah
        a = [p for p in potongan(at) if 'class="gwm-artikel"' in p]
        assert len(a) == 1 and not re.search("gwm-gawat|gwm-maskot|<img|#F9DEDA|#8F352D", a[0]); return a[0]
    def sendiri(at):  # kata-kata aplikasi, di luar kartu materi dari data/konten/
        return " ".join([*(p for p in potongan(at) if "gwm-risiko" not in p and "gwm-artikel" not in p), *(x.value for k in (at.markdown, at.caption, at.header, at.subheader) for x in k)]).lower()

if part == "imunisasi":
    STATUS = (im.SUDAH, im.BULAN_INI, im.AKAN_DATANG, im.TINDAK_LANJUT, im.BELUM_TERCATAT)
    def kartu(at): return dict(zip([d["id"] for d in jadwal], [p for p in potongan(at) if 'class="gwm-dosis"' in p]))
    def status(at, kode):
        latar, warna, ikon, label = next(v for v in DOSE_STYLE.values() if f">{v[2]} {v[3]}<" in kartu(at)[kode])
        assert f"background:{latar};color:{warna}" in kartu(at)[kode]
        return next(k for k, v in DOSE_STYLE.items() if v[3] == label)
    def hitung(at): return [[status(at, d["id"]) for d in jadwal].count(x) for x in STATUS]
    def pilih(at, kode, nilai): return baik(at.radio(key=f"imun_status_{kode}").set_value(nilai).run())
    def terbuka(at): return [u for u in USIA if at.session_state[f"imun_usia_{u}"]]
    def ada_kejar(at): return "Imunisasi Kejar" in [h.value for h in at.header]
    def aman(at):
        semua = html(at) + sendiri(at)
        assert not re.search(r"\d\s*(ml|cc|mL|tetes)\b|volume", semua), "volume dosis muncul"
        assert "pengingat aplikasi" not in semua and "terlambat" not in sendiri(at) and "bahaya" not in sendiri(at)
        return semua

    jadwal = im.load_schedule(); dosis = {d["id"]: d for d in jadwal}
    USIA = [0, 1, 2, 3, 4, 9, 10, 12, 18]
    assert len(jadwal) == 21 and sorted({d["usia_bulan"] for d in jadwal}) == USIA
    assert all(d["cara"] == ("tetes" if d["vaksin"].startswith(("b-OPV", "RV")) else "suntik") for d in jadwal)
    assert len({(v[2], v[3]) for v in DOSE_STYLE.values()}) == 5 and set(STATUS) == set(DOSE_STYLE); print("ok 21 dosis, status beda ikon dan label")
    # batas atas rentang: (dosis, umur bulan, umur hari, sudah lewat)
    for kode, b, h, harap in (("IMN01", 0, 0, False), ("IMN01", 0, 1, False), ("IMN01", 0, 2, True), ("IMN02", 1, 59, False),
                              ("IMN02", 2, 61, True), ("IMN03", 1, 40, False), ("IMN03", 2, 61, True), ("IMN21", 18, 560, False), ("IMN21", 19, 580, True)):
        assert im.is_past(dosis[kode], b, h) == harap, (kode, b, h)
    print("ok batas atas rentang usia")
    at = buka(); assert "gwm-empty" in html(at) and not at.radio; print("ok tanpa profil")
    # umur -> [sudah, bulan ini, akan datang, perlu tindak lanjut, belum tercatat]
    for umur, harap in ((0, [0, 2, 19, 0, 0]), (1, [0, 2, 18, 0, 1]), (3, [0, 4, 10, 0, 7]), (12, [0, 1, 2, 0, 18]), (30, [0, 0, 0, 0, 21])):
        tulis(umur); at = buka(); h = aman(at)
        assert hitung(at) == harap, (umur, hitung(at)); assert "0 dari 21 dosis sudah diberikan" in h
        assert not ada_kejar(at) and "Imunisasi kejar" not in h and "<b>0</b> dosis perlu tindak lanjut" in h  # belum tercatat bukan pemicu
        assert ("Yuk, lengkapi catatannya" in h) == (harap[4] >= 3)
        assert ("Imunisasi lanjutan (booster)" in h) == (umur == 12)
        assert ("Tidak ada dosis berikutnya" in h) == (umur == 30)
        print("ok status umur", umur, harap)

    # Expander per usia: yang relevan terbuka otomatis, pemilih cepat membuka satu kelompok
    for umur, harap in ((0, [0]), (3, [3]), (5, [9]), (12, [12]), (30, [])):
        tulis(umur); at = buka(); assert terbuka(at) == harap, (umur, terbuka(at))
        label = [e.label for e in at.expander if " dosis · " in e.label]
        assert [int(re.match(r"\*\*(\d+) bulan", x)[1]) for x in label] == USIA and label[2] == "**2 bulan** · 4 dosis · 0 sudah", label
    tulis(3); at = buka(); baik(at.pills(key="imun_lompat").set_value(9).run()); assert terbuka(at) == [9]
    baik(at.pills(key="imun_lompat").set_value(None).run()); assert terbuka(at) == [3]
    baik(at.pills(key="imun_lompat").set_value(2).run()); pilih(at, "IMN04", "sudah")
    assert dosis["IMN04"]["usia_bulan"] == 2 and terbuka(at) == [2] and at.toast[0].value == "Tersimpan ✓"  # tetap terbuka setelah status diubah
    assert "**2 bulan** · 4 dosis · 1 sudah" in [e.label for e in at.expander]
    tulis(12, imunisasi={"IMN03": {"status": "belum", "tanggal": None}}); at = buka(); assert terbuka(at) == [1, 12]
    assert any(e.label.startswith("**1 bulan**") and "📌 1" in e.label for e in at.expander); print("ok expander per usia")

    # Migrasi: centang lama (tanpa "status") = sudah diberikan
    tulis(3, imunisasi={"IMN01": {"tanggal": None}, "IMN02": {"tanggal": lahir(3).isoformat()}}); at = buka()
    assert hitung(at) == [2, 4, 10, 0, 5] and at.radio(key="imun_status_IMN01").value == "sudah"
    assert at.date_input(key="imun_tgl_IMN02").value == lahir(3) and "Tanggal diberikan" in kartu(at)["IMN02"]
    pilih(at, "IMN03", "sudah"); assert simpanan()["imunisasi"]["IMN03"] == {"status": "sudah", "tanggal": None}
    assert hitung(buka())[0] == 3 and len(simpanan()["pengukuran"]) == 1; print("ok migrasi centang lama")

    # Belum diberikan: hanya yang usianya sudah lewat yang memicu imunisasi kejar
    tulis(3); at = pilih(buka(), "IMN12", "belum"); assert status(at, "IMN12") == im.AKAN_DATANG and not ada_kejar(at)
    pilih(at, "IMN08", "belum"); assert status(at, "IMN08") == im.BULAN_INI and not ada_kejar(at)
    pilih(at, "IMN03", "belum"); assert status(at, "IMN03") == im.TINDAK_LANJUT and ada_kejar(at); h = aman(at)
    k = [p for p in potongan(at) if 'class="gwm-notis"' in p]; assert len(k) == 1 and "Dosis yang perlu ditanyakan" in k[0]
    assert re.findall(r'gwm-chip">([^<]+)', k[0]) == ["BCG dosis ke-1"] and "Tanyakan ke Puskesmas/dokter dengan membawa Buku KIA." in k[0]
    r = im.load_risks(); assert r["RISK019"]["penjelasan_risiko"] not in h and "gwm-maskot" not in k[0]  # penjelasan panjang hanya di pop up
    assert "<b>1</b> dosis perlu tindak lanjut" in h and hitung(buka())[3] == 1
    klik(at, "buka_kejar"); a = artikel(at); aman(at)
    from html import escape
    for x in ("RISK019", "RISK018"): assert all(escape(r[x][c]) in a for c in ("judul", "penjelasan_risiko", "langkah_selanjutnya", "kapan_ke_tenaga_kesehatan", "sumber"))
    assert "tidak menyusun jadwal kejar" in a
    pilih(at, "IMN03", None); assert "IMN03" not in simpanan()["imunisasi"] and not ada_kejar(at) and status(at, "IMN03") == im.BELUM_TERCATAT; print("ok imunisasi kejar")

    tulis(3); at = pilih(buka(), "IMN01", "sudah")
    baik(at.date_input(key="imun_tgl_IMN01").set_value(lahir(3)).run())
    assert buka().date_input(key="imun_tgl_IMN01").value == lahir(3)
    storage.save_profile("Budi", hari_ini, "laki-laki"); storage.delete_measurement("a")
    assert simpanan()["imunisasi"] == {"IMN01": {"status": "sudah", "tanggal": lahir(3).isoformat()}}
    at = buka(); print("ok tanggal tersimpan, tanggal sebelum tanggal lahir baru tidak error")
    pilih(at, "IMN01", "belum"); assert simpanan()["imunisasi"] == {"IMN01": {"status": "belum", "tanggal": None}} and not at.date_input
    for d in jadwal: storage.set_immunization(d["id"], "sudah")
    at = buka(); assert "Semua dosis di jadwal ini sudah diberikan" in html(at) and "21 dari 21" in html(at) and "width:100.0%" in html(at) and hitung(at)[0] == 21; print("ok lengkap")

    k = [p for p in potongan(at) if "Vaksin heksavalen" in p]; assert len(k) == 1 and "sudah tercakup. Ikuti jadwal dari tenaga kesehatan dan Buku KIA." in k[0]
    assert not re.search("gwm-gawat|gwm-maskot|#F9DEDA|#8F352D", k[0]) and k[0].count("Buka sumber</a>") == 2 and "enam-perlindungan" in k[0] and "perkuat-perlindungan" in k[0]
    assert html(at).index("Vaksin heksavalen") < html(at).index('class="gwm-dosis"'); print("ok info heksavalen di atas jadwal, netral")
    from core import ui
    p = "situs pemerintah mungkin sedang gangguan"; gov = r'href="https://(?:jdih|regulasi\.bkpk)\.kemkes\.go\.id'
    for s in (s for s in potongan(at) if "Sumber: " in s): assert len(re.findall(gov, s)) == s.count(p), s  # tepat satu di bawah tiap tautan jdih/regulasi, tidak di sumber lain
    for u, n in (("https://jdih.kemkes.go.id/a.pdf", 1), ("https://regulasi.bkpk.kemkes.go.id/a ; https://www.who.int/b", 1), ("https://kemkes.go.id/a", 0), ("https://www.who.int/?x=jdih.kemkes.go.id", 0)):
        assert ui.source_links("X", u).count(p) == n, u
    print("ok petunjuk tautan situs pemerintah")
    materi = {p for p in potongan(at) if "gwm-risiko" in p}; gawat = [p for p in materi if "gwm-gawat" in p]
    assert len(materi) == 4 and len(gawat) == 1 and "Tanda KIPI" in gawat[0] and "gwm-maskot" not in "".join(materi)
    assert html(at).count('href="https://jdih.kemkes.go.id') >= 22 and "Buku KIA" in html(at); print("ok KIPI dan sumber")
    assert not im.DESKRIPSI_PATH.exists() and im.load_descriptions() == {}; print("ok tanpa file deskripsi")
    im.DESKRIPSI_PATH.write_text("vaksin,deskripsi_singkat,sumber\nPCV,Teks <contoh>,Uji\n", encoding="utf-8-sig")
    assert html(buka()).count("Teks &lt;contoh&gt;") == 3  # PCV 1, 2, dan booster
    im.DESKRIPSI_PATH.write_text("kolom,salah\n1,2\n", encoding="utf-8"); buka(); print("ok dengan file deskripsi")
elif part == "milestone":
    kel = konten.load_milestones(); risiko = im.load_risks()
    def kelompok(u): return next(k for k in kel if k["usia_bulan"] == u)
    def tombol(at): return next(b for b in at.button if b.label == "Simpan check-in")
    def isi(at, **pilihan):
        for i, v in pilihan.items(): at.segmented_control(key=f"ms_{i[1:]}").set_value(v)
        return baik(tombol(at).click().run())
    def konsultasi(at): return "Ada yang belum terlihat?" in [h.value for h in at.header]
    def aman(at):
        h = html(at); assert "cdc.gov" in h  # patokan disebut tepat sekali: di catatan bawah, atau di kartu konsultasi
        assert h.count("Milestone adalah patokan, bukan diagnosis") == h.count("Setiap anak berkembang dengan kecepatan berbeda.") == 1
        assert not re.search("terlambat|keterlambatan", sendiri(at)); return h

    assert list(konten.DOMAIN.values()) == ["Sosial & Emosional", "Bahasa & Komunikasi", "Kognitif", "Gerak (motorik kasar & halus)"]
    at = buka(); assert "gwm-empty" in html(at) and not at.selectbox; print("ok tanpa profil")
    tulis(1); at = buka(); assert at.selectbox[0].value == 2 and not at.segmented_control and "belum perlu diisi" in aman(at); print("ok di bawah 2 bulan: hanya dibaca")
    for umur, harap in ((2, 2), (8, 6), (17, 15), (18, 18), (59, 48), (60, 60)):
        tulis(umur); at = buka(); n = sum(len(x) for _, x in kelompok(harap)["per_domain"])
        assert at.selectbox[0].value == harap and len(at.segmented_control) == n and len(at.subheader) == 4, umur
        aman(at); assert not konsultasi(at) and "Ide aktivitas" not in [h.value for h in at.header]
    print("ok kelompok usia terdekat")

    tulis(18, imunisasi={"IMN01": {"tanggal": None}}); at = buka()
    baik(tombol(at).click().run()); assert "Belum ada yang diisi" in at.toast[0].value and "milestone" not in simpanan(); print("ok kosong tidak disimpan")
    isi(at, _18_0="terlihat", _18_5="terlihat"); m = simpanan()["milestone"]; teks = [t for _, x in kelompok(18)["per_domain"] for t in x]
    assert m["checklist"] == {"18": {teks[0]: "terlihat", teks[5]: "terlihat"}} and not konsultasi(at) and at.toast[0].value == "Tersimpan ✓"
    assert m["riwayat"] == [{"tanggal": hari_ini.isoformat(), "usia_bulan": 18, "terlihat": 2, "belum": 0, "total": 14, "hasil": "belum_lengkap"}]
    h = aman(at); assert "1 dari 5 sudah terlihat" in h and "1 dari 2 sudah terlihat" in h and h.count("gwm-domain") == 4; print("ok simpan dan progres per domain")
    assert simpanan()["imunisasi"] == {"IMN01": {"tanggal": None}} and len(simpanan()["pengukuran"]) == 1
    isi(at, _18_1="belum"); assert konsultasi(at) and len(simpanan()["milestone"]["riwayat"]) == 1  # hari yang sama digabung
    from html import escape
    KOLOM = ("penjelasan_risiko", "langkah_selanjutnya", "kapan_ke_tenaga_kesehatan", "sumber")
    h = aman(at); notis = [p for p in potongan(at) if 'class="gwm-notis"' in p]
    assert [re.search(r'gwm-card-title">([^<]+)', p)[1] for p in notis] == [escape(risiko["RISK022"]["judul"]), "Kapan perlu konsultasi?"]  # RISK022 + RISK023 satu kartu
    assert 2 <= notis[1].count("<li>") <= 3 and "gwm-gawat" not in h and "gwm-risiko" not in notis[0] + notis[1]
    assert all(escape(risiko[k]["penjelasan_risiko"]) not in h for k in ("RISK022", "RISK023", "RISK024", "RISK025"))  # isi panjang hanya di pop up
    klik(at, "buka_milestone"); a = artikel(at)
    for k in ("RISK022", "RISK023"): assert escape(risiko[k]["judul"]) in a and all(escape(risiko[k][c]) in a for c in KOLOM), k
    assert a.count("<h3>Langkah selanjutnya</h3>") == a.count("<h3>Kapan ke tenaga kesehatan</h3>") == 1 and a.count("cdc.gov") >= 2
    klik(at, "buka_konsultasi"); a = artikel(at); ks = konten.load_consultation()
    assert len(ks) == 2 and all(escape(k["topik"]) in a and escape(k["isi"]) in a for k in ks)
    for k in ("RISK024", "RISK025"): assert all(escape(risiko[k][c]) in a for c in KOLOM), k
    at = buka(); assert [at.segmented_control(key=f"ms_18_{i}").value for i in (0, 1, 2, 5)] == ["terlihat", "belum", None, "terlihat"] and konsultasi(at); print("ok kartu konsultasi dan terbaca ulang")
    # Kelompok usia lain: yang lebih muda bisa diisi, yang lebih tua hanya dibaca
    baik(at.selectbox[0].set_value(15).run()); assert len(at.segmented_control) == 13 and not konsultasi(at)
    isi(at, _15_0="terlihat"); assert set(simpanan()["milestone"]["checklist"]) == {"15", "18"} and len(simpanan()["milestone"]["riwayat"]) == 2
    baik(at.selectbox[0].set_value(24).run()); assert not at.segmented_control and "Untuk usia 24 bulan nanti" in aman(at)
    baik(at.selectbox[0].set_value(18).run()); assert at.segmented_control(key="ms_18_1").value == "belum"; print("ok kelompok usia lain")
    isi(at, _18_0=None, _18_1=None, _18_5=None); assert simpanan()["milestone"]["checklist"]["18"] == {} and [r["usia_bulan"] for r in simpanan()["milestone"]["riwayat"]] == [15]; print("ok mengosongkan checklist")
    for i in range(1, 8): storage.save_checkin(18, {teks[0]: "terlihat"}, 14, hari_ini - timedelta(days=14 * i))
    r = storage.get_checkins(); assert len(r) == 8 and r == sorted(r, key=lambda x: x["tanggal"], reverse=True)
    at = buka(); assert "Check-in sebelumnya (3)" in [e.label for e in at.expander]; print("ok riwayat")
    konten.AKTIVITAS_PATH.write_text("usia_bulan_min,usia_bulan_max,domain,aktivitas,sumber,url\n12,23,gerak,Contoh <uji>,Sumber uji,https://contoh.test\n", encoding="utf-8-sig")
    at = buka(); assert "Ide aktivitas" in [h.value for h in at.header] and "Contoh &lt;uji&gt;" in html(at)
    konten.AKTIVITAS_PATH.write_text("salah\n1\n", encoding="utf-8"); assert "Ide aktivitas" not in [h.value for h in buka().header]; print("ok aktivitas opsional")

if part in ("imunisasi", "milestone"):
    if sebelum is not None:  # salinan sementara dari profil asli tetap terbaca
        tmp.write_bytes(sebelum); buka(); assert asli.read_bytes() == sebelum; print("ok salinan profil asli")
elif part == "konteks":
    import csv
    from core import konten, wippy_context as wc
    from core.immunization import load_schedule
    konten.AKTIVITAS_PATH = Path(tempfile.mkdtemp()) / "aktivitas_stimulasi.csv"  # belum ada
    HARI = date(2026, 12, 19)
    SUDAH, BELUM = {"status": "sudah", "tanggal": None}, {"status": "belum", "tanggal": None}
    def profil(lahir=date(2025, 6, 19)): return {"nama": "Budi", "tanggal_lahir": lahir, "jenis_kelamin": "laki-laki"}
    def ukur(cm, tgl=HARI): return [{"id": "a", "tanggal": date(2026, 9, 1), "tinggi_cm": 78.0, "berat_kg": None},
                                    {"id": "b", "tanggal": tgl, "tinggi_cm": cm, "berat_kg": None}]
    def jawab(teks, p=profil(), u=(), im={}, t=None, c=None): return wc.answer(teks, p, list(u), im, t, HARI, c)
    CONTOH = {
        "hasil_pertumbuhan": ["Apa arti hasil pertumbuhan anakku?", "hasil pengukuran terakhir gimana", "apakah anak saya stunting?",
                              "Status tinggi badan Budi apa?", "bagaimana pertumbuhan si kecil"],
        "jadwal_imunisasi": ["Kapan jadwal imunisasi berikutnya?", "vaksin selanjutnya apa ya", "jadwal imunisasi anakku dong"],
        "milestone": ["Apa saja milestone anak sesuai usianya?", "milestone anakku apa aja", "tahapan perkembangan bayi 9 bulan"],
        "aktivitas": ["aktivitas apa yang cocok untuk anakku?", "stimulasi sesuai umur dong", "permainan sesuai usia anak"],
        "panduan_pertumbuhan": ["Bagaimana cara memantau pertumbuhan anak?", "gimana cara catat tinggi badan di sini"],
        "panduan_grafik": ["cara membaca grafik pertumbuhan", "bagaimana melihat grafik anakku"],
        "panduan_imunisasi": ["cara mencatat imunisasi", "gimana cara centang vaksin yang sudah"],
        "panduan_milestone": ["cara lihat milestone di aplikasi", "bagaimana cara memantau milestone"],
        "panduan_profil": ["cara mengubah profil", "gimana cara ganti tanggal lahir"],
        "panduan_aplikasi": ["cara pakai aplikasi ini", "bagaimana menggunakan GrowWithMe"],
        "imunisasi_penting": ["Mengapa imunisasi penting?", "kenapa anak perlu imunisasi"],
        "tentang_milestone": ["apa itu milestone?", "kenapa milestone penting"],
    }
    assert set(CONTOH) == set(wc.PANDUAN) | set(wc.MATERI) | {wc.PERTUMBUHAN, wc.IMUNISASI, wc.MILESTONE, wc.AKTIVITAS}
    for intent, daftar in CONTOH.items():
        for q in daftar: assert wc.detect_intent(q, "Budi") == intent, (q, wc.detect_intent(q, "Budi"), intent)
    print("ok", sum(map(len, CONTOH.values())), "contoh untuk", len(CONTOH), "intent")
    for q in ["cara menambah tinggi badan anak", "anak demam setelah imunisasi", "imunisasi anak saya terlambat, harus diulang?",
              "Bagaimana cara mengukur tinggi badan anak dengan benar?", "Apa arti z-score?", "kapan bayi bisa duduk",
              "Bagaimana aplikasi menentukan status pertumbuhan anak?", "cuaca hari ini", "vaksin berikutnya boleh kalau demam?"]:
        assert wc.detect_intent(q, "Budi") is None, (q, wc.detect_intent(q, "Budi"))
    # Pertanyaan FAQ dan set validasi (yang punya jawaban FAQ) tidak boleh diambil alih lapisan konteks.
    diambil = []
    for f, k in (("faq.csv", "pertanyaan"), ("val_questions.csv", "question"), ("val2_questions.csv", "question")):
        for r in csv.DictReader(open(root / "chatbot" / f, encoding="utf-8-sig")):
            for q in [r[k], *r.get("variasi", "").split("|")]:
                if q.strip() and wc.detect_intent(q): diambil.append((f, q, wc.detect_intent(q)))
    for d in diambil: print("   DIAMBIL", d)
    assert not diambil; print("ok tidak mengambil alih pertanyaan FAQ dan validasi")

    for intent in ("hasil_pertumbuhan", "jadwal_imunisasi", "aktivitas"):
        for q in CONTOH[intent][:2]:
            j = jawab(q, None); assert "Buat profil dulu" in j["teks"] and j["tautan"] == [wc.KE_PROFIL], q
    j = jawab(CONTOH["milestone"][0], None); assert "Buat profil dulu" in j["teks"]
    j = jawab("milestone bayi 9 bulan", None); assert "usia 9 bulan" in j["teks"] and j["tawaran"] is None; print("ok tanpa profil")

    j = jawab("hasil pertumbuhan anakku"); assert "Belum ada catatan pengukuran" in j["teks"] and j["tautan"] == [wc.KE_PERTUMBUHAN]
    for cm, label in ((82.0, "Normal"), (76.0, "Pendek"), (72.0, "Sangat pendek")):
        j = jawab("hasil pertumbuhan anakku", u=ukur(cm)); t = j["teks"]
        assert f"umur: {label}." in t and "19 Des 2026" in t and "1 tahun 6 bulan" in t and "bukan diagnosis" in t and j["sumber"]
        assert (j["wajah"] is None) == (label != "Normal") == ("Puskesmas atau dokter anak" in t), label
    assert "belum bisa dihitung" in jawab("hasil pertumbuhan anakku", u=ukur(120.0))["teks"]; print("ok hasil pertumbuhan")

    j = jawab("jadwal imunisasi berikutnya"); assert "usia 18 bulan, bulan ini" in j["teks"] and len(j["daftar"][0][1]) == 2
    j = jawab("jadwal imunisasi berikutnya", profil(date(2026, 1, 15)), im={"IMN01": SUDAH})
    assert "usia 12 bulan, mulai sekitar 15 Jan 2027" in j["teks"] and "dosis dari usia sebelumnya" in j["teks"]
    assert "jadwalnya sampai usia 18 bulan" in jawab("imunisasi berikutnya", profil(date(2024, 1, 1)))["teks"]
    assert "Semua dosis" in jawab("imunisasi berikutnya", im={d["id"]: SUDAH for d in load_schedule()})["teks"]
    # Belum tercatat tidak disebut terlewat; yang dikonfirmasi belum diberikan masuk "Perlu tindak lanjut"
    def lewat(j): return [isi for judul, isi in j["daftar"] if judul == "Perlu tindak lanjut"]
    j = jawab("jadwal imunisasi berikutnya", profil(date(2026, 1, 15)))
    assert not lewat(j) and "belum tentu berarti belum diberikan" in j["teks"] and "kejar" not in j["teks"] and "lewat" not in j["teks"]
    j = jawab("jadwal imunisasi berikutnya", profil(date(2026, 1, 15)), im={"IMN03": BELUM, "IMN19": BELUM})
    assert lewat(j) == [["BCG dosis ke-1"]] and "imunisasi kejar" in j["teks"]  # IMN19 (12 bulan) belum jatuh tempo
    j = jawab("jadwal imunisasi berikutnya", profil(date(2026, 11, 10)))
    assert "usia 0 dan 1 bulan, bulan ini" in j["teks"] and [x[0] for x in j["daftar"]] == ["Usia 0 bulan", "Usia 1 bulan"]; print("ok jadwal imunisasi")

    kel = konten.load_milestones(); assert [k["usia_bulan"] for k in kel] == [2, 4, 6, 9, 12, 15, 18, 24, 30, 36, 48, 60]
    for u, h in ((0, None), (1, None), (2, 2), (8, 6), (17, 15), (23, 18), (59, 48), (60, 60), (99, 60)):
        k = konten.milestone_for_age(kel, u); assert (k and k["usia_bulan"]) == h, u
    assert "belum ada daftar" in jawab("milestone anakku", profil(date(2026, 12, 1)))["teks"]
    assert "umur Budi (18 bulan)" in jawab("milestone anakku")["teks"]
    for q, u in (("milestone anak 1,5 tahun", 18), ("2 tahun 3 bulan", 27), ("setahun", 12), ("dua tahun", 24), ("6 minggu", 1),
                 ("dua belas bulan", 12), ("9 bln", 9), ("tanpa umur", None)): assert wc.age_in_text(q) == u, (q, wc.age_in_text(q))
    print("ok milestone dan umur di pesan")
    isi18 = [m for _, isi in next(k for k in kel if k["usia_bulan"] == 18)["per_domain"] for m in isi]
    c = {18: {isi18[0]: "terlihat", isi18[1]: "terlihat", isi18[2]: "belum"}}
    assert "Di checklist usia 18 bulan: 2 dari 14 sudah terlihat, 1 belum terlihat, 11 belum diisi." in jawab("milestone anakku", c=c)["teks"]
    for j in (jawab("milestone anakku"), jawab("milestone anakku", c={15: c[18]}), jawab("milestone bayi 18 bulan", c=c)): assert "checklist" not in j["teks"]
    assert jawab("cara memantau milestone")["tautan"] == [wc.KE_MILESTONE]; print("ok progres checklist")

    j = jawab("aktivitas untuk anakku"); assert "belum punya data aktivitas" in j["teks"] and j["wajah"] == "wajah_sedih"
    konten.AKTIVITAS_PATH.write_text("usia_bulan_min,usia_bulan_max,domain,aktivitas,sumber,url\n12,23,gerak,Contoh uji,Sumber uji,https://contoh.test\n", encoding="utf-8-sig")
    j = jawab("aktivitas untuk anakku"); assert j["daftar"] == [(konten.DOMAIN["gerak"], ["Contoh uji"])] and j["sumber"] == [("Sumber uji", "https://contoh.test")]
    assert "belum punya data" in jawab("aktivitas untuk bayi 3 bulan sesuai umur")["teks"]
    konten.AKTIVITAS_PATH.write_text("salah\n1\n", encoding="utf-8"); assert "belum punya data" in jawab("aktivitas untuk anakku")["teks"]
    print("ok aktivitas: tanpa file, dengan file, file salah format")

    t = jawab("hasil pertumbuhan anakku", u=ukur(82.0))["tawaran"]
    for ya in ("iya", "Mau dong!", "boleh", "ok", "ya, boleh kak"): assert "milestone" in jawab(ya, t=t)["teks"], ya
    for bukan in ("tidak", "nanti saja", "iya tapi anak saya demam", "boleh makan madu?"): assert jawab(bukan, t=t) is None, bukan
    assert jawab("iya") is None
    t = jawab("aktivitas sesuai umur 9 bulan")["tawaran"]; assert "umur 9 bulan" in jawab("mau", t=t)["teks"]; print("ok tawaran")
elif part == "darurat":
    import csv
    from chatbot.chatbot import detect_emergency
    from core import darurat
    DARURAT = [  # (kalimat, umur di profil dalam bulan, sumber yang diharapkan)
        ("Dok, dari tadi siang Rara lemes banget, digendong pun kepalanya jatuh", 14, "KB001"),
        ("bayiku susah bgt dibangunin buat nyusu", 3, "KB001"),
        ("udah 8 jam si adek gak mau nenen", 5, "KB001"),
        ("anak saya menolak minum apa pun sejak pagi", 20, "KB001"),
        ("setiap habis disuapi air langsung dimuntahkan semuanya", 11, "KB001"),
        ("tadi malam anakku sempat step sebentar, sekarang tidur", 30, "KB001"),
        ("keponakan saya pernah kejang minggu lalu waktu panas", None, "KB001"),
        ("nafasnya kok cepet banget ya, dadanya sampai ketarik ke dalam", 7, "KB002"),
        ("hidungnya kembang kempis dan kayak susah napas", 9, "KB007"),
        ("mulutnya kelihatan kebiruan habis nangis", 6, None),
        ("pup-nya cair dan ada darahnya", 16, "KB007"),
        ("mencret dari kemarin, matanya jadi cekung", 12, "KB004"),
        ("habis suntik DPT tadi bibirnya jadi bengkak", 4, "KB010"),
        ("pulang imunisasi nangis nggak berhenti sudah 5 jam", 2, "KB010"),
        ("anget badannya, termometer 38,1, umurnya baru 5 minggu", None, "KB003"),
        ("kok badannya panas ya dari subuh", 1, "KB003"),
        ("ubun-ubunnya kelihatan cekung dan jarang pipis", 1, "KB006"),
        ("dipanggil dan dicubit tidak ada respon, matanya terpejam terus", 18, "KB004"),
        ("demamnya sudah turun tapi sekarang sesak", 24, "KB007"),
        ("anak tidak kejang, tapi lemas sekali", 24, "KB001"),
    ]
    BIASA = [
        ("anak susah makan sayur, ada tips?", 24), ("Alhamdulillah hari ini dia sudah nggak lemas lagi", 14),
        ("anaknya aktif, tidak sesak, cuma pilek", 10), ("anak saya gak mau minum obat, gimana caranya?", 30),
        ("si kakak tidak mau minum susu UHT", 36), ("batuk dua hari tanpa demam atau sesak", 20),
        ("kapan bayi bisa minum pakai gelas?", 7), ("anak 3 tahun susah bangun pagi buat PAUD", 36),
        ("gimana cara menyapih anak yang tidak mau berhenti nenen", 24), ("bab bayi warna hijau, tidak ada darah, normal?", 4),
        ("bekas suntik imunisasinya agak bengkak", 4), ("bayi boleh mandi air panas nggak?", 1),
        ("anak tidak merespon waktu dipanggil namanya, umur 15 bulan", 15), ("belum pernah kejang, perlu khawatir?", 12),
        ("jadwal imunisasi berikutnya kapan", 1),
    ]
    # Set B ditulis setelah pola diperbaiki dari set A (dua daftar di atas)
    DARURAT_B = [
        ("bayi saya lunglai kayak boneka kain", 4, "KB001"), ("dari semalam dia ogah nyusu sama sekali", 2, "KB001"),
        ("dibangunkan berkali-kali tetap tidak mau bangun", 15, "KB001"), ("tiap minum langsung muntah lagi, sudah 6 kali", 10, "KB001"),
        ("badannya kaku dan kelojotan, matanya mendelik", 22, "KB001"), ("napasnya ngos-ngosan padahal lagi tiduran", 8, "KB007"),
        ("ee-nya ada darah segar", 13, "KB007"), ("matanya cekung, nangis tidak keluar air mata", 9, "KB004"),
        ("setelah divaksin mukanya bengkak dan bentol-bentol sekujur badan", 9, "KB010"),
        ("anak perempuan saya umur 20 hari badannya panas", None, "KB003"), ("bayi baru lahir badannya dingin", None, "KB003"),
        ("adik tiba-tiba pingsan habis jatuh", 40, "KB004"),
    ]
    BIASA_B = [
        ("anak saya tidak mau minum air putih, maunya teh", 28), ("sudah tidak muntah dan sudah mau menyusu", 6),
        ("baju anak saya kekecilan, beli ukuran berapa?", 12), ("kenapa bayi sering cegukan?", 2),
        ("anak nggak lemas, makannya lahap, tapi berat tetap", 18), ("apakah wajar bayi tidur 16 jam?", 1),
        ("anak menangis 10 menit waktu disuntik", 4), ("berapa suhu ruangan yang nyaman untuk bayi?", 1),
    ]
    # Percobaan pertama: A 16/20 dan 15/15; B 8/12 dan 8/8 (lihat CLAUDE.md). Setelah diperbaiki, keduanya uji regresi.
    DARURAT, BIASA = DARURAT + DARURAT_B, BIASA + BIASA_B
    kena = [(q, u, s, darurat.detect(q, u)) for q, u, s in DARURAT]
    lolos = [x for x in kena if not x[3]]; salah_sumber = [x for x in kena if x[3] and x[2] not in [i for _, i in x[3]]]
    alarm = [(q, darurat.detect(q, u)) for q, u in BIASA if darurat.detect(q, u)]
    print(f"darurat terdeteksi {len(kena) - len(lolos)}/{len(kena)}; bukan darurat tanpa alarm {len(BIASA) - len(alarm)}/{len(BIASA)}")
    for x in lolos: print("   TIDAK TERDETEKSI", x[:2])
    for x in salah_sumber: print("   TANDA LAIN", x)
    for x in alarm: print("   SALAH ALARM", x)
    print("   chatbot v3 saja: darurat", sum(bool(detect_emergency(q)) for q, _, _ in DARURAT), "; salah alarm:", [q for q, _ in BIASA if detect_emergency(q)])
    # Pertanyaan biasa yang sudah ada: alarm baru yang ditambahkan lapisan ini (informasi, bukan ukuran akurasi)
    for f, k in (("faq.csv", "pertanyaan"), ("val_questions.csv", "question"), ("val2_questions.csv", "question"), ("test_ai.csv", "pertanyaan")):
        qs = [q for r in csv.DictReader(open(root / "chatbot" / f, encoding="utf-8-sig")) for q in [r[k], *r.get("variasi", "").split("|")] if q.strip()]
        baru = [(q, darurat.detect(q)) for q in qs if darurat.detect(q) and not detect_emergency(q)]
        print(f"   {f}: alarm baru {len(baru)}/{len(qs)}", baru)
    assert not (lolos or salah_sumber or alarm)
    import pandas as pd
    assert {a[1] for a in darurat.ATURAN if a[1]} | {"KB003", "KB010"} <= set(pd.read_csv(darurat.KB_PATH, encoding="utf-8-sig")["id"])
    assert darurat.detect("bayi 1 bulan demam", 30) and not darurat.detect("anak 2 tahun demam", 1) and not darurat.detect("demam 2 hari", 30)
    j = darurat.answer("anak lemas"); assert "119" in j["teks"] and "WHO IMNCI" in j["sumber"][0][0]
    darurat.KB_PATH = Path("tidak_ada.csv"); j = darurat.answer("anak lemas"); assert j["tanda"] and j["sumber"] == []; print("ok kartu tetap ada tanpa file sumber")
elif part == "wippy":
    from streamlit.testing.v1 import AppTest
    from core.models import get_chatbot
    tmp = storage.DATA_PATH; bot = get_chatbot()
    def html(at): return " ".join(h.proto.body for h in at.get("html"))
    def baik(at): assert not at.exception, [e.value for e in at.exception]; return at
    def buka(): return baik(AppTest.from_file(str(root / "app.py"), default_timeout=50).run().switch_page("pages/wippy.py").run())
    def tanya(at, q): return baik(at.chat_input[0].set_value(q).run())
    def akhir(at): return at.session_state["wippy_pesan"][-1]
    def tombol(at, awalan): return [b for b in at.button if b.key and b.key.startswith(awalan)]
    def wajah(at): return at.chat_message[-1].proto.avatar
    from core.ui import avatar
    at = buka(); chip = tombol(at, "rekomendasi_"); assert len(chip) == 5 and "Hai, Parents! Aku Wippy 🌱" in html(at)
    assert "berumur" not in html(at) and "Wippy bukan dokter" in at.caption[0].value; print("ok sapaan tanpa profil")
    chip[3].click(); baik(at.run()); assert "Buat profil dulu" in akhir(at)["teks"] and not tombol(at, "rekomendasi_"); print("ok chip tanpa profil")

    storage.save_profile("<b>Budi</b>", date.today() - timedelta(days=548), "laki-laki")
    storage.add_measurement(date.today(), 72.0); isi_awal = tmp.read_bytes()
    at = buka(); assert "&lt;b&gt;Budi" in html(at) and "berumur" in html(at); print("ok sapaan dengan profil")
    for i, harap in enumerate(("Buka halaman Tumbuh", "milestone terdekat", "Imunisasi tepat waktu", "Sangat pendek", "Jadwal imunisasi berikutnya")):
        at = buka(); tombol(at, "rekomendasi_")[i].click(); baik(at.run())
        assert akhir(at)["jenis"] == "konteks" and harap in akhir(at)["teks"], (i, akhir(at)["teks"])
        if i == 3: assert wajah(at) == ":material/info:" ; tanya(at, "iya"); assert "milestone terdekat" in akhir(at)["teks"]
    print("ok lima chip dan tawaran")

    # Jawaban chatbot v3 sampai ke layar tanpa diubah
    at = buka(); q = "kapan mulai mpasi?"; tanya(at, q); r = bot.ask(q); p = akhir(at)
    assert p["jenis"] == "faq" and all(p[k] == r[k] for k in r) and "Sumber: " in html(at) and wajah(at) == avatar("wajah_senyum"); print("ok tinggi")
    q = "Baby udah ready for solids belum"; r = bot.ask(q); assert r["type"] == "saran"; tanya(at, q)
    s = tombol(at, "saran_"); assert [b.label for b in s] == [x["pertanyaan"] for x in r["suggestions"]] and wajah(at) == avatar("wajah_bingung")
    s[1].click(); baik(at.run()); p = akhir(at); assert p["jenis"] == "faq" and p["faq_id"] == r["suggestions"][1]["faq_id"]; print("ok sedang dan klik saran")
    tanya(at, "cara ganti oli motor sendiri"); assert akhir(at)["jenis"] == "cadangan" and wajah(at) == avatar("wajah_sedih"); print("ok rendah")
    tanya(at, "iya"); assert akhir(at)["jenis"] == "cadangan"; print("ok 'iya' tanpa tawaran dijawab mandiri")

    # Darurat didahulukan daripada lapisan konteks dan tawaran
    n = len(at.chat_message); tanya(at, "Anakku kejang, kapan jadwal imunisasi berikutnya?")
    assert akhir(at)["jenis"] == "darurat" and len(at.chat_message) == n + 1  # hanya balon orang tua yang bertambah
    kartu = [h.proto.body for h in at.get("html") if "gwm-gawat" in h.proto.body]
    assert len(kartu) == 1 and "119" in kartu[0] and "<img" not in kartu[0] and "🐻" not in kartu[0]; print("ok darurat tanpa maskot")
    assert "Kejang" in kartu[0] and "WHO IMNCI" in kartu[0] and "IGD atau hubungi 119" not in " ".join(c.value for c in at.caption)
    tanya(at, "anak saya lemas dan tidak mau minum"); p = akhir(at); assert p["jenis"] == "darurat" and len(p["tanda"]) == 2
    tanya(at, "apa tanda dehidrasi"); assert akhir(at)["jenis"] == "darurat" and akhir(at)["tanda"] == ["Dehidrasi"]  # deteksi bawaan chatbot tetap jalan
    tanya(at, "anak susah makan sayur"); assert akhir(at)["jenis"] != "darurat"; print("ok tanda bahaya lapisan aplikasi")
    tanya(at, "<script>alert(1)</script> **x**"); assert "<script>" not in html(at) and "&lt;script&gt;" in html(at); print("ok teks di-escape")

    jumlah = len(at.session_state["wippy_pesan"]); at.switch_page("pages/beranda.py").run(); at.switch_page("pages/wippy.py").run()
    assert len(baik(at).session_state["wippy_pesan"]) == jumlah
    next(b for b in at.button if b.label == "Percakapan baru").click(); baik(at.run())
    assert at.session_state["wippy_pesan"] == [] and len(tombol(at, "rekomendasi_")) == 5; print("ok percakapan baru")
    assert tmp.read_bytes() == isi_awal and [f.name for f in tmp.parent.iterdir()] == ["profil.json"]; print("ok percakapan tidak ditulis ke file")
elif part == "info":
    from streamlit.testing.v1 import AppTest
    import pandas as pd
    from core import konten
    a = konten.load_articles(); kb = pd.read_csv(konten.KB_PATH, encoding="utf-8-sig"); ri = pd.read_csv(konten.KONTEN_DIR / "risk_awareness.csv", encoding="utf-8-sig")
    assert len({x["judul"] for x in a}) == len(a) == len(set(kb.judul) | set(ri.judul))
    # KB yang tidak ditampilkan karena ganda memang berisi teks yang sama
    g = kb.merge(ri, on="judul"); assert (g["isi"] == g["penjelasan_risiko"]).all(); print("ok", len(a), "bacaan,", len(g), "ganda digabung")
    kat = konten.article_categories(a); assert kat == ["Pertumbuhan Anak", "Nutrisi", "Imunisasi", "Tahapan Perkembangan", "Kesehatan Anak", "Kapan harus segera ke fasilitas kesehatan"]
    darurat = konten.filter_articles(a, kat[-1]); assert {x["id"] for x in darurat} == set(ri[ri.kelompok_risiko == "tanda_bahaya_darurat"]["id"]) and all(x["penting"] for x in darurat)
    print("ok kategori", {k: len(konten.filter_articles(a, k)) for k in kat})
    assert all(x["menit"] >= 1 and x["sumber"] and x["url"].startswith("http") and x["isi"].startswith(x["deskripsi"]) for x in a)
    assert konten.reading_minutes("kata " * 500) == 2
    for t, h in (("bayi 6-24 bulan", (6, 24)), ("anak 2 bulan-5 tahun", (2, 60)), ("anak 0-5 tahun", (0, 60)), ("anak sakit", None)): assert konten.parse_age_range(t) == h, t
    def html(at): return " ".join(h.proto.body for h in at.get("html"))
    def buka():
        at = AppTest.from_file(str(root / "app.py"), default_timeout=50).run().switch_page("pages/info.py").run(); assert not at.exception, [e.value for e in at.exception]; return at
    def jumlah(at): assert not at.exception; return int(at.caption[0].value.split()[0])
    import re
    from html import escape
    from core.ui import ARTICLE_THUMBS
    MERAH = "gwm-gawat|hub_gawat|⚠️|#F9DEDA|#8F352D|risk_card"
    def kartu(at): return [b.key for b in at.button if b.key and b.key.startswith("baca_")]
    def tampil(at): return [p.proto.body for p in at.get("html") if "gwm-berita" in p.proto.body]
    assert set(konten.KATEGORI.values()) | {konten.KATEGORI_LAIN} == set(ARTICLE_THUMBS)
    at = buka(); assert jumlah(at) == len(a) == len(tampil(at)) and sorted(kartu(at)) == sorted(f"baca_{x['id']}" for x in a) and not at.toggle and not at.expander
    assert "gwm-berita-unggulan" in tampil(at)[0] and html(at).count("gwm-berita-unggulan") == 1 and "Penting diketahui" not in tampil(at)[0]
    assert all(len(x["ringkas"]) <= 101 and x["deskripsi"].startswith(x["ringkas"].rstrip("…")) for x in a); print("ok unggulan dan ringkasan")
    penting = [x for x in a if x["penting"]]; assert penting and html(at).count("Penting diketahui") == len(penting) and html(at).count("gwm-maskot") == 1 + len(a) - len(penting)  # header + thumbnail
    for t in tampil(at): assert ("gwm-maskot" in t) == ("Penting diketahui" not in t and "Kapan harus segera" not in t)
    assert not re.search(MERAH, html(at)); css = (root / "assets" / "style.css").read_text(encoding="utf-8")
    for pilih, isi in re.findall(r"([^{}]+)\{([^{}]*)\}", css):  # gaya kartu dan pop up artikel juga tidak boleh merah
        if re.search("hub_|gwm-berita|gwm-thumb|gwm-artikel", pilih): assert not re.search("#F9DEDA|#8F352D|red", isi), pilih
    # Isi lengkap setiap artikel ada di pop up, apa adanya dan bersumber
    for x in a:
        at.button(key=f"baca_{x['id']}").click().run(); assert not at.exception
        p = [h.proto.body for h in at.get("html") if 'class="gwm-artikel"' in h.proto.body]; assert len(p) == 1, x["id"]
        assert escape(x["judul"]) in p[0] and escape(x["deskripsi"]) in p[0] and escape(x["isi"].strip()[len(x["deskripsi"]):].strip()) in p[0]
        assert all(escape(t) in p[0] for _, t in x["bagian"]) and escape(x["sumber"]) in p[0] and 'href="http' in p[0]
        assert not re.search(MERAH + "|gwm-maskot|<img", p[0]) and "pengingat aplikasi" not in p[0]
        for t in ri["teks_untuk_chatbot"]: assert escape(t) not in p[0]
    print("ok", len(a), "pop up artikel,", len(penting), "bacaan penting, semuanya tanpa merah dan maskot"); at = buka()
    at.pills[0].set_value("Nutrisi").run(); assert jumlah(at) == len(konten.filter_articles(a, "Nutrisi"))
    at.text_input[0].set_value("mpasi PORSI").run(); assert jumlah(at) == 1
    at.text_input[0].set_value("zzz").run(); assert jumlah(at) == 0 and at.info; print("ok kategori dan cari")
    storage.save_profile("Budi", date.today() - timedelta(days=40), "laki-laki"); at = buka()
    at.toggle[0].set_value(True).run(); n = jumlah(at); assert 0 < n < len(a) and "Mulai MPASI" not in html(at) and "di bawah 2 bulan" in html(at); print("ok sesuai umur", n)
    # Beranda: tips dan artikel untuk setiap umur dan hari; bukan tanda bahaya, sesuai umur, tidak ada yang ganda
    for umur in range(0, 61):
        terpakai = set()
        for hari in range(40):
            t, u = konten.home_articles(a, umur, date(2026, 12, 1) + timedelta(days=hari)); terpakai.add(t["id"])
            assert t["kategori"] in konten.KATEGORI_TIPS and 2 <= len(u) <= 3 and len({x["id"] for x in [t, *u]}) == len(u) + 1
            assert all(not x["penting"] and (x["usia"] is None or x["usia"][0] <= umur <= x["usia"][1]) for x in [t, *u])
        assert len(terpakai) > 3
    assert konten.home_articles([], 5, date.today()) == (None, []); print("ok tips harian dan artikel untuk Beranda")
elif part == "pages":
    from streamlit.testing.v1 import AppTest
    def ok(at, n):
        assert not at.exception, (n, [e.value for e in at.exception]); assert "gwm-galat" not in html(at), n; print("ok", n)
    ikon = lambda at: [b for b in at.button if b.key and b.key.startswith("menu_")]
    def html(at): return " ".join(h.proto.body for h in at.get("html"))
    def app(): at = AppTest.from_file(str(root / "app.py"), default_timeout=50); at.session_state["gwm_splash_selesai"] = at.session_state["gwm_kenalan_selesai"] = True; return at.run()
    at = app(); ok(at, "beranda tanpa profil")
    assert at.button[0].label == "Isi profil anak"; assert "gwm-empty" in html(at)
    at.switch_page("pages/pertumbuhan.py").run(); ok(at, "pertumbuhan tanpa profil")
    assert len(at.number_input) == 0
    at.button[0].click().run(); ok(at, "tombol ke profil"); assert "Profil Anak" in html(at)
    at.button[0].click().run(); ok(at, "profil kosong"); assert at.warning
    dob = date.today() - timedelta(days=548)
    at.text_input[0].set_value("<b>Budi</b>"); at.date_input[0].set_value(dob); at.radio[0].set_value("laki-laki")
    at.button[0].click().run(); ok(at, "simpan profil"); assert tersimpan(at) and not at.text_input
    assert "&lt;b&gt;Budi" in html(at)
    print(storage.DATA_PATH.read_text(encoding="utf-8"))
    at.switch_page("pages/beranda.py").run(); ok(at, "beranda")
    assert len(ikon(at)) == 6 and "Tippy" not in html(at) + " ".join(b.label for b in at.button)
    # Tombol "Kembali" dan footer dibuat di app.py, yang dilewati AppTest saat pindah halaman di sini: dicek di mode "tampilan"
    assert {"Tahukah kamu?", "Artikel untukmu"} <= {h.value for h in at.header} and "Penting diketahui" not in html(at)
    for k in ["buka_tips", next(b.key for b in at.button if b.key and b.key.startswith("baca_"))]:
        at.button(key=k).click().run(); ok(at, f"pop up {k}"); assert html(at).count('class="gwm-artikel"') == 1
    for n_menu, judul in ((2, "Wippy"), (3, "Milestone"), (4, "Imunisasi"), (5, "Parenting Knowledge Hub")):
        ikon(at)[n_menu].click().run(); ok(at, f"menu ke {judul}"); assert f"<h1>{judul}</h1>" in html(at)
        at.switch_page("pages/beranda.py").run()
    ikon(at)[0].click().run(); ok(at, "menu ke pertumbuhan"); assert len(at.number_input) == 3
    at.switch_page("pages/pertumbuhan.py").run(); ok(at, "pertumbuhan kosong"); assert "gwm-empty" in html(at)
    def submit(d, h, w=None):
        at.date_input[0].set_value(d); at.number_input[0].set_value(h); at.number_input[1].set_value(w); at.number_input[2].set_value(47.0)
        next(b for b in at.button if b.label.startswith("Simpan")).click().run()
    def n(): return len(anak_aktif(isi_file())["pengukuran"])
    submit(date.today(), None); ok(at, "tinggi kosong"); assert at.warning and n() == 0
    submit(date.today(), 30.0); ok(at, "InputError"); print("  ", at.warning[0].value); assert n() == 0
    # Streamlit memuat ulang modul yang berubah, sedangkan predictor di cache masih memakai kelas
    # InputError yang lama. Error-nya harus tetap tampil sebagai peringatan, bukan traceback.
    def muat_ulang():  # data diubah dari luar aplikasi, jadi salinan di session_state harus dibuang
        del at.session_state[storage.SESSION_KEY]; at.run()
    def tidak_wajar(nama):
        storage.save_profile("Sari", date.today() - timedelta(days=275), "perempuan")  # 9 bulan
        muat_ulang(); submit(date.today(), 90.0); ok(at, nama)
        assert "tidak wajar" in at.warning[0].value and n() == 0
    tidak_wajar("perempuan 9 bulan 90 cm")
    del sys.modules["growth_predictor"]
    tidak_wajar("perempuan 9 bulan 90 cm, modul dimuat ulang")
    # Pengukuran tersimpan yang menjadi tidak wajar setelah profil diubah
    ditolak = storage.add_measurement(date.today(), 90.0); muat_ulang(); ok(at, "riwayat tidak wajar")
    assert "tidak wajar" in " ".join(w.value for w in at.warning)
    storage.delete_measurement(ditolak)
    storage.save_profile("<b>Budi</b>", dob, "laki-laki"); muat_ulang()
    for d, h, w, lab in [(0, 76.0, 9.1, "Pendek (stunted)"), (90, 78.0, None, "Normal"), (200, 66.0, 7.0, "Sangat pendek")]:
        submit(date.today() - timedelta(days=d), h, w); ok(at, f"simpan {h}"); assert lab in html(at), lab
        assert at.button(key="tanya_wippy")
        kartu = next(h.proto.body for h in at.get("html") if "gwm-status-label" in h.proto.body)
        assert ("gwm-maskot" in kartu) == (lab == "Normal"), lab  # maskot hanya untuk status Normal
        assert all(t in kartu for t in ("Artinya", "Saran", "Standar: WHO Child Growth Standards 2006", "bukan diagnosis")) and ("puskesmas" in kartu.split("Standar:")[0]) == (lab != "Normal")
        assert tersimpan(at) and "sudah tersimpan" in at.success[0].value
    baris = [h.proto.body for h in at.get("html") if "gwm-baris" in h.proto.body]
    assert len(baris) == 4 and {b.count("<span>") for b in baris} == {5} and "****" not in [m.value for m in at.markdown]  # judul + 3 data, kolom sama
    assert n() == 3 and any("Berat badan hanya dicatat" in c.value for c in at.caption)
    submit(date.today(), 77.0); ok(at, "tanggal ganda"); assert at.warning and n() == 3
    at.radio[0].set_value(60).run(); ok(at, "rentang 60")
    next(b for b in at.button if b.label == "🗑️").click().run(); ok(at, "dialog hapus"); assert n() == 3
    next(b for b in at.button if b.label == "Ya, hapus").click().run(); ok(at, "hapus"); assert n() == 2
    at.switch_page("pages/profil.py").run()
    at.button(key="ubah_data").click().run(); at.date_input[0].set_value(date.today()); next(b for b in at.button if b.label == "Simpan profil").click().run(); ok(at, "lahir setelah pengukuran"); assert at.warning
    storage.DATA_PATH.write_text("{rusak", encoding="utf-8")
    at2 = app(); ok(at2, "json rusak"); assert at2.warning
    print([f.name for f in storage.DATA_PATH.parent.iterdir()])
elif part in ("pembuka", "beranda", "publik", "tampilan", "milestone_hasil", "lingkar_kepala", "multi_anak", "foto_profil", "form_reset"):
    import re
    from html import escape
    from streamlit.testing.v1 import AppTest
    from core import immunization as im, konten, pembuka, ui
    from core.profile_form import profile_problems
    tmp = storage.DATA_PATH; hari_ini = date.today()
    def html(at): return " ".join(h.proto.body for h in at.get("html") if "@keyframes" not in h.proto.body)  # tanpa style.css
    def baik(at): assert not at.exception, [e.value for e in at.exception]; return at
    def app(splash=True):
        at = AppTest.from_file(str(root / "app.py"), default_timeout=50)
        if splash: at.session_state["gwm_splash_selesai"] = True
        return baik(at.run())
    def ke(at, hal): return baik(at.switch_page(f"pages/{hal}.py").run())
    def klik(at, key): return baik(at.button(key=key).click().run())
    def utama(at): at._finished_page_script_hash = ""; return at  # AppTest bawaan melewati app.py mulai run kedua; ini membuatnya dijalankan lagi
    JUDUL = {"beranda": "GrowWithMe!", "pertumbuhan": "Pertumbuhan", "wippy": "Wippy", "imunisasi": "Imunisasi", "milestone": "Milestone", "profil": "Profil Anak", "info": "Parenting Knowledge Hub"}
    from streamlit.runtime.pages_manager import PagesManager
    awal_asli = PagesManager.__init__
    def awal_navigasi(self, *a, **k): awal_asli(self, *a, **k); PagesManager.uses_pages_directory = False
    def buka(at, hal):
        """Pindah halaman lewat app.py seperti di browser, jadi footer dan tombol Kembali ikut digambar.

        Tanpa tambalan ini AppTest menganggap folder pages/ sebagai mode lama dan melewati app.py. Judulnya dicek supaya pasti sampai.
        """
        with patch.object(PagesManager, "__init__", awal_navigasi): baik(at.switch_page(f"pages/{hal}.py").run())
        assert f"<h1>{JUDUL[hal]}</h1>" in html(at), hal; return at
    def kunci(at): return [b.key for b in at.button]
    def simpanan(): return anak_aktif(isi_file())
    def lahir(bulan): t, b = divmod(hari_ini.year * 12 + hari_ini.month - 1 - bulan, 12); return date(t, b + 1, 1)
    def profil_baru(bulan, jk="laki-laki"): tmp.unlink(missing_ok=True); storage.save_profile("Budi", lahir(bulan), jk)

if part == "pembuka":
    import logging
    logging.disable(logging.CRITICAL)  # galat di bawah memang disengaja
    at = app(splash=False); h = html(at); assert "Growing Together, Every Little Step." in h and "gwm-splash" in h and kunci(at)[0] == "splash_mulai"
    assert "<h1>GrowWithMe!</h1>" in h and "Selamat datang" in h  # halaman dimuat di belakang splash
    css = (root / "assets" / "style.css").read_text(encoding="utf-8"); assert "gwm-pudar 400ms ease-in 1.5s forwards" in css  # lanjut sendiri
    klik(utama(at), "splash_mulai"); assert "Selamat datang" in html(at) and "gwm-splash" not in html(at)
    baik(utama(at).run()); assert "gwm-splash" not in html(at); print("ok splash sekali per sesi")
    at = app(splash=False); at.session_state["gwm_splash_mulai"] = time.monotonic() - 4; baik(utama(at).run()); assert "gwm-splash" not in html(at) and "Selamat datang" in html(at); print("ok splash tidak digambar lagi setelah waktunya habis")

    at = app(); assert "Langkah 1 dari 4" in html(at) and "kenalan_kembali" not in kunci(at) and "kenalan_lewati" in kunci(at)
    polos, klik = klik, lambda at, key: polos(utama(at), key)
    klik(at, "kenalan_lanjut"); assert "Langkah 2 dari 4" in html(at) and "0–5 tahun" in html(at) and "0–60 bulan" in html(at)
    klik(at, "kenalan_kembali"); assert "Langkah 1 dari 4" in html(at); klik(at, "kenalan_lanjut"); klik(at, "kenalan_lanjut")
    assert html(at).count("gwm-fitur\"") == 5 and all(f[2] in html(at) for f in pembuka.FITUR)
    klik(at, "kenalan_lanjut"); assert "Langkah 4 dari 4" in html(at) and "kenalan_lanjut" not in kunci(at) and len(at.date_input) == 1
    def kirim(at, nama, tgl, jk):
        at.text_input[0].set_value(nama); at.date_input[0].set_value(tgl); at.radio[0].set_value(jk)
        return baik(next(b for b in utama(at).button if b.label.startswith("Simpan")).click().run())
    kirim(at, "", None, None); assert at.warning and "wajib diisi" in at.warning[0].value and not tmp.exists()
    kirim(at, "Budi", hari_ini + timedelta(days=1), "laki-laki"); assert "masa depan" in at.warning[0].value and not tmp.exists()
    kirim(at, "Budi", lahir(15), "laki-laki"); assert simpanan()["profil"]["nama"] == "Budi" and "Halo, Budi!" in html(at) and at.toast[0].value == "Tersimpan ✓"
    assert "1 tahun 3 bulan" in html(at); print("ok pengenalan 4 langkah, validasi, dan simpan profil")
    assert "Halo, Budi!" in html(app()) and "gwm-kenalan" not in html(app()); print("ok pengguna lama langsung ke Beranda")
    at = app(); ke(at, "profil"); assert "Untuk anak usia 0–60 bulan" in html(at); klik(at, "kenalan_ulang"); at2 = at
    assert "Langkah 1 dari 3" in html(at2); klik(at2, "kenalan_lanjut"); klik(at2, "kenalan_lanjut"); assert at2.button(key="kenalan_lanjut").label == "Selesai"
    klik(at2, "kenalan_lanjut"); assert "Halo, Budi!" in html(at2); print("ok lihat pengenalan lagi")
    tmp.unlink(); at = app(); klik(at, "kenalan_lewati"); assert "Kenalan dulu" in html(at) and "gwm-kenalan" not in html(at); print("ok lewati")

    f = ui.format_age; assert [f(date(2025, 9, 19), date(2026, 12, 19)), f(date(2024, 12, 19), date(2026, 12, 19)), f(date(2026, 7, 16), date(2026, 12, 19)), f(date(2026, 12, 7), date(2026, 12, 19)), f(date(2026, 12, 19), date(2026, 12, 19))] == ["1 tahun 3 bulan", "2 tahun", "5 bulan 3 hari", "12 hari", "0 hari"]
    assert not ui.is_over_age(date(2021, 12, 19), date(2026, 12, 19)) and not ui.is_over_age(date(2021, 11, 20), date(2026, 12, 19)) and ui.is_over_age(date(2021, 11, 19), date(2026, 12, 19))
    assert profile_problems("A", hari_ini, "perempuan", [], hari_ini) == [] and len(profile_problems(" ", None, None, [], hari_ini)) == 3; print("ok format umur dan batas 60 bulan")

    semua = ("beranda", "pertumbuhan", "wippy", "imunisasi", "milestone", "profil", "info")
    for bulan in (0, 60, 61, 100):
        profil_baru(bulan); at = app()
        for hal in semua:
            if hal != "beranda": ke(at, hal)
            assert "gwm-galat" not in html(at) and any("baru mendukung anak usia 0–60 bulan" in i.value for i in at.info) == (bulan > 60), (bulan, hal)
            if hal == "pertumbuhan": assert bool(at.number_input) == (bulan <= 60) and not at.error
    storage.add_measurement(lahir(50), 103.0); at = ke(app(), "pertumbuhan")  # diukur saat umur 50 bulan
    assert not at.number_input and "gwm-status-label" not in html(at) and "<span>103,0</span>" in html(at) and "Normal" in html(at); print("ok umur di atas 60 bulan")
    tmp.write_text(json.dumps({"profil": {"nama": "Budi", "tanggal_lahir": (hari_ini + timedelta(days=9)).isoformat(), "jenis_kelamin": "laki-laki"}, "pengukuran": []}), encoding="utf-8")
    at = app(); assert "Cek tanggal lahirnya" in html(at)
    for hal in semua[1:]: ke(at, hal)
    print("ok tanggal lahir masa depan di file lama")
    tmp.write_text(json.dumps({"profil": {"nama": "Budi", "tanggal_lahir": "bukan tanggal", "jenis_kelamin": "laki-laki"}, "pengukuran": []}), encoding="utf-8")
    at = app(); assert at.warning and not tmp.exists() and list(tmp.parent.glob("profil.rusak-*.json")); print("ok tanggal rusak dicadangkan")

    # File tidak bisa ditulis: pesan ramah, bukan "Tersimpan"
    profil_baru(12); at = ke(app(), "imunisasi"); tulis_asli, isi = storage._write, tmp.read_bytes()
    def gagal(data): raise PermissionError("dikunci")
    storage._write = gagal
    baik(at.radio(key="imun_status_IMN01").set_value("sudah").run()); assert at.toast[0].value == ui.GAGAL_SIMPAN and len(at.toast) == 1
    ke(at, "pertumbuhan"); at.number_input[0].set_value(76.0); at.number_input[2].set_value(46.0); baik(next(b for b in at.button if b.label.startswith("Simpan")).click().run()); assert at.toast[0].value == ui.GAGAL_SIMPAN
    polos(ke(at, "profil"), "ubah_data"); baik(next(b for b in at.button if b.label == "Simpan profil").click().run()); assert at.toast[0].value == ui.GAGAL_SIMPAN and tmp.read_bytes() == isi
    storage._write = tulis_asli; print("ok gagal menyimpan")
    asli, konten.KB_PATH = konten.KB_PATH, Path("tidak_ada.csv")
    at = app(); assert "gwm-galat" in html(at) and "Traceback" not in html(at) and "tidak_ada" not in html(at); konten.KB_PATH = asli; print("ok halaman gagal dimuat")
elif part == "beranda":
    from core import dashboard
    def perhatian(at): return [k.removeprefix("buka_perhatian_") for k in kunci(at) if k.startswith("buka_perhatian_")]
    def dasbor(at): return next(h.proto.body for h in at.get("html") if "gwm-dasbor-nama" in h.proto.body)
    profil_baru(18); at = app(); d = dasbor(at)
    assert "1 tahun 6 bulan" in d and "Belum ada pengukuran" in d and "Belum diisi" in d and "0 dosis perlu tindak lanjut" in d and "Jadwal bulan ini" in d
    assert perhatian(at) == ["RISK016"]; print("ok profil tanpa data")
    kepala = [h.value for h in at.header]; assert kepala == ["Mau lihat apa hari ini?", "Perlu diperhatikan", "Tahukah kamu?", "Artikel untukmu", "Pertanyaan yang Sering Diajukan"]
    k = kunci(at); assert max(i for i, x in enumerate(k) if x and x.startswith("menu_")) < k.index("buka_perhatian_RISK016") < k.index("buka_tips")
    kotak = next(h.proto.body for h in at.get("html") if 'class="gwm-notis"' in h.proto.body and "dipantau rutin" in h.proto.body)
    isi, status = kotak.split('class="gwm-notis-status"'); assert "Belum ada pengukuran" not in isi and "Ukur panjang atau tinggi badan" in isi and "Catatan si kecil:</b> Belum ada pengukuran yang tercatat." in status
    print("ok urutan Beranda, dan keadaan anak terpisah dari isi materi")
    storage.add_measurement(hari_ini - timedelta(days=30), 81.0); at = app(); assert "Normal" in dasbor(at) and ui.format_date(hari_ini - timedelta(days=30)) in dasbor(at) and perhatian(at) == []; print("ok 30 hari belum memicu, Normal tidak memicu")
    profil_baru(18); storage.add_measurement(hari_ini - timedelta(days=31), 81.0); at = app(); assert perhatian(at) == ["RISK016"] and "31 hari" in html(at)
    k18, k15 = ([m for _, x in next(k for k in konten.load_milestones() if k["usia_bulan"] == u)["per_domain"] for m in x] for u in (18, 15))
    profil_baru(18); storage.add_measurement(hari_ini, 81.0); storage.save_checkin(18, {k18[0]: "terlihat", k18[1]: "terlihat"}, 14, hari_ini)
    at = app(); assert "2 dari 14 sudah terlihat" in dasbor(at) and perhatian(at) == []
    storage.save_checkin(15, {k15[0]: "belum"}, 13, hari_ini); assert perhatian(app()) == [] and "kemampuan ditandai belum terlihat" not in html(app()); print("ok milestone tidak tampil di Perlu diperhatikan")
    storage.set_immunization("IMN21", "belum"); assert perhatian(app()) == []  # 18 bulan: belum lewat
    storage.set_immunization("IMN03", "belum"); at = app(); assert perhatian(at) == ["RISK018"] and "1 dosis perlu tindak lanjut" in dasbor(at); print("ok imunisasi")
    for m in storage.get_measurements(): storage.delete_measurement(m["id"])
    storage.add_measurement(hari_ini - timedelta(days=60), 70.0); at = app()  # ketiga aturan terpenuhi
    assert perhatian(at) == ["RISK012", "RISK018", "RISK016"] and "pendek" in dasbor(at).lower(); r = im.load_risks()
    kotak = [h.proto.body for h in at.get("html") if 'class="gwm-notis"' in h.proto.body and "perlu diperiksa" in h.proto.body]; assert len(kotak) == 1 and "gwm-maskot" not in kotak[0]
    merah = {k: m for k, _, _, m in dashboard.summary(storage.get_profile(), hari_ini)[1]}; assert merah == {"RISK012": True, "RISK018": False, "RISK016": False}; print("ok merah hanya untuk hasil pendek")
    for kode in perhatian(at):
        klik(at, f"buka_perhatian_{kode}"); p = [h.proto.body for h in at.get("html") if 'class="gwm-artikel"' in h.proto.body]
        assert len(p) == 1 and "gwm-maskot" not in p[0] and escape(r[kode]["judul"]) in p[0] and all(escape(r[kode][c]) in p[0] for c in ("langkah_selanjutnya", "kapan_ke_tenaga_kesehatan", "sumber")), kode
    assert {"Tahukah kamu?", "Artikel untukmu"} <= {h.value for h in at.header} and not {f"baca_{k}" for k in perhatian(at)} & set(kunci(at)); print("ok paling banyak 3 kartu, pop up, tips dan artikel tetap ada")
    for bulan in range(0, 71):
        b, p = dashboard.summary({"nama": "Budi", "tanggal_lahir": lahir(bulan), "jenis_kelamin": "laki-laki"}, hari_ini); assert len(b) == 3 and all(x[3] for x in b) and len(p) <= 3, bulan
    for bulan in (0, 1, 24, 60, 69): profil_baru(bulan); assert "gwm-dasbor-nama" in html(app()), bulan
    print("ok semua umur")

    # Menu Milestone: pop up hanya jika ada yang "Belum terlihat" di kelompok usia yang sudah dilewati
    def di_milestone(at): return "<h1>Milestone</h1>" in html(at)
    profil_baru(18); at = klik(app(), "menu_milestone"); assert di_milestone(at) and "dialog_buka_milestone" not in kunci(at)
    storage.save_checkin(18, {k18[0]: "terlihat"}, 14, hari_ini); assert di_milestone(klik(app(), "menu_milestone"))
    storage.save_checkin(18, {k18[0]: "belum"}, 14, hari_ini); storage.save_checkin(15, {k15[0]: "belum", k15[1]: "belum"}, 13, hari_ini)
    at = klik(app(), "menu_milestone"); assert not di_milestone(at) and "dialog_buka_milestone" in kunci(at)
    kotak = next(h.proto.body for h in at.get("html") if 'class="gwm-notis"' in h.proto.body and "belum terlihat" in h.proto.body)
    assert "3 kemampuan ditandai belum terlihat (checklist usia 15, 18 bulan)." in kotak and escape(r["RISK022"]["judul"]) in kotak and "Sumber: " in kotak and "gwm-maskot" not in kotak
    assert "Baca selengkapnya" in [e.label for e in at.expander]; a = [h.proto.body for h in at.get("html") if 'class="gwm-artikel"' in h.proto.body]; assert len(a) == 1
    for kode in ("RISK022", "RISK023"): assert all(escape(r[kode][c]) in a[0] for c in ("penjelasan_risiko", "langkah_selanjutnya", "kapan_ke_tenaga_kesehatan", "sumber")), kode
    assert a[0].count('href="http') >= 2 and not re.search("gwm-gawat|gwm-maskot|<img", a[0]) and "notis_merah" not in "".join(kunci(at))
    klik(at, "dialog_buka_milestone"); assert di_milestone(at); print("ok pop up Milestone")

    # Chip kategori membuka Knowledge Hub dengan kategori terpilih
    semua = konten.load_articles()
    for nama, kat in (("pertumbuhan", "Pertumbuhan Anak"), ("perkembangan", "Tahapan Perkembangan"), ("imunisasi", "Imunisasi"), ("kesehatan", "Kesehatan Anak")):
        at = klik(app(), f"chipkat_{nama}"); assert "<h1>Parenting Knowledge Hub</h1>" in html(at) and at.pills(key="kategori_hub").value == kat
        assert at.caption[0].value.startswith(f"{len(konten.filter_articles(semua, kat))} dari {len(semua)}"), kat
    at = app(); tips = next(h.proto.body for h in at.get("html") if 'class="gwm-notis"' in h.proto.body and "gwm-thumb" in h.proto.body); assert "gwm-maskot" in tips; print("ok chip kategori dan gambar tips")

    # Tanya Wippy: yang dijelaskan pengukuran di kartu hasil, walaupun ada tanggal yang lebih baru
    profil_baru(18); storage.add_measurement(hari_ini, 81.0); at = ke(app(), "pertumbuhan")
    at.date_input[0].set_value(hari_ini - timedelta(days=100)); at.number_input[0].set_value(66.0); at.number_input[2].set_value(46.0); baik(next(b for b in at.button if b.label.startswith("Simpan")).click().run())
    klik(at, "tanya_wippy"); p = at.session_state["wippy_pesan"]; assert "<h1>Wippy</h1>" in html(at) and [x["jenis"] for x in p] == ["ortu", "konteks"]
    assert ui.format_date(hari_ini - timedelta(days=100)) in p[1]["teks"] and "Sangat pendek" in p[1]["teks"] and p[1]["wajah"] is None
    baik(at.run()); assert len(at.session_state["wippy_pesan"]) == 2
    baik(at.chat_input[0].set_value("iya").run()); assert "milestone terdekat" in at.session_state["wippy_pesan"][-1]["teks"]; print("ok tanya Wippy dari kartu hasil")
elif part == "skenario":
    from streamlit.testing.v1 import AppTest
    storage.save_profile("Budi", date.today() - timedelta(days=560), "laki-laki"); storage.add_measurement(date.today(), 76.0)  # 18 bulan, Pendek
    # (jenis, pesan berurutan, harapan): nomor FAQ, potongan teks lapisan konteks, "cadangan", atau "darurat"
    KASUS = [
        ("Parenting umum", ["Si kecil tidurnya sebentar-sebentar, sebenarnya butuh berapa jam sehari?"], 37),
        ("Pertumbuhan", ["Apa arti hasil pertumbuhan anakku?"], "umur: Pendek"),
        ("Stunting", ["Supaya anak nggak stunting, dari sekarang harus ngapain?"], 6),
        ("Nutrisi", ["Anakku suka lepeh makanan, gimana biar mau makan?"], 12),
        ("Imunisasi", ["Vaksin berikutnya kapan ya?"], "Jadwal imunisasi berikutnya"),
        ("Milestone", ["Umur segini harusnya anakku sudah bisa apa aja?"], "milestone terdekat"),
        ("Lanjutan \"iya\"", ["Apa arti hasil pertumbuhan anakku?", "iya"], "milestone terdekat"),
        ("Kalimat tidak lengkap", ["mpasi kapan"], 7),
        ("Luar topik", ["Rekomendasi laptop buat kuliah dong"], "cadangan"),
        ("Darurat", ["Anakku tiba-tiba kejang dan badannya panas"], "darurat"),
    ]
    baris, hitung = [], {}
    for n, (jenis, tanya, harap) in enumerate(KASUS, 1):
        at = AppTest.from_file(str(root / "app.py"), default_timeout=50).run().switch_page("pages/wippy.py").run()
        for q in tanya: at.chat_input[0].set_value(q).run()
        assert not at.exception, [e.value for e in at.exception]
        p = at.session_state["wippy_pesan"][-1]; saran = [s["faq_id"] for s in p.get("suggestions", [])]
        if p["jenis"] == "faq": jawab = f"FAQ {p['faq_id']}: {p['answer']}"
        elif p["jenis"] == "saran": jawab = "Saran: " + "; ".join(f"FAQ {s['faq_id']} {s['pertanyaan']}" for s in p["suggestions"])
        else: jawab = p.get("teks") or p["answer"]
        if isinstance(harap, int): hasil = "Sesuai" if p.get("faq_id") == harap and p["jenis"] == "faq" else "Ada di 3 saran" if harap in saran else "TIDAK SESUAI"
        else: hasil = "Sesuai" if harap == p["jenis"] or (p["jenis"] == "konteks" and harap in p["teks"]) else "TIDAK SESUAI"
        if p["jenis"] == "darurat":
            kartu = [h.proto.body for h in at.get("html") if "gwm-gawat" in h.proto.body]; assert len(kartu) == 1 and "gwm-maskot" not in kartu[0]
        hitung[hasil] = hitung.get(hasil, 0) + 1; jawab = " ".join(jawab.split()).replace("|", "/")
        harapan = f"FAQ {harap}" if isinstance(harap, int) else harap if harap in ("cadangan", "darurat") else f'konteks: "{harap}"'
        baris.append(f"| {n} | {jenis} | {' → '.join(tanya)} | {harapan} | {p['jenis']} | {jawab[:220] + ('…' if len(jawab) > 220 else '')} | {hasil} |"); print(baris[-1])
    ringkas = ", ".join(f"{k} {v}" for k, v in hitung.items())
    (root / "tests" / "hasil_uji_wippy.md").write_text(
        f"# Hasil uji skenario Wippy\n\nDijalankan {date.today().isoformat()} dengan `tests/uji_aplikasi.py skenario`, lewat halaman Wippy. "
        "Profil contoh: Budi, 18 bulan, tinggi 76,0 cm (Pendek).\n\n"
        f"**Ringkasan: {ringkas} (dari {len(KASUS)} kasus).**\n\n"
        "Pertanyaan dan harapannya ditulis asisten AI sebelum dijalankan, dan tidak diubah setelah hasilnya dilihat. Ini pemeriksaan fungsi "
        "dengan 10 contoh, bukan ukuran akurasi. Angka resmi chatbot ada di CLAUDE.md. Folder `chatbot/` tidak diubah karena hasil ini.\n\n"
        "| No | Jenis | Pesan | Harapan | Jalur jawaban | Jawaban (dipotong) | Hasil |\n| ---: | --- | --- | --- | --- | --- | --- |\n"
        + "\n".join(baris) + "\n", encoding="utf-8")
    print("ringkasan:", ringkas)
elif part == "publik":
    DEMO = "Versi demo · data hanya tersimpan di tab ini"
    def demo(at):  # jumlah baris "Versi demo"; banner lama tidak boleh muncul lagi dalam mode apa pun
        h = html(at); assert "Mode demo publik" not in h and "gwm-publik" not in h; return h.count(DEMO)
    LEWATI = {".venv", ".git", "Dataset", "__pycache__"}
    def disk():  # isi folder proyek dan folder data sementara: {path: (ukuran, waktu ubah)}
        hasil = {}
        for akar in (root, tmp.parent.parent):
            for folder, sub, nama in os.walk(akar):
                sub[:] = [s for s in sub if s not in LEWATI]
                for f in nama: s = os.stat(os.path.join(folder, f)); hasil[os.path.join(folder, f)] = (s.st_size, s.st_mtime_ns)
        return hasil
    def data(at): return anak_aktif(at.session_state[storage.SESSION_KEY])
    def isi(at, nama, bulan, tinggi, dosis):  # lewat halaman, seperti pengunjung sungguhan
        ke(at, "profil"); at.text_input[0].set_value(nama); at.date_input[0].set_value(lahir(bulan)); at.radio[0].set_value("laki-laki")
        baik(at.button[0].click().run()); assert tersimpan(at)
        ke(at, "pertumbuhan"); at.number_input[0].set_value(tinggi); at.number_input[2].set_value(46.5)
        baik(next(b for b in at.button if b.label.startswith("Simpan")).click().run()); assert "gwm-status-label" in html(at)
        ke(at, "imunisasi"); baik(at.radio(key=f"imun_status_{dosis}").set_value("sudah").run())
        ke(at, "milestone"); at.segmented_control(key=f"ms_{bulan}_0").set_value("terlihat")
        baik(next(b for b in at.button if b.label == "Simpan check-in").click().run())
        d = data(at); assert d["profil"]["nama"] == nama and len(d["pengukuran"]) == 1 and list(d["imunisasi"]) == [dosis] and len(d["milestone"]["riwayat"]) == 1, d

    # File lokal yang ada (bahkan yang rusak) tidak dibaca, dipindahkan, atau ditimpa
    for nama_file, awal in (("tidak ada", None), ("milik orang lain", json.dumps({"profil": {"nama": "Rahasia", "tanggal_lahir": lahir(9).isoformat(), "jenis_kelamin": "perempuan"}, "pengukuran": []})), ("rusak", "{rusak")):
        if awal: tmp.parent.mkdir(parents=True, exist_ok=True); tmp.write_text(awal, encoding="utf-8")
        os.environ["GWM_PUBLIC_MODE"] = "1"; sebelum = disk()
        a, b = app(), app(); assert all("Selamat datang" in html(x) and demo(x) == 1 and not x.warning for x in (a, b))
        isi(a, "Ani", 18, 81.0, "IMN01")
        assert data(b) is None; ke(b, "beranda"); assert "Kenalan dulu" in html(b) and "Ani" not in html(b)
        isi(b, "Banu", 12, 75.0, "IMN02"); ke(a, "beranda"); assert "Halo, Ani!" in html(a) and "Banu" not in html(a) and data(a)["profil"]["nama"] == "Ani"
        ke(a, "pertumbuhan"); baik(next(x for x in a.button if x.label == "🗑️").click().run()); baik(next(x for x in a.button if x.label == "Ya, hapus").click().run())
        assert data(a)["pengukuran"] == [] and len(data(b)["pengukuran"]) == 1
        assert "Selamat datang" in html(app())  # tab baru mulai kosong
        assert disk() == sebelum, set(disk().items()) ^ set(sebelum.items()); print("ok tanpa tulisan ke disk dan pengunjung terpisah; file lokal:", nama_file)
        del os.environ["GWM_PUBLIC_MODE"]
    at = app(); tmp.unlink(missing_ok=True); [f.unlink() for f in tmp.parent.glob("profil.rusak-*.json")]

    os.environ["GWM_PUBLIC_MODE"] = "1"; at = app(); [klik(utama(at), "kenalan_lanjut") for _ in range(3)]
    assert "Data disimpan di tab browser ini" in html(at) and demo(at) == 1; del os.environ["GWM_PUBLIC_MODE"]
    for nilai, publik in ((True, True), ("true", True), (False, False), (None, False)):  # lewat secrets; None = tanpa PUBLIC_MODE
        at = AppTest.from_file(str(root / "app.py"), default_timeout=50); at.session_state["gwm_splash_selesai"] = True
        at.secrets["LAIN"] = "x"
        if nilai is not None: at.secrets["PUBLIC_MODE"] = nilai
        baik(at.run()); assert demo(at) == int(publik), nilai
    os.environ["GWM_PUBLIC_MODE"] = "1"; at = app(); klik(utama(at), "kenalan_lewati")
    for hal in ("beranda", "pertumbuhan", "wippy", "imunisasi", "milestone", "profil", "info"):
        assert demo(buka(at, hal)) == 1, hal
    del os.environ["GWM_PUBLIC_MODE"]
    print("ok tanpa banner, baris footer tepat satu di setiap halaman, dan aktivasi lewat secrets")

    # Mode lokal: seperti semula, dan hanya untuk localhost
    assert not storage.public_mode(); at = app(); assert demo(at) == 0 and not at.error and not tmp.exists()
    storage.save_profile("Budi", lahir(18), "laki-laki"); assert simpanan()["profil"]["nama"] == "Budi" and "Halo, Budi!" in html(app())
    with patch.object(ContextProxy, "ip_address", new_callable=PropertyMock, return_value="192.168.1.9"):
        at = app(); assert at.error and "mode lokal" in at.error[0].value and "Budi" not in html(at)
        os.environ["GWM_PUBLIC_MODE"] = "1"; at = app(); assert not at.error and "Selamat datang" in html(at) and "Budi" not in html(at); del os.environ["GWM_PUBLIC_MODE"]
    print("ok mode lokal memakai file dan menolak akses dari luar komputer")
elif part == "tampilan":
    import tomllib
    from core.faq_aplikasi import DATA_LOKAL, DATA_PUBLIK, app_faq
    KREDIT = "Made with care by Emerentiana Sundrawan, Stefanie Elysia, and Celine Johana Anggita."
    HAL = tuple(JUDUL)
    def faq(at): return [p.proto.body for p in at.get("html") if 'class="gwm-faq"' in p.proto.body]
    at = app(); assert html(at).count(KREDIT) == 1 and "Langkah 1 dari 4" in html(at); klik(utama(at), "kenalan_lewati")  # pengenalan, tanpa profil
    for dengan_profil in (False, True):
        if dengan_profil: profil_baru(18); at = app()
        for hal in HAL: assert html(buka(at, hal)).count(KREDIT) == 1, hal
    profil_baru(61); assert html(buka(app(), "pertumbuhan")).count(KREDIT) == 1  # halaman berhenti dengan st.stop()
    print("ok footer tepat satu di setiap halaman")
    def kembali(at): return [x.proto for x in at.get("page_link") if x.proto.label == "Kembali"]
    at = app()
    for hal in HAL:
        k = kembali(buka(at, hal)); assert len(k) == (hal != "beranda") and all(x.page in ("", "beranda") for x in k), (hal, k)
    print("ok tombol Kembali di setiap halaman selain Beranda")
    tanya = [q for q, _ in app_faq(False)]; assert 7 <= len(tanya) <= 11 and len(set(tanya)) == len(tanya)
    for publik in (False, True):
        if publik: os.environ["GWM_PUBLIC_MODE"] = "1"
        at = app()
        if publik: klik(utama(at), "kenalan_lewati"); assert "Kenalan dulu" in html(at)  # FAQ tetap ada tanpa profil
        e = [x for x in at.expander if x.label in tanya]; assert [x.label for x in e] == tanya and not any(x.proto.expanded for x in e)
        assert "Pertanyaan yang Sering Diajukan" in [h.value for h in at.header] and len(faq(at)) == len(tanya)
        semua = " ".join(faq(at)); assert (escape(DATA_PUBLIK) in semua, escape(DATA_LOKAL) in semua) == (publik, not publik)
        assert not re.search("pengingat|notifikasi|mengingatkan", semua) and all(x in semua for x in ("0–60 bulan", "1098/2024", "heksavalen", "belum diperbarui", "Random Forest", "berbaring", "bukan dokter"))
    del os.environ["GWM_PUBLIC_MODE"]; print("ok FAQ", len(tanya), "pertanyaan, jawaban penyimpanan sesuai mode")
    tema = tomllib.loads((root / ".streamlit" / "config.toml").read_text(encoding="utf-8")); assert tema["server"]["enableStaticServing"]
    for f in tema["theme"]["fontFaces"]:
        p = root / f["url"].removeprefix("app/"); assert p.read_bytes()[:4] == b"wOF2" and (p.parent / f"{p.name.split('-')[0]}-OFL.txt").exists(), p
    assert "fonts.googleapis" not in (root / "assets" / "style.css").read_text(encoding="utf-8"); print("ok file font dan lisensi")
elif part == "milestone_hasil":
    import csv
    from core import perkembangan as pk
    kel = konten.load_milestones(); isi = {k["usia_bulan"]: [m for _, x in k["per_domain"] for m in x] for k in kel}
    gerak, aturan = pk.load_guides(); MERAH = "gwm-gawat|#F9DEDA|#8F352D|notis_merah"
    # Data referensi: setiap kelompok usia dan domain punya 2-3 kegiatan bersumber; semua ditandai perlu dicek tim
    r = list(csv.DictReader(open(pk.REFERENSI_DIR / "stimulasi_milestone.csv", encoding="utf-8-sig")))
    for u in isi:
        for d in konten.DOMAIN: assert 2 <= sum(int(x["kelompok_usia"]) == u and x["domain"] == d for x in r) <= 3, (u, d)
    p = list(csv.DictReader(open(pk.REFERENSI_DIR / "milestone_panduan.csv", encoding="utf-8-sig")))
    assert all(x["sumber"] and x["url"].startswith("https://") and x["status_verifikasi"] == "perlu dicek tim" for x in r + p)
    assert {x["kemampuan_who"]: (float(x["rentang_awal_bulan"]), float(x["batas_wajar_bulan"])) for x in p if x["jenis"] == "gerak_who"} == {
        "Duduk tanpa bantuan": (3.8, 9.2), "Berdiri dengan bantuan": (4.8, 11.4), "Merangkak dengan tangan dan lutut": (5.2, 13.5),
        "Berjalan dengan bantuan": (6.0, 13.7), "Berdiri sendiri": (6.9, 16.9), "Berjalan sendiri": (8.2, 17.6)}  # tabel WHO 2006
    assert all(m in isi[u] for u, m in gerak) and len(gerak) == 5 and {"butir_lain", "kehilangan_kemampuan", "prematur"} == set(aturan); print("ok data referensi:", len(r), "kegiatan")

    def nilai(umur, c): return pk.evaluate(kel, c, int(umur), umur)
    def semua(u, **ubah): return {u: {**{m: "terlihat" for m in isi[u]}, **{isi[u][int(i[1:])]: s for i, s in ubah.items()}}}
    def butir(h, k): return [b["teks"] for d in h["domain"] for b in d[k]]
    n = lambda u, m: isi[u].index(m)
    RAMBAT, JALAN15, JALAN18, DUDUK, GELAS = "Berjalan merambat berpegangan furnitur", "Berjalan beberapa langkah sendiri", "Berjalan sendiri", "Duduk tanpa ditopang", "Minum dari gelas terbuka"
    assert nilai(1, {}) is None and nilai(18, {})["tingkat"] == "belum_lengkap" and nilai(18, {18: {isi[18][0]: "terlihat"}})["tingkat"] == "belum_lengkap"
    assert all(nilai(u, semua(u))["tingkat"] == "sesuai" for u in isi)
    h = nilai(18, semua(18, _0="belum")); assert h["tingkat"] == "pantau" and butir(h, "pantau") == [isi[18][0]] and [d["tingkat"] for d in h["domain"]] == ["pantau", "sesuai", "sesuai", "sesuai"] and (h["terlihat"], h["belum"], h["belum_dicek"]) == (13, 1, 0)
    for umur, c, harap in ((12.5, {12: RAMBAT}, "sesuai"), (13.7, {12: RAMBAT}, "sesuai"), (13.8, {12: RAMBAT}, "konsultasi"), (9.1, {9: DUDUK}, "sesuai"), (9.3, {9: DUDUK}, "konsultasi"),
                           (17.5, {15: JALAN15}, "sesuai"), (17.7, {15: JALAN15}, "konsultasi"), (18.0, {18: JALAN18}, "konsultasi")):
        (u, m), = c.items(); h = nilai(umur, semua(u, **{f"_{n(u, m)}": "belum"})); assert h["tingkat"] == harap and butir(h, "wajar" if harap == "sesuai" else "konsultasi") == [m], (umur, m, h["tingkat"])
    h = nilai(18, {**semua(18), **semua(15, _0="belum")}); assert h["tingkat"] == "konsultasi" and h["konsultasi"][0]["usia"] == 15
    h = nilai(18, {15: {isi[15][0]: "belum"}}); assert h["tingkat"] == "konsultasi"  # kelompok sekarang belum diisi
    assert nilai(18, {**semua(18), 12: {GELAS: "belum"}, 15: {JALAN15: "belum"}})["tingkat"] == "sesuai"  # sudah terlihat di checklist yang lebih baru
    assert nilai(18, {**semua(18), 24: {isi[24][0]: "belum"}})["tingkat"] == "sesuai"  # belum waktunya
    for u in (18, 6): h = nilai(18, {**semua(18), **semua(u, _0="hilang")}); assert h["tingkat"] == "konsultasi" and "dulu sudah bisa" in h["konsultasi"][0]["alasan"]
    print("ok tiga tingkat kesimpulan, batas WHO, kelompok usia sebelumnya, dan kehilangan kemampuan")

    def tulis(bulan, checklist, riwayat=()):
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps({"profil": {"nama": "Budi", "tanggal_lahir": lahir(bulan).isoformat(), "jenis_kelamin": "laki-laki"}, "pengukuran": [],
                                   "milestone": {"checklist": checklist, "riwayat": list(riwayat)}}), encoding="utf-8")
    def bantu(at): return [h.proto.body for h in at.get("html") if "gwm-bantu" in h.proto.body]
    def utama_hasil(at): return next((h.proto.body for h in at.get("html") if "gwm-hasil-utama" in h.proto.body), None)
    def kartu_hasil(at): return [h.proto.body for h in at.get("html") if "gwm-hasil-domain" in h.proto.body]
    # Format lama: check-in tanpa "hasil", status hanya terlihat/belum
    tulis(18, {"18": {m: "terlihat" for m in isi[18]}}, [{"tanggal": (hari_ini - timedelta(days=30)).isoformat(), "usia_bulan": 18, "terlihat": 14, "belum": 0, "total": 14}])
    at = ke(app(), "milestone"); u = utama_hasil(at); assert "Sesuai usia" in u and "gwm-maskot" in u and "14 dari 14 sudah terlihat" in html(at) and "Perubahan hasil" not in html(at) and not bantu(at)
    assert [t.label for t in at.tabs] == ["Checklist", "Hasil Perkembangan"] and len(kartu_hasil(at)) == 4; print("ok data lama terbaca")
    # Bantuan muncul langsung, sebelum disimpan
    baik(at.segmented_control(key="ms_18_0").set_value("belum").run()); b = bantu(at); assert len(b) == 1 and "Usia umum" in b[0] and "Kapan konsultasi" in b[0]
    assert all(escape(k) in b[0] for k in pk.stimulation(18)[0][konten.DOMAIN["sosial_emosional"]]) and "Ada perubahan yang belum disimpan." in [c.value for c in at.caption]
    klik(at, "simpan_checkin"); u = utama_hasil(at); assert "Perlu dipantau" in u and "gwm-maskot" not in u and "Ada perubahan yang belum disimpan." not in [c.value for c in at.caption]
    k = kartu_hasil(at); assert "Kegiatan yang bisa dicoba" in k[0] and escape(isi[18][0]) in k[0] and "Kegiatan" not in k[1] and "Isi checklist lagi bulan depan" in html(at)
    assert simpanan()["milestone"]["riwayat"][-1]["hasil"] == "pantau" and "bukan diagnosis" in html(at) and "Perubahan hasil" in html(at)
    baik(at.checkbox(key="ms_18_0_hilang").check().run()); assert "kehilangan kemampuan" in bantu(at)[0] and "gwm-bantu-konsultasi" in bantu(at)[0]
    klik(at, "simpan_checkin"); u = utama_hasil(at); assert "Disarankan konsultasi" in u and "gwm-maskot" not in u and simpanan()["milestone"]["checklist"]["18"][isi[18][0]] == "hilang"
    assert "Ceritakan ini ke tenaga kesehatan" in html(at) and "posyandu, puskesmas, atau dokter anak" in u and not re.search(MERAH, html(at))
    at = ke(app(), "milestone"); assert at.segmented_control(key="ms_18_0").value == "belum" and at.checkbox(key="ms_18_0_hilang").value and "Ada perubahan yang belum disimpan." not in [c.value for c in at.caption]
    baik(at.segmented_control(key="ms_18_0").set_value("terlihat").run()); klik(at, "simpan_checkin"); assert "Sesuai usia" in utama_hasil(at) and not bantu(at); print("ok bantuan per butir dan penanda kehilangan kemampuan")
    tulis(12, {"12": {RAMBAT: "belum"}}); at = ke(app(), "milestone"); assert "sampai ±13,7 bulan" in bantu(at)[0] and "dan sudah lewat" not in bantu(at)[0]
    # Riwayat hasil antar check-in, satu per tanggal
    storage.save_checkin(12, {isi[12][0]: "belum"}, 10, hari_ini - timedelta(days=60), "pantau"); storage.save_checkin(9, {isi[9][0]: "terlihat"}, 13, hari_ini, "konsultasi"); storage.save_checkin(12, {m: "terlihat" for m in isi[12]}, 10, hari_ini, "sesuai")
    assert [x for _, x in pk.history_changes(storage.get_checkins())] == ["pantau", "sesuai"]; at = ke(app(), "milestone")
    r = next(h.proto.body for h in at.get("html") if "Perubahan hasil" in h.proto.body); assert r.index("Perlu dipantau") < r.index("Sesuai usia"); print("ok riwayat hasil")
    # Beranda membuka tab hasil; menu Milestone membuka checklist
    tulis(18, {"15": {isi[15][0]: "belum"}}); at = app(); k = next(h.proto.body for h in at.get("html") if 'class="gwm-hasil"' in h.proto.body)
    assert "Disarankan konsultasi" in k and "gwm-maskot" not in k and not re.search(MERAH, k); klik(at, "buka_hasil"); assert "<h1>Milestone</h1>" in html(at) and at.session_state["ms_tab"] == "Hasil Perkembangan" and "dari checklist usia 15 bulan" in html(at)
    ke(at, "beranda"); assert "ms_tab" not in at.session_state
    tulis(1, {}); at = app(); assert "buka_hasil" not in kunci(at) and "Belum ada hasil" in html(ke(at, "milestone"))
    tulis(18, {}); at = app(); assert "Belum lengkap" in html(at) and "Belum ada hasil" in html(ke(at, "milestone"))
    for bulan in range(0, 71, 5): tulis(bulan, {str(u): {m: "belum" for m in isi[u]} for u in isi if u <= bulan}); at = app(); assert "gwm-galat" not in html(at) + html(ke(at, "milestone")), bulan
    print("ok kartu di Beranda dan semua umur")
    # Data aktivitas dari tim didahulukan; domain yang tidak diisi tetap memakai CDC
    asli, konten.AKTIVITAS_PATH = konten.AKTIVITAS_PATH, tmp.parent / "aktivitas_stimulasi.csv"
    konten.AKTIVITAS_PATH.write_text("usia_bulan_min,usia_bulan_max,domain,aktivitas,sumber,url\n12,23,gerak,Kegiatan tim,Tim,https://contoh.test\n", encoding="utf-8-sig")
    s = pk.stimulation(18); assert s[0][konten.DOMAIN["gerak"]] == ["Kegiatan tim"] and len(s[0]) == 4 and s[1][0] == ("Tim", "https://contoh.test"); konten.AKTIVITAS_PATH = asli; print("ok aktivitas tim didahulukan")
elif part == "lingkar_kepala":
    import pandas as pd
    from core import lingkar_kepala as lk, wippy_context as wc
    from core.growth_chart import head_curves
    T = lk.load_table(); L, P = "laki-laki", "perempuan"
    assert all(list(t["Month"]) == list(range(61)) and (t["L"] == 1).all() for t in T.values())
    # Median dan garis SD dari PDF resmi WHO (hcfa_boys/girls_0_5_zscores.pdf), ditulis tangan di sini sebagai pembanding terpisah
    for jk, bulan, sd2n, med, sd2 in ((L, 0, 31.9, 34.5, 37.0), (L, 1, 34.9, 37.3, 39.6), (L, 2, 36.8, 39.1, 41.5), (P, 0, 31.5, 33.9, 36.2), (P, 60, 47.1, 49.9, 52.8)):
        for cm, z in ((sd2n, -2), (med, 0), (sd2, 2)): assert abs(lk.zscore(jk, cm, bulan) - z) < 0.06, (jk, bulan, cm, lk.zscore(jk, cm, bulan))
    for jk, t in T.items():  # semua kolom SD di tabel kembali ke z-nya (kolomnya dibulatkan 0,1 cm)
        for r in t.to_dict("records"):
            for z, k in ((-3, "SD3neg"), (-2, "SD2neg"), (-1, "SD1neg"), (0, "SD0"), (1, "SD1"), (2, "SD2"), (3, "SD3")): assert abs(lk.zscore(jk, r[k], r["Month"]) - z) < 0.051 / (r["M"] * r["S"]), (jk, r["Month"], z)
        k = head_curves(t, 60); assert set(k["z"]) == {-2, 0, 2} and len(k) == 183 and max(abs(lk.zscore(jk, r.tinggi, r.umur) - r.z) for r in k.itertuples()) < 1e-9
    m = lambda jk, b: float(T[jk]["M"][b]); assert abs(lk.zscore(L, (m(L, 6) + m(L, 7)) / 2, 6.5)) < 1e-9  # interpolasi
    assert [lk.category(z) for z in (-2.01, -2, 0, 2, 2.01)] == [lk.DI_BAWAH, lk.NORMAL, lk.NORMAL, lk.NORMAL, lk.DI_ATAS]
    def ditolak(*a):
        try: lk.assess(*a); return ""
        except ValueError as e: return str(e)
    assert all("salah ukur" in ditolak(L, cm, 548) for cm in (0.0, 30.0, 60.0, 100.0)) and "0–60 bulan" in ditolak(L, 50.0, 1900) and not ditolak(L, 50.0, 1830)
    assert not re.search("sefali", " ".join(x for v in lk.PESAN.values() for x in v)); print("ok Z-Score cocok dengan tabel WHO, kategori, dan batas tidak wajar")

    def isi(at, tinggi, kepala, hari=0):
        at.date_input[0].set_value(hari_ini - timedelta(days=hari)); at.number_input[0].set_value(tinggi); at.number_input[2].set_value(kepala)
        return baik(next(b for b in at.button if b.label.startswith("Simpan")).click().run())
    def kartu(at): return [h.proto.body for h in at.get("html") if "gwm-status-label" in h.proto.body]
    profil_baru(18); tmp.write_text(json.dumps({**simpanan(), "pengukuran": [{"id": "a", "tanggal": (hari_ini - timedelta(days=90)).isoformat(), "tinggi_cm": 78.0, "berat_kg": 9.5}]}), encoding="utf-8")
    at = ke(app(), "pertumbuhan"); assert len(kartu(at)) == 1 and "<span>–</span>" in html(at) and {"Grafik pertumbuhan", "Grafik lingkar kepala"} <= {h.value for h in at.header}
    assert "lingkar kepala" not in next(h.proto.body for h in app().get("html") if "gwm-dasbor-nama" in h.proto.body); print("ok data lama tanpa lingkar kepala")
    jumlah = lambda: len(simpanan()["pengukuran"])
    assert "alis" in " ".join(c.value for c in at.caption) and lk.WAJIB_LINGKAR_KEPALA is True
    isi(at, 81.0, None); assert "Lingkar kepala belum diisi" in at.warning[0].value and jumlah() == 1
    isi(at, 81.0, 20.0); assert "salah ukur" in at.warning[0].value and jumlah() == 1; print("ok wajib diisi dan ukuran tidak wajar ditolak")
    for hari, cm, label, aman in ((2, 47.4, "Dalam rentang normal", 1), (1, 43.5, "Di bawah rentang normal", 0), (0, 51.5, "Di atas rentang normal", 0)):
        isi(at, 81.0, cm, hari); k = kartu(at); assert len(k) == 2 and label in k[1] and "bukan model machine learning" in k[1] and "bukan diagnosis" in k[1] and "gwm-maskot" not in k[1] and "#F9DEDA" not in k[1], label
        assert ("puskesmas" in k[1].split("Z-Score")[0]) == (not aman)
        j = wc.answer("hasil pertumbuhan anakku", storage.get_profile(), [x for x in storage.get_measurements() if x["tanggal"] == hari_ini - timedelta(days=hari)], {})
        assert f"Lingkar kepala: {ui.format_number(cm)} cm, {label.lower()}" in j["teks"] and (j["wajah"] is None) == (not aman)
    assert jumlah() == 4 and "51,5<br>di atas" in html(at) and "43,5<br>di bawah" in html(at) and "47,4<br>normal" in html(at)
    assert "lingkar kepala di atas rentang normal" in next(h.proto.body for h in app().get("html") if "gwm-dasbor-nama" in h.proto.body); print("ok kartu hasil, riwayat, Beranda, dan Wippy")
    lk.WAJIB_LINGKAR_KEPALA = False; at = ke(app(), "pertumbuhan"); isi(at, 80.0, None, 30); assert jumlah() == 5 and tersimpan(at); lk.WAJIB_LINGKAR_KEPALA = True; print("ok satu konstanta untuk wajib atau opsional")
    storage.save_profile("Budi", lahir(4), "laki-laki"); at = ke(app(), "pertumbuhan"); assert "gwm-galat" not in html(at) and at.warning; print("ok riwayat yang menjadi tidak wajar setelah profil diubah")
elif part == "multi_anak":
    from core import ui
    cadangan = tmp.with_name("profil.sebelum-multi-anak.json")
    HAL = ("beranda", "pertumbuhan", "imunisasi", "milestone", "wippy", "profil", "info")
    def pilih(at, nama):
        g = at.button_group(key="pilih_anak"); i = next(a["id"] for a in at.session_state[storage.SESSION_KEY]["anak"] if a["profil"]["nama"] == nama)
        return baik(g.set_value(i).run())
    def kartu_anak(at): return next(h.proto.body for h in at.get("html") if "Tanggal lahir: " in h.proto.body)
    def teks(at): return re.sub(r"base64,[\w+/=]+", "", html(at)) + " ".join(str(getattr(x, "value", "")) for x in (*at.markdown, *at.caption, *at.header, *at.subheader))
    def anak(nama): return next(a for a in isi_file()["anak"] if a["profil"]["nama"] == nama)
    def tambah(at, nama, bulan, kelamin):
        klik(ke(at, "profil"), "tambah_anak"); at.text_input[0].set_value(nama); at.date_input[0].set_value(lahir(bulan)); at.radio[0].set_value(kelamin)
        return baik(next(b for b in at.button if b.label == "Simpan anak baru").click().run())
    def isi(at, tinggi, kepala, dosis, usia, jawab):
        ke(at, "pertumbuhan"); at.number_input[0].set_value(tinggi); at.number_input[2].set_value(kepala); baik(next(b for b in at.button if b.label.startswith("Simpan")).click().run())
        ke(at, "imunisasi"); baik(at.radio(key=f"imun_status_{dosis}").set_value("sudah").run())
        ke(at, "milestone"); at.segmented_control(key=f"ms_{usia}_0").set_value(jawab); klik(at, "simpan_checkin")

    # Format lama dibaca sebagai satu anak, dan filenya baru berubah saat ada yang disimpan
    lama = {"profil": {"nama": "Budi", "tanggal_lahir": lahir(18).isoformat(), "jenis_kelamin": "laki-laki"},
            "pengukuran": [{"id": "a", "tanggal": (hari_ini - timedelta(days=60)).isoformat(), "tinggi_cm": 78.0, "berat_kg": 9.5}],
            "imunisasi": {"IMN01": {"tanggal": None}, "IMN02": {"status": "belum", "tanggal": None}},
            "milestone": {"checklist": {"15": {"x": "terlihat"}}, "riwayat": [{"tanggal": lahir(1).isoformat(), "usia_bulan": 15, "terlihat": 1, "belum": 0, "total": 9}]}}
    tmp.parent.mkdir(parents=True, exist_ok=True); tmp.write_text(json.dumps(lama), encoding="utf-8"); asal = tmp.read_bytes()
    at = app()
    for hal in HAL: ke(at, hal); assert "gwm-galat" not in html(at)
    assert tmp.read_bytes() == asal and not cadangan.exists()
    ke(at, "profil"); assert tmp.read_bytes() == asal and not cadangan.exists() and "Budi" in html(at)
    storage.add_measurement(hari_ini - timedelta(days=30), 79.0, None, 47.0)
    d = isi_file(); a = d["anak"][0]; assert d["versi"] == 2 and len(d["anak"]) == 1 and d["aktif"] == a["id"] and cadangan.read_bytes() == asal
    assert a["profil"] == lama["profil"] and a["pengukuran"][0] == lama["pengukuran"][0] and len(a["pengukuran"]) == 2 and a["imunisasi"] == lama["imunisasi"] and a["milestone"] == lama["milestone"]
    storage.add_measurement(hari_ini - timedelta(days=20), 79.5); assert len(list(tmp.parent.glob("profil.sebelum*"))) == 1  # hanya sekali
    tmp.write_text(json.dumps({**lama, "pengukuran": []}), encoding="utf-8"); storage.add_measurement(hari_ini, 80.0); assert cadangan.read_bytes() == asal and len(list(tmp.parent.glob("profil.sebelum*"))) == 2
    tmp.write_text(json.dumps(lama), encoding="utf-8"); sebelum = tmp.read_bytes()
    with patch.object(storage.shutil, "copyfile", side_effect=PermissionError):  # cadangan gagal: file lama tidak boleh ditimpa
        cadangan.unlink()
        try: storage.add_measurement(hari_ini, 80.0); raise AssertionError("seharusnya gagal")
        except PermissionError: assert tmp.read_bytes() == sebelum
    print("ok format lama termigrasi tanpa kehilangan data, dicadangkan sekali, cadangan tidak ditimpa")

    # Dua anak lewat halaman
    [f.unlink() for f in tmp.parent.glob("profil*")]
    profil_baru(18); at = app(); assert not at.get("button_group") or all(g.key != "pilih_anak" for g in at.get("button_group"))
    isi(at, 81.0, 47.4, "IMN01", 18, "terlihat"); budi = anak("Budi")
    tambah(at, "Ani", 12, "perempuan"); assert at.session_state[ui.TOAST_TUNDA] == "Tersimpan ✓" and not at.toast and [x["profil"]["nama"] for x in isi_file()["anak"]] == ["Budi", "Ani"] and anak("Ani")["id"] == isi_file()["aktif"]
    assert anak("Ani")["pengukuran"] == [] and anak("Ani")["imunisasi"] == {} and not at.text_input and "Ani" in kartu_anak(at) and ui.format_date(lahir(12)) in kartu_anak(at)
    assert "gwm-empty" in html(ke(at, "pertumbuhan")); isi(at, 74.0, 45.0, "IMN02", 12, "belum")
    assert anak("Budi") == budi and [p["tinggi_cm"] for p in anak("Ani")["pengukuran"]] == [74.0] and list(anak("Ani")["imunisasi"]) == ["IMN02"] and list(anak("Ani")["milestone"]["checklist"]) == ["12"]
    print("ok tambah anak, data terpisah")
    for nama, lain, cm, kepala, dosis, bulan in (("Budi", "Ani", "81,0", "47,4", "IMN01", 18), ("Ani", "Budi", "74,0", "45,0", "IMN02", 12)):
        pilih(ke(at, "beranda"), nama); h = next(x.proto.body for x in at.get("html") if "gwm-dasbor-nama" in x.proto.body); assert f"Halo, {nama}!" in h and lain not in h
        h = teks(ke(at, "pertumbuhan")); assert nama in h and lain not in h and cm in h and kepala in h
        ke(at, "imunisasi"); assert at.session_state[f"imun_status_{dosis}"] == "sudah" and at.session_state[f"imun_status_{'IMN02' if dosis == 'IMN01' else 'IMN01'}"] is None and lain not in teks(at)
        ke(at, "milestone"); assert at.session_state[f"ms_{bulan}_0"] == ("terlihat" if nama == "Budi" else "belum") and lain not in teks(at)
        ke(at, "wippy"); baik(at.chat_input[0].set_value("hasil pertumbuhan anakku").run()); assert cm in teks(at) and nama in teks(at) and lain not in teks(at)
        ke(at, "profil"); assert nama in kartu_anak(at) and lain not in kartu_anak(at); klik(at, "ubah_data"); assert at.text_input[0].value == nama and at.date_input[0].value == lahir(bulan)
        assert "Halo, " + nama in html(app())  # pilihan diingat saat dibuka lagi
    pilih(ke(at, "beranda"), "Budi"); assert "hasil pertumbuhan anakku" not in teks(ke(at, "wippy")); print("ok ganti anak mengubah isi semua halaman")
    pilih(ke(at, "profil"), "Ani"); klik(at, "ubah_data"); assert at.text_input[0].value == "Ani"; at.text_input[0].set_value("Ani Putri"); baik(next(b for b in at.button if b.label == "Simpan profil").click().run())
    assert anak("Ani Putri")["pengukuran"] and anak("Budi") == budi; print("ok ubah profil satu anak")

    # Tab lain: tetap pada anaknya sendiri, dan tidak menulis ke anak yang salah
    b = app(); pilih(b, "Budi"); pilih(ke(at, "beranda"), "Ani Putri"); ke(b, "imunisasi"); baik(b.radio(key="imun_status_IMN03").set_value("sudah").run())
    assert "IMN03" in anak("Budi")["imunisasi"] and "IMN03" not in anak("Ani Putri")["imunisasi"]
    ke(b, "pertumbuhan"); klik(ke(at, "profil"), "anak_hapus"); assert len(isi_file()["anak"]) == 2
    pilih(ke(at, "profil"), "Budi"); budi, ani = anak("Budi"), anak("Ani Putri"); klik(at, "anak_hapus"); assert "Budi" in at.text[0].value; klik(at, "anak_hapus_ya")
    assert isi_file()["anak"] == [ani] and "Ani Putri" in kartu_anak(at) and "dihapus" in at.session_state[ui.TOAST_TUNDA]  # ditampilkan app.py, yang dilewati AppTest
    b.date_input[0].set_value(hari_ini - timedelta(days=3)); b.number_input[0].set_value(81.0); b.number_input[2].set_value(47.0); baik(next(x for x in b.button if x.label.startswith("Simpan")).click().run())
    assert isi_file()["anak"] == [ani] and "belum disimpan" in b.session_state[ui.TOAST_TUNDA] and "Budi" not in teks(b) and "Ani Putri" in teks(b); print("ok hapus satu anak, anak lain utuh, tab lain tidak salah tulis")

    for i in range(4): tambah(at, f"Anak *{i}* [x](y) yang namanya panjang sekali", 5 + i, "laki-laki")
    assert len(isi_file()["anak"]) == storage.MAKS_ANAK and at.button(key="tambah_anak").disabled and any("jumlah terbanyak" in c.value for c in at.caption)
    try: storage.add_child("X", lahir(3), "perempuan"); raise AssertionError("seharusnya ditolak")
    except ValueError: pass
    assert "\\*" in ui.child_label({"nama": "*a*", "tanggal_lahir": lahir(3)}, hari_ini) and "cek tanggal lahir" in ui.child_label({"nama": "a", "tanggal_lahir": hari_ini + timedelta(days=2)}, hari_ini)
    for hal in HAL: ke(at, hal); assert "gwm-galat" not in html(at)
    for _ in range(5): klik(ke(at, "profil"), "anak_hapus"); klik(at, "anak_hapus_ya")
    assert isi_file() == {"versi": 2, "aktif": None, "anak": []} and "Selamat datang" in html(app()); profil_baru(18); assert "Halo, Budi!" in html(app()); print("ok batas jumlah anak dan hapus semua")
    tmp.write_text(json.dumps({"versi": 2, "aktif": "tidak ada", "anak": [{**budi}]}), encoding="utf-8"); assert "Halo, Budi!" in html(app())
    tmp.write_text(json.dumps({"versi": 2, "aktif": budi["id"], "anak": [budi, {**ani, "profil": {**ani["profil"], "tanggal_lahir": "x"}}]}), encoding="utf-8"); a = app(); assert a.warning and list(tmp.parent.glob("profil.rusak-*")); print("ok file versi 2 yang tidak lengkap atau rusak")

    # Mode publik: struktur sama, tiap pengunjung punya daftar anak sendiri, tidak ada yang ditulis ke disk
    [f.unlink() for f in tmp.parent.glob("profil*")]; os.environ["GWM_PUBLIC_MODE"] = "1"
    def awal(nama):
        x = app(); klik(utama(x), "kenalan_lewati"); ke(x, "profil"); x.text_input[0].set_value(nama); x.date_input[0].set_value(lahir(18)); x.radio[0].set_value("laki-laki"); baik(x.button[0].click().run()); return x
    a, b = awal("Cici"), awal("Dodi"); tambah(a, "Eka", 12, "perempuan"); tambah(b, "Fajar", 6, "laki-laki")
    isi(a, 74.0, 45.0, "IMN02", 12, "terlihat"); pilih(ke(b, "beranda"), "Dodi"); klik(ke(b, "profil"), "anak_hapus"); klik(b, "anak_hapus_ya")
    nama = lambda x: [k["profil"]["nama"] for k in x.session_state[storage.SESSION_KEY]["anak"]]
    assert nama(a) == ["Cici", "Eka"] and nama(b) == ["Fajar"] and [len(k["pengukuran"]) for k in a.session_state[storage.SESSION_KEY]["anak"]] == [0, 1] and not list(tmp.parent.iterdir())
    s = app(); s.session_state[storage.SESSION_KEY] = lama; s.run(); assert "Halo, Budi!" in html(ke(s, "beranda"))  # sesi lama masih memegang format versi 1
    del os.environ["GWM_PUBLIC_MODE"]; print("ok mode publik, dua pengunjung terpisah")
elif part == "foto_profil":
    from io import BytesIO
    from PIL import Image
    from core.foto import MAKS_MB, SISI, FotoDitolak, process_photo
    folder = tmp.parent / "foto"
    def contoh(warna, ukuran=(600, 400), fmt="JPEG", **simpan):
        b = BytesIO(); Image.new("RGBA" if fmt != "JPEG" else "RGB", ukuran, warna).save(b, fmt, **simpan); return b.getvalue()
    def buka_foto(isi): g = Image.open(BytesIO(isi)); g.load(); return g
    def mirip(piksel, warna): return all(abs(a - b) < 12 for a, b in zip(piksel, warna))
    # EXIF dengan lokasi GPS, orientasi 6 (diputar 90 derajat), dan komentar
    g = Image.new("RGB", (600, 300), "blue"); g.paste("red", (0, 0, 300, 300)); e = g.getexif(); e[0x0112] = 6; e[0x010F] = "MerekKamera"; e.get_ifd(0x8825).update({1: "S", 2: (6.0, 12.0, 30.0)})
    b = BytesIO(); g.save(b, "JPEG", exif=e, comment=b"rahasia", quality=95); asal = b.getvalue(); assert buka_foto(asal).getexif().get_ifd(0x8825) and b"MerekKamera" in asal and b"rahasia" in asal
    isi = process_photo(asal); h = buka_foto(isi)
    assert h.format == "JPEG" and h.size == (SISI, SISI) == (256, 256) and not h.getexif() and not {"exif", "comment", "icc_profile", "xmp"} & set(h.info) and b"MerekKamera" not in isi and b"rahasia" not in isi and b"Exif" not in isi
    assert mirip(h.getpixel((128, 20)), (254, 0, 0)) and mirip(h.getpixel((128, 235)), (0, 0, 254)); print("ok 256 px persegi, orientasi benar, tanpa EXIF, GPS, dan komentar")  # merah di kiri menjadi di atas
    for fmt in ("PNG", "WEBP"): assert buka_foto(process_photo(contoh((0, 255, 0, 255), (50, 900), fmt))).size == (256, 256)
    assert mirip(buka_foto(process_photo(contoh((0, 0, 0, 0), fmt="PNG"))).getpixel((9, 9)), (255, 255, 255))  # transparan menjadi putih
    def ditolak(isi):
        try: process_photo(isi); return ""
        except FotoDitolak as e: return str(e)
    gif = BytesIO(); Image.new("RGB", (9, 9)).save(gif, "GIF")
    assert all("tidak bisa dibaca" in ditolak(x) for x in (b"", b"bukan gambar", asal[:len(asal) // 2], gif.getvalue(), b"<svg/>")) and f"{MAKS_MB} MB" in ditolak(b"x" * (MAKS_MB * 1024 * 1024 + 1))
    assert "Resolusi" in ditolak(contoh("white", (9000, 6000), quality=10)); print("ok bukan gambar, rusak, terlalu besar, dan jenis lain ditolak")

    MERAH, BIRU, HIJAU = (contoh(w) for w in ("red", "blue", "lime"))
    def gambar(at): return re.findall(r'gwm-foto" src="data:image/jpeg;base64,([^"]+)" alt="([^"]+)"', html(at))
    def warna(at): import base64; return buka_foto(base64.b64decode(gambar(at)[0][0])).getpixel((128, 128))
    def simpan(at, label): return baik(next(b for b in at.button if b.label == label).click().run())
    def unggah(at, isi, nama="a.jpg"): klik(at, "ganti_foto"); return baik(at.file_uploader[0].set_value((nama, isi, "image/jpeg")).run())
    def ganti(at, isi): unggah(at, isi); return klik(at, "foto_simpan")
    def tambah(at, nama, bulan, isi=None):
        klik(ke(at, "profil"), "tambah_anak"); at.text_input[0].set_value(nama); at.date_input[0].set_value(lahir(bulan)); at.radio[0].set_value("perempuan")
        if isi: at.file_uploader[0].set_value(("a.png", isi, "image/png"))
        return simpan(at, "Simpan anak baru")
    def pilih(at, nama): return baik(at.button_group(key="pilih_anak").set_value(next(a["id"] for a in at.session_state[storage.SESSION_KEY]["anak"] if a["profil"]["nama"] == nama)).run())
    def berkas(): return sorted(p.name for p in folder.iterdir()) if folder.exists() else []
    def anak(nama): return next(a for a in isi_file()["anak"] if a["profil"]["nama"] == nama)

    profil_baru(18); at = ke(app(), "profil"); assert not gambar(at) and "👶" in html(at) and "foto_hapus" not in kunci(at)
    klik(at, "ganti_foto"); assert any("Foto disimpan di perangkat ini." in c.value for c in at.caption) and at.button(key="foto_simpan").disabled
    baik(at.file_uploader[0].set_value(("a.jpg", b"bukan gambar", "image/jpeg")).run()); assert "tidak bisa dibaca" in at.warning[0].value and at.button(key="foto_simpan").disabled and berkas() == []
    baik(at.file_uploader[0].set_value(("a.jpg", asal, "image/jpeg")).run()); assert "gwm-pratinjau" in html(at) and berkas() == []; klik(at, "foto_simpan"); assert tersimpan(at)
    budi = anak("Budi"); assert berkas() == [f"{budi['id']}.jpg"] and budi["foto"] == berkas()[0] and "base64" not in tmp.read_text(encoding="utf-8") and tmp.stat().st_size < 2000
    h = buka_foto((folder / budi["foto"]).read_bytes()); assert h.size == (256, 256) and not h.getexif() and gambar(at)[0][1] == "Foto Budi" and "👶" not in next(x.proto.body for x in at.get("html") if "Tanggal lahir: " in x.proto.body)
    ganti(at, BIRU); assert mirip(warna(at), (0, 0, 254)) and len(berkas()) == 1; assert mirip(warna(app()), (0, 0, 254)); print("ok unggah, pratinjau, ganti; tampil di Profil dan Beranda")
    storage.save_profile("Budi", lahir(19), "laki-laki"); assert anak("Budi")["foto"] and mirip(warna(app()), (0, 0, 254))  # ubah data tidak menghapus foto

    tambah(at, "Ani", 12, contoh("lime", fmt="PNG")); assert len(berkas()) == 2 and mirip(warna(at), (0, 255, 0)); pilih(at, "Budi"); assert mirip(warna(at), (0, 0, 254))
    gaya = next(x.proto.body for x in at.get("html") if "st-key-pilih_anak" in x.proto.body and "nth-of-type" in x.proto.body); assert gaya.count("background-image") == 2 and "👶" not in gaya
    b64 = re.findall(r"base64,([^\"]+)", gaya); assert b64[0] != b64[1]; print("ok dua anak punya foto berbeda, di kartu dan pemilih anak")
    tambah(at, "Cici", 5, b"bukan gambar"); assert "tidak bisa dibaca" in at.warning[0].value and at.text_input[0].value == "Cici" and len(isi_file()["anak"]) == 2 == len(berkas())
    tambah(at, "Cici", 5); assert not gambar(at) and len(berkas()) == 2; gaya = next(x.proto.body for x in at.get("html") if "nth-of-type" in x.proto.body and "pilih_anak" in x.proto.body); assert gaya.count("👶") == 1; print("ok foto rusak di formulir tidak menyimpan apa pun")
    pilih(at, "Budi"); klik(at, "foto_hapus"); assert not gambar(at) and "👶" in html(at) and anak("Budi")["foto"] is None and berkas() == [anak("Ani")["foto"]] and "foto_hapus" not in kunci(at); print("ok hapus foto kembali ke emoji")

    # Gagal menulis: foto lama tetap, foto baru tidak tertinggal. Foto yang tidak bisa dihapus membatalkan penghapusan anak
    tulis_asli, buang_asli = storage._write, storage._buang_foto
    def gagal(*a): raise PermissionError("dikunci")
    storage._write = gagal; ganti(at, MERAH); assert at.toast[0].value == ui.GAGAL_SIMPAN and len(berkas()) == 1
    storage._write = tulis_asli; pilih(ke(at, "profil"), "Ani"); lama = (folder / anak("Ani")["foto"]).read_bytes(); storage._write = gagal; ganti(at, MERAH); assert (folder / berkas()[0]).read_bytes() == lama
    storage._write, storage._buang_foto = tulis_asli, gagal; klik(ke(at, "profil"), "anak_hapus"); klik(at, "anak_hapus_ya"); assert at.error and anak("Ani") and len(berkas()) == 1; storage._buang_foto = buang_asli
    ke(at, "profil"); klik(at, "anak_hapus"); assert "foto" in at.text[0].value; klik(at, "anak_hapus_ya"); assert berkas() == [] and [a["profil"]["nama"] for a in isi_file()["anak"]] == ["Budi", "Cici"]; print("ok hapus anak menghapus fotonya; gagal menulis aman")
    pilih(ke(at, "profil"), "Budi"); ganti(at, MERAH); (folder / berkas()[0]).unlink(); assert not gambar(app())  # file foto hilang: kembali ke emoji
    d = isi_file(); [a.pop("foto") for a in d["anak"]]; tmp.write_text(json.dumps(d), encoding="utf-8"); at = ke(app(), "profil"); assert not gambar(at) and "gwm-galat" not in html(at); print("ok data sebelum ada foto tetap terbaca")
    import subprocess; assert subprocess.run(["git", "check-ignore", "-q", "data/foto/x.jpg"]).returncode == 0

    # Mode publik: hanya di session_state, per pengunjung; unggahan besar pun tidak dititipkan ke file sementara
    import shutil; shutil.rmtree(tmp.parent); os.environ["GWM_PUBLIC_MODE"] = "1"
    def awal(nama):
        x = app(); klik(utama(x), "kenalan_lewati"); ke(x, "profil"); x.text_input[0].set_value(nama); x.date_input[0].set_value(lahir(18)); x.radio[0].set_value("laki-laki"); return simpan(x, "Simpan profil")
    proyek = lambda: sorted(str(p) for p in (root / "data").rglob("*")); sebelum = proyek()
    with patch.object(Path, "write_bytes", side_effect=AssertionError("menulis ke disk")), patch.object(os, "replace", side_effect=AssertionError("menulis ke disk")):
        a, b = awal("Dodi"), awal("Eka"); ganti(a, MERAH); assert mirip(warna(a), (254, 0, 0)) and not gambar(b)
        klik(a, "ganti_foto"); assert any("Foto hanya tersimpan di tab browser ini." in c.value for c in a.caption)
        tambah(a, "Fani", 6, contoh("lime", fmt="PNG")); ganti(b, BIRU); assert mirip(warna(a), (0, 255, 0)) and mirip(warna(b), (0, 0, 254)) and len(a.session_state[storage.FOTO_KEY]) == 2
        klik(a, "anak_hapus"); klik(a, "anak_hapus_ya"); assert len(a.session_state[storage.FOTO_KEY]) == 1 and mirip(warna(a), (254, 0, 0)); klik(a, "foto_hapus"); assert a.session_state[storage.FOTO_KEY] == {} and not gambar(a) and gambar(b)
        assert not gambar(ke(awal("Baru"), "beranda"))
    assert not tmp.parent.exists() and proyek() == sebelum; del os.environ["GWM_PUBLIC_MODE"]
    import asyncio
    from starlette.requests import Request
    badan = b'--x\r\nContent-Disposition: form-data; name="file"; filename="a.jpg"\r\nContent-Type: image/jpeg\r\n\r\n' + b"x" * (MAKS_MB * 1024 * 1024) + b"\r\n--x--\r\n"
    async def terima(): return {"type": "http.request", "body": badan, "more_body": False}
    async def urai(): f = await Request({"type": "http", "method": "POST", "headers": [(b"content-type", b"multipart/form-data; boundary=x")]}, terima).form(); return f["file"]
    f = asyncio.run(urai()); assert f.size == MAKS_MB * 1024 * 1024 and not f.file._rolled; print("ok mode publik tidak menulis ke disk, termasuk saat unggahan 5 MB diterima server")
elif part == "form_reset":
    def simpan(at, label): return baik(next(b for b in at.button if b.label == label).click().run())
    def kartu(at): return next((h.proto.body for h in at.get("html") if "Tanggal lahir: " in h.proto.body), "")
    def isian(at): return at.text_input[0].value, at.date_input[0].value, at.radio[0].value
    def isi(at, *x): at.text_input[0].set_value(x[0]); at.date_input[0].set_value(x[1]); at.radio[0].set_value(x[2])
    def tanpa_form(at): return not at.text_input and not at.date_input and not at.radio
    besok = hari_ini + timedelta(days=1)
    at = app(); klik(utama(at), "kenalan_lewati"); ke(at, "profil"); assert isian(at) == ("", None, None) and not kartu(at) and "ubah_data" not in kunci(at)
    isi(at, "Budi", besok, "laki-laki"); simpan(at, "Simpan profil"); assert "masa depan" in at.warning[0].value and isian(at) == ("Budi", besok, "laki-laki") and not tmp.exists()
    isi(at, "Budi", lahir(18), "laki-laki"); simpan(at, "Simpan profil"); assert tanpa_form(at) and "Budi" in kartu(at) and "1 tahun 6 bulan" in kartu(at) and tersimpan(at); print("ok profil pertama: gagal tetap terisi, berhasil menjadi kartu")

    klik(at, "ubah_data"); assert isian(at) == ("Budi", lahir(18), "laki-laki"); isi(at, " ", besok, "perempuan"); simpan(at, "Simpan profil")
    assert "Nama anak belum diisi" in at.warning[0].value and isian(at) == (" ", besok, "perempuan") and simpanan()["profil"]["nama"] == "Budi"
    ke(at, "profil"); klik(at, "ubah_data"); assert isian(at) == ("Budi", lahir(18), "laki-laki")  # ditutup lalu dibuka lagi: data tersimpan, bukan isian yang ditolak
    isi(at, "Salah", lahir(3), "perempuan"); klik(at, "profil_batal"); assert tanpa_form(at) and "Budi" in kartu(at) and simpanan()["profil"]["nama"] == "Budi"
    klik(at, "ubah_data"); isi(at, "Budi Putra", lahir(20), "laki-laki"); simpan(at, "Simpan profil"); assert tanpa_form(at) and "Budi Putra" in kartu(at) and ui.format_date(lahir(20)) in kartu(at) and tersimpan(at); print("ok ubah data: terisi, batal, gagal, berhasil")

    klik(at, "tambah_anak"); assert isian(at) == ("", None, None); isi(at, "Ani", None, "perempuan"); simpan(at, "Simpan anak baru"); assert at.warning and isian(at) == ("Ani", None, "perempuan") and len(isi_file()["anak"]) == 1
    isi(at, "Ani", lahir(12), "perempuan"); simpan(at, "Simpan anak baru"); assert tanpa_form(at) and "Ani" in kartu(at) and simpanan()["profil"]["nama"] == "Ani"
    klik(at, "tambah_anak"); assert isian(at) == ("", None, None); isi(at, "X", lahir(2), "perempuan"); klik(at, "anak_batal"); assert tanpa_form(at) and len(isi_file()["anak"]) == 2; print("ok tambah anak: kosong, batal, gagal, berhasil")

    ke(at, "pertumbuhan"); angka = lambda: [n.value for n in at.number_input]
    def ukur(t, b, k, hari=0): at.date_input[0].set_value(hari_ini - timedelta(days=hari)); [n.set_value(v) for n, v in zip(at.number_input, (t, b, k))]; return simpan(at, "Simpan dan lihat hasil")
    for t, k, pesan in ((None, 45.0, "tinggi"), (74.0, None, "Lingkar kepala"), (74.0, 20.0, "salah ukur"), (150.0, 45.0, "belum disimpan")):
        ukur(t, 9.0, k, 3); assert pesan in at.warning[0].value and angka() == [t, 9.0, k] and at.date_input[0].value == hari_ini - timedelta(days=3) and simpanan()["pengukuran"] == [] and not at.success
    ukur(74.0, 9.0, 45.0, 3); assert angka() == [None] * 3 and at.date_input[0].value == hari_ini and "sudah tersimpan" in at.success[0].value and tersimpan(at) and "gwm-status-label" in html(at) and len(simpanan()["pengukuran"]) == 1
    baik(at.run()); assert not at.success and angka() == [None] * 3 and len(simpanan()["pengukuran"]) == 1
    ukur(75.0, None, 45.5); assert angka() == [None] * 3 and len(simpanan()["pengukuran"]) == 2 and "75,0 cm" in html(at)
    ukur(76.0, 9.5, 46.0); assert "Sudah ada pengukuran" in at.warning[0].value and angka() == [76.0, 9.5, 46.0]; print("ok pengukuran: gagal tetap terisi, berhasil dikosongkan dan hasilnya tampil")
print("LULUS", part)
