"""DMD - Digital Microplastic Detector (versi Python online, memakai Streamlit).
Jalankan:  streamlit run app.py
"""
import csv
import hmac
import io
import math
import os

import streamlit as st

import bank
import dmd_core as core

st.set_page_config(page_title="DMD Digital Microplastic Detector", page_icon="🔬", layout="centered",
                   initial_sidebar_state="collapsed")

CSS = """
<style>
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stHeader"], [data-testid="stDecoration"]{display:none!important}
.stApp{background:radial-gradient(1200px 700px at 50% -10%,#0f4a52 0%,#0a2c3a 45%,#071a28 100%);}
.block-container{max-width:640px;padding-top:1.2rem}
html,body,[class*="css"],.stMarkdown,p,li,label{color:#E6F6F7}
h1,h2,h3,h4{color:#fff!important}
.hero{text-align:center;padding:10px 0 4px}
.lens{width:150px;height:150px;margin:0 auto 6px}
.logo{font-weight:800;font-size:92px;line-height:1;letter-spacing:.02em;margin:0;
 background:linear-gradient(120deg,#2EE6C5,#36C5F0 60%,#7aa8ff);-webkit-background-clip:text;background-clip:text;color:transparent!important;-webkit-text-fill-color:transparent}
.sub{letter-spacing:.32em;text-transform:uppercase;font-size:12.5px;color:#BFE9EC;margin:6px 0 10px}
.about{background:rgba(255,255,255,.06);border:1px solid rgba(160,230,235,.22);border-radius:16px;padding:14px 16px;font-size:14.5px;line-height:1.55}
.about h4{margin:0 0 6px}
.warn{color:#FFD9A8!important;font-size:12.5px}
.made{text-align:center;font-size:12.5px;color:#78A6AC;letter-spacing:.04em;margin-top:22px}
.stButton>button{border-radius:14px;font-weight:600}
.stButton>button[kind="primary"]{background:linear-gradient(120deg,#2EE6C5,#4DB8FF);color:#05202a;border:0}
.card{background:rgba(255,255,255,.06);border:1px solid rgba(160,230,235,.2);border-radius:14px;padding:12px 14px;margin:8px 0}
.big{font-size:44px;font-weight:800;line-height:1;color:#2EE6C5}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

LENS = """<svg class="lens" viewBox="0 0 160 160" aria-hidden="true"><defs><radialGradient id="g" cx="50%" cy="45%" r="60%">
<stop offset="0" stop-color="#0d5560"/><stop offset="1" stop-color="#06222c"/></radialGradient></defs>
<circle cx="80" cy="80" r="70" fill="url(#g)" stroke="#5fe0d0" stroke-width="3"/><circle cx="80" cy="80" r="46" fill="none" stroke="#5fe0d0" stroke-opacity=".3" stroke-dasharray="3 4"/>
<line x1="10" y1="80" x2="150" y2="80" stroke="#5fe0d0" stroke-opacity=".25"/><line x1="80" y1="10" x2="80" y2="150" stroke="#5fe0d0" stroke-opacity=".25"/>
<circle cx="58" cy="52" r="4" fill="#2EE6C5"/><rect x="92" y="60" width="9" height="9" fill="#FF8A5C" transform="rotate(30 96 64)"/>
<circle cx="104" cy="98" r="3.5" fill="#B7FF6A"/><path d="M44 96 q16 -14 34 -6" stroke="#FFD166" stroke-width="3" fill="none" stroke-linecap="round"/>
<line x1="84" y1="44" x2="112" y2="52" stroke="#36C5F0" stroke-width="3" stroke-linecap="round"/></svg>"""


# ---------- util ----------
def admin_password():
    try:
        v = st.secrets.get("ADMIN_PASSWORD")
    except Exception:
        v = None
    return v or os.environ.get("DMD_ADMIN_PASSWORD") or ""


def is_admin():
    pw = admin_password()
    given = st.session_state.get("admin_pw", "")
    return bool(pw) and hmac.compare_digest(given.encode(), pw.encode())


@st.cache_resource
def seed_bank():
    cfg = core.Cfg(mode=os.environ.get("DMD_BANK_MODE", "curk"), fov_mm=float(os.environ.get("DMD_BANK_FOV_MM", "3")))
    return bank.muat_dari_folder(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bank_data"), cfg)


@st.cache_data(show_spinner="Menganalisis foto...", max_entries=40)
def analisis_cached(data, mode, fov, minum):
    img = core.decode(data)
    if img is None:
        return None
    c = core.Cfg(mode=mode, fov_mm=fov, min_um=minum)
    h = core.analisis(img, c)
    h["tanda"] = core.gambar_tanda(img, h["partikel"])
    h["thumb"] = bank.buat_thumb(img)
    return h


def ss(k, v):
    if k not in st.session_state:
        st.session_state[k] = v
    return st.session_state[k]


def pindah(p):
    st.session_state.page = p


def ke_awal():
    st.session_state.ukey = st.session_state.get("ukey", 0) + 1
    st.session_state.foto = None
    st.session_state.ref_msg = ""
    st.session_state.page = "home"


ss("page", "home"); ss("ukey", 0); ss("foto", None); ss("fov_touched", False); ss("ref_msg", "")
ss("mode", "curk"); ss("fov", 3.0); ss("vol", 0.0); ss("filt", 0.0)
seed_bank()


def pengaturan():
    with st.expander("Pengaturan foto dan skala"):
        st.radio("Pewarna atau mode foto", list(core.MODES), key="mode", format_func=lambda k: core.MODES[k][0])
        st.number_input("Lebar bidang foto, sisi terpanjang (mm)", min_value=0.01, step=0.1, key="fov",
                        on_change=lambda: st.session_state.update(fov_touched=True),
                        help="Ukur dengan penggaris di bawah lensa. Nilai 3 mm hanya contoh dan menentukan ukuran partikel.")
        c1, c2 = st.columns(2)
        c1.number_input("Volume air disaring (mL)", min_value=0.0, step=10.0, key="vol")
        c2.number_input("Diameter saringan (mm)", min_value=0.0, step=1.0, key="filt")


# ---------- halaman utama ----------
def home():
    st.markdown(f'<div class="hero">{LENS}<h1 class="logo">DMD</h1><div class="sub">Digital Microplastic Detector</div></div>',
                unsafe_allow_html=True)
    st.markdown("""<div class="about"><h4>Apa itu DMD?</h4>
<p><b>Digital Microplastic Detector</b>: pendeteksi mikroplastik sederhana.</p>
<p>Potret sampel air yang sudah disaring dengan kamera HP. DMD menghitung partikel, mengukur panjangnya,
mengelompokkan bentuknya (serat, fragmen, film, pelet), menyebut warnanya, lalu memberi dugaan sumber dan jenis plastiknya.
Foto plastik yang jenisnya sudah diketahui bisa ditambahkan ke bank data bersama dan langsung dipakai sebagai pembanding oleh semua pengguna.</p>
<p class="warn">Hasilnya penapisan awal, bukan identifikasi pasti. Jenis plastik yang sebenarnya hanya bisa dipastikan dengan uji laboratorium (FTIR atau Raman).</p></div>""",
                unsafe_allow_html=True)
    st.write("")
    k = st.session_state.ukey
    t1, t2 = st.tabs(["📷 Ambil foto", "🖼️ Pilih dari galeri"])
    with t1:
        cam = st.camera_input("Potret sampel", key=f"cam{k}", label_visibility="collapsed")
    with t2:
        gal = st.file_uploader("Pilih foto", type=["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"], key=f"gal{k}",
                               label_visibility="collapsed")
    f = cam or gal
    if f is not None:
        st.session_state.foto = f.getvalue()
        st.session_state.page = "hasil"
        st.rerun()
    pengaturan()
    st.button(f"Bank data ({len(bank.daftar())})", on_click=pindah, args=("bank",), use_container_width=True)
    st.markdown('<div class="made">Made by Niki harjilah</div>', unsafe_allow_html=True)


# ---------- halaman hasil ----------
def hasil():
    st.button("← Kembali ke halaman utama", on_click=ke_awal, key="back_top")
    data = st.session_state.foto
    if not data:
        ke_awal(); st.rerun()
    h = analisis_cached(data, st.session_state.mode, float(st.session_state.fov), 10.0)
    if h is None:
        st.error("Foto tidak bisa dibuka. Coba foto lain (JPG atau PNG).")
        return
    P = h["partikel"]
    n = len(P)
    if not st.session_state.fov_touched:
        st.warning("Lebar bidang foto masih 3 mm (nilai contoh). Isi nilai sebenarnya di Pengaturan agar ukuran partikel benar.")
    pengaturan()
    st.image(h["tanda"], caption="Kotak berwarna menurut bentuk: " + ", ".join(core.NAMA[s] for s in core.SHAPES),
             use_container_width=True)
    if n == 0:
        st.info("Tidak ada partikel terdeteksi. Cek mode foto, pencahayaan, dan fokus.")
        st.button("← Kembali ke halaman utama", on_click=ke_awal, key="back_none")
        return

    L = [p["panjang_um"] for p in P]
    med = sorted(L)[n // 2] if n % 2 else (sorted(L)[n // 2 - 1] + sorted(L)[n // 2]) / 2
    a, b, c = st.columns(3)
    a.markdown(f'<div class="card"><div class="big">{n}</div>partikel</div>', unsafe_allow_html=True)
    b.markdown(f'<div class="card"><div class="big">{med:.0f}</div>median µm</div>', unsafe_allow_html=True)
    vol, filt = st.session_state.vol, st.session_state.filt
    if vol > 0 and filt > 0:
        konsentrasi = n / h["luas_mm2"] * (math.pi * (filt / 2) ** 2) / (vol / 1000.0)
        c.markdown(f'<div class="card"><div class="big">{konsentrasi:,.0f}</div>perkiraan / liter</div>', unsafe_allow_html=True)
    else:
        c.markdown('<div class="card"><div class="big">-</div>isi volume dan saringan</div>', unsafe_allow_html=True)
    kecil = sum(p["kecil"] for p in P) / n
    if kecil > 0.4:
        st.warning(f"{100 * kecil:.0f}% partikel lebih kecil dari 8 piksel, bentuknya kurang andal. Dekatkan kamera.")

    st.subheader("Spesifikasi")
    cs = {core.NAMA[s]: sum(p["bentuk"] == s for p in P) for s in core.SHAPES}
    st.markdown("**Bentuk**")
    st.bar_chart(cs, height=180)
    cw = {}
    for p in P:
        cw[p["warna"]] = cw.get(p["warna"], 0) + 1
    st.markdown("**Warna**" + ("" if st.session_state.mode == "bright" else " (warna pendar, bukan warna asli plastik)"))
    st.bar_chart(dict(sorted(cw.items(), key=lambda x: -x[1])), height=180)
    st.markdown(f"**Ukuran (sisi terpanjang)**: terkecil {min(L):.0f} µm · median {med:.0f} µm · terbesar {max(L):.0f} µm")
    st.bar_chart({nm: sum(lo <= x < hi for x in L) for lo, hi, nm in core.BINS}, height=160)

    st.subheader("Diagnosis jenis berdasarkan ciri")
    dg = core.diagnosis(P)
    top = dg["dominan"]
    st.markdown(f"Dominan **{core.NAMA[top].lower()}** ({100 * dg['share']:.0f}%), keyakinan **{dg['yakin']}**.")
    st.markdown(f"- Dugaan sumber: {core.KB[top][1]}\n- Polimer umum: {core.KB[top][2]}")
    for t in dg["catatan"]:
        st.warning(t)
    with st.expander("Ciri tiap bentuk"):
        for s in dg["urut"]:
            if dg["profil"]["fr"][s] > 0:
                st.markdown(f"**{core.NAMA[s]}**: ciri {core.KB[s][0]}; sumber umum {core.KB[s][1]}; polimer umum {core.KB[s][2]}")
    st.caption("Uji apung sederhana: mengapung di air tawar condong PE/PP; tenggelam condong PS/PET/PVC/nilon. "
               "Kepastian polimer hanya dari FTIR atau Raman.")

    B = bank.daftar()
    mt = core.cocokkan(dg["profil"], B)
    if mt and mt[0][0] >= 0.6:
        e = mt[0][1]
        st.success(f"Paling mirip di bank data: {e['name']}" + (f" ({e['polymer']})" if e["polymer"] else "")
                   + f", kemiripan {100 * mt[0][0]:.0f}%.")
    st.subheader("Kemiripan dengan bank data")
    if not B:
        st.info("Bank data masih kosong. Tambahkan foto referensi agar diagnosis bisa dibandingkan.")
    else:
        for sim, e in mt:
            cA, cB = st.columns([1, 4])
            if e["thumb"]:
                cA.image(e["thumb"], use_container_width=True)
            cB.markdown(f"**{e['name']}** · {e['polymer'] or 'jenis ?'}  \n{100 * sim:.0f}% mirip · {e['total']} partikel acuan")
            cB.progress(min(max(sim, 0.0), 1.0))
        st.caption("Kemiripan dari sebaran bentuk, ukuran, dan kebulatan. Bukan kepastian.")

    st.subheader("Jadikan foto ini referensi")
    if st.session_state.ref_msg:
        st.success(st.session_state.ref_msg)
    opsi = {"": "Referensi baru"}
    opsi.update({e["id"]: "Tambahkan ke: " + e["name"] for e in B})
    tid = st.selectbox("Simpan ke", list(opsi), format_func=lambda k: opsi[k], key="r_target")
    nm = st.text_input("Nama referensi", key="r_name", disabled=bool(tid), placeholder="mis. Kantong kresek hitam")
    pol = st.selectbox("Jenis plastik", core.POLIMER, key="r_pol", disabled=bool(tid))
    st.caption("Simpan hanya foto plastik yang jenisnya benar-benar kamu ketahui. Data ini dipakai semua pengguna.")
    if st.button("Simpan sebagai referensi", key="r_save"):
        try:
            bank.simpan(core.kompak(P), n, 1, h["thumb"], target_id=tid or None, nama=nm, polimer=pol,
                        mode=st.session_state.mode, fov=float(st.session_state.fov))
            st.session_state.ref_msg = "Tersimpan di bank bersama (terlihat semua pengguna)."
            st.rerun()
        except ValueError as ex:
            st.error(str(ex))

    with st.expander("Tabel partikel"):
        buf = io.StringIO()
        kol = ["id", "bentuk", "warna", "panjang_um", "lebar_um", "diameter_um", "rasio", "solidity"]
        w = csv.writer(buf)
        w.writerow(kol)
        for p in P:
            w.writerow([p["id"], p["bentuk"], p["warna"]] + [f"{p[k]:.2f}" for k in kol[3:]])
        st.dataframe([{k: (round(p[k], 2) if isinstance(p[k], float) else p[k]) for k in kol} for p in P], use_container_width=True)
        st.download_button("Unduh CSV", buf.getvalue(), "partikel.csv", "text/csv")
    st.button("← Kembali ke halaman utama", on_click=ke_awal, key="back_bottom", type="primary", use_container_width=True)


# ---------- halaman bank ----------
def halaman_bank():
    st.button("← Kembali ke halaman utama", on_click=ke_awal, key="back_b1")
    st.markdown("## Bank data")
    st.caption("Kumpulan foto referensi plastik yang jenisnya sudah diketahui. Siapa pun yang membuka DMD bisa menambahkan foto; "
               "foto langsung dianalisis, lalu dipakai sebagai pembanding oleh semua pengguna.")
    B = bank.daftar()

    st.subheader("Tambah referensi")
    fk = st.session_state.get("bank_fk", 0)
    files = st.file_uploader("Foto referensi (maksimal 8)", type=["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"],
                             accept_multiple_files=True, key=f"bfiles{fk}")
    c1, c2 = st.columns(2)
    mode = c1.selectbox("Pewarna atau mode", list(core.MODES), format_func=lambda k: core.MODES[k][0], key="b_mode")
    fov = c2.number_input("Lebar bidang foto (mm)", min_value=0.01, step=0.1, value=float(st.session_state.fov), key="b_fov")
    items, tot, foto, thumb = [], 0, 0, None
    for f in (files or [])[:8]:
        r = analisis_cached(f.getvalue(), mode, float(fov), 10.0)
        if r is None:
            st.error(f"{f.name}: tidak bisa dibuka.")
            continue
        a, b = st.columns([2, 3])
        a.image(r["tanda"], use_container_width=True)
        n = len(r["partikel"])
        if n:
            pr = core.profil(r["partikel"])
            b.markdown(f"**{f.name}**  \n{n} partikel · median {pr['medL']:.0f} µm  \n" +
                       " · ".join(f"{core.NAMA[s]} {100 * pr['fr'][s]:.0f}%" for s in core.SHAPES))
            items += core.kompak(r["partikel"]); tot += n; foto += 1
            thumb = thumb or r["thumb"]
        else:
            b.warning(f"{f.name}: tidak ada partikel terdeteksi.")
    if len(files or []) > 8:
        st.info("Hanya 8 foto pertama yang dianalisis.")
    if foto:
        opsi = {"": "Referensi baru"}
        opsi.update({e["id"]: "Tambahkan ke: " + e["name"] for e in B})
        tid = st.selectbox("Simpan ke", list(opsi), format_func=lambda k: opsi[k], key="b_target")
        nm = st.text_input("Nama", key="b_name", disabled=bool(tid), placeholder="mis. Kantong kresek hitam, hasil gunting")
        pol = st.selectbox("Jenis plastik", core.POLIMER, key="b_pol", disabled=bool(tid))
        note = st.text_input("Catatan (opsional)", key="b_note", disabled=bool(tid), placeholder="mis. digunting 1 mm, direndam kurkumin 24 jam")
        if st.button(f"Simpan {foto} foto ({tot} partikel) ke bank bersama", type="primary"):
            try:
                bank.simpan(items, tot, foto, thumb, target_id=tid or None, nama=nm, polimer=pol, catatan=note, mode=mode, fov=float(fov))
                st.session_state.bank_fk = fk + 1
                st.session_state.bank_msg = "Tersimpan. Mulai sekarang dipakai sebagai pembanding setiap kali ada yang memotret."
                st.rerun()
            except ValueError as ex:
                st.error(str(ex))
    if st.session_state.get("bank_msg"):
        st.success(st.session_state.pop("bank_msg"))

    st.subheader(f"Isi bank data ({len(B)})")
    if not B:
        st.info("Belum ada referensi.")
    for e in B:
        a, b = st.columns([1, 4])
        if e["thumb"]:
            a.image(e["thumb"], use_container_width=True)
        fr = e["profile"]["fr"]
        dom = max(core.SHAPES, key=lambda s: fr[s])
        b.markdown(f"**{e['name']}** · {e['polymer'] or 'jenis ?'}  \n{e['photos']} foto · {e['total']} partikel · dominan "
                   f"{core.NAMA[dom].lower()} · median {e['profile']['medL']:.0f} µm" + (f"  \n_{e['note']}_" if e["note"] else ""))
        if is_admin() and b.button("Hapus", key="del" + e["id"]):
            bank.hapus(e["id"])
            st.rerun()

    with st.expander("Admin: hapus entri, cadangan, dan pulihkan"):
        if not admin_password():
            st.info("Kata sandi admin belum diatur di server, jadi hapus dan pulihkan dinonaktifkan. Lihat README (bagian Admin).")
        else:
            st.text_input("Kata sandi admin", type="password", key="admin_pw")
            if st.session_state.get("admin_pw") and not is_admin():
                st.error("Kata sandi salah.")
        st.download_button("Unduh cadangan bank (JSON)", bank.ekspor_json(), "dmd-bank-data.json", "application/json")
        if is_admin():
            up = st.file_uploader("Pulihkan dari cadangan (JSON)", type=["json"], key="restore")
            if up is not None and st.button("Pulihkan"):
                try:
                    st.success(f"{bank.impor_json(up.getvalue().decode('utf-8'))} entri ditambahkan.")
                except Exception:
                    st.error("Berkas cadangan tidak valid.")
    st.button("← Kembali ke halaman utama", on_click=ke_awal, key="back_b2", type="primary", use_container_width=True)


{"home": home, "hasil": hasil, "bank": halaman_bank}[st.session_state.page]()
