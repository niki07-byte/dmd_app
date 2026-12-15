"""DMD inti: algoritma analisis foto (tanpa tampilan). Dipakai oleh app.py dan bank.py."""
import colorsys
import math
from dataclasses import dataclass

import cv2
import numpy as np

SHAPES = ["serat", "fragmen", "film", "pelet"]
NAMA = {"serat": "Serat", "fragmen": "Fragmen", "film": "Film / lembaran", "pelet": "Pelet / bulat"}
WARNA_RGB = {"serat": (54, 197, 240), "fragmen": (61, 220, 132), "film": (255, 184, 77), "pelet": (255, 111, 181)}
KB = {
    "serat": ("sangat memanjang (panjang >= 3x lebar)",
              "limbah cucian pakaian sintetis, jaring dan tali pancing, tekstil", "PET (poliester), nilon (PA), akrilik, PP"),
    "fragmen": ("tidak beraturan, bersudut",
                "pecahan plastik keras: botol, tutup, wadah, mainan, peralatan", "PE, PP, PET, PS"),
    "film": ("besar, tipis, tepi tidak rata",
             "kantong kresek, bungkus makanan, plastik pembungkus", "PE (LDPE), PP"),
    "pelet": ("bulat atau lonjong halus",
              "pelet resin pabrik (nurdle), microbead kosmetik dan pembersih", "PE, PS, PP"),
}
BINS = [(0, 50, "< 50 µm"), (50, 100, "50-100 µm"), (100, 300, "100-300 µm"),
        (300, 1000, "300-1000 µm"), (1000, 1e12, "1-5 mm")]
# kode mode -> (nama, kanal, mode foto)
MODES = {
    "curk": ("Kurkumin (hijau)", "hijau", "berpendar"),
    "flu": ("Nile Red (merah)", "merah", "berpendar"),
    "bright": ("Latar terang (tanpa pewarna)", "abu", "terang"),
}
POLIMER = ["Belum diketahui", "PE (polietilena)", "PP (polipropilena)", "PET (poliester)",
           "PS (polistirena)", "PVC", "Nilon (PA)", "Akrilik", "Lainnya"]
SH_MAX = 600


@dataclass
class Cfg:
    mode: str = "curk"
    fov_mm: float = 3.0          # lebar bidang foto, sisi terpanjang (mm)
    um_per_px: float = None      # bila diisi, mengalahkan fov_mm
    min_um: float = 10.0
    max_um: float = 5000.0
    serat_rasio: float = 3.0
    bg_radius: int = 51
    thresh: int = 0              # 0 = otomatis (Otsu)
    biarkan_putih: bool = False


def decode(data):
    """bytes foto -> array BGR (atau None)."""
    arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return None
    h, w = img.shape[:2]
    m = max(h, w)
    if m > 2200:  # kecilkan foto besar agar cepat; skala dihitung dari lebar bidang jadi tetap benar
        f = 2200.0 / m
        img = cv2.resize(img, (int(w * f), int(h * f)), interpolation=cv2.INTER_AREA)
    return img


def nama_warna(r, g, b):
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    h *= 360
    if v < 0.22:
        return "hitam / gelap"
    if s < 0.2:
        return "putih / bening" if v > 0.75 else "abu-abu"
    if h < 15 or h >= 345:
        return "merah"
    if h < 42:
        return "oranye"
    if h < 68:
        return "kuning"
    if h < 165:
        return "hijau"
    if h < 200:
        return "biru muda"
    if h < 255:
        return "biru"
    if h < 300:
        return "ungu"
    return "merah muda"


def _kanal(bgr, kanal):
    b, g, r = cv2.split(bgr)
    if kanal == "abu":
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    return {"merah": r, "hijau": g, "biru": b}[kanal]


def _luas_hull(sub):
    baris = np.where(sub.any(axis=1))[0]
    pts = []
    for r in baris:
        kol = np.where(sub[r])[0]
        a, b = int(kol[0]), int(kol[-1]) + 1
        pts += [(a, r), (a, r + 1), (b, r), (b, r + 1)]
    hull = cv2.convexHull(np.array(pts, dtype=np.float32))
    return max(cv2.contourArea(hull), 1.0)


def klasifikasi(rasio, panjang, d_eq, sol, lpx, c):
    if rasio >= c.serat_rasio and panjang >= 2 * c.min_um:
        return "serat"
    if lpx >= 8:
        if rasio < 1.5 and sol >= 0.88 and d_eq >= c.min_um:
            return "pelet"
        if d_eq >= 150 and sol < 0.78:
            return "film"
    return "fragmen"


def analisis(bgr, c):
    """Foto BGR + Cfg -> dict hasil (partikel, skala, ambang, luas foto)."""
    tinggi, lebar = bgr.shape[:2]
    umpx = c.um_per_px if c.um_per_px else c.fov_mm * 1000.0 / max(lebar, tinggi)
    _, kanal, mode = MODES[c.mode]
    gray = _kanal(bgr, kanal)
    k = c.bg_radius if c.bg_radius % 2 == 1 else c.bg_radius + 1
    latar = cv2.medianBlur(gray, min(max(k, 3), 255))
    sinyal = cv2.subtract(latar, gray) if mode == "terang" else cv2.subtract(gray, latar)
    if c.thresh > 0:
        ambang = c.thresh
        _, biner = cv2.threshold(sinyal, ambang, 255, cv2.THRESH_BINARY)
    else:
        ambang, biner = cv2.threshold(sinyal, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        if ambang < 20:
            ambang = 20
            _, biner = cv2.threshold(sinyal, ambang, 255, cv2.THRESH_BINARY)
    if mode == "berpendar" and not c.biarkan_putih:
        putih = (np.all(bgr > 240, axis=2)).astype(np.uint8) * 255
        putih = cv2.dilate(putih, np.ones((3, 3), np.uint8))
        biner[putih > 0] = 0
    biner = cv2.morphologyEx(biner, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, label, stat, pusat = cv2.connectedComponentsWithStats(biner, connectivity=8)

    partikel = []
    for i in range(1, n):
        luas_px = int(stat[i, cv2.CC_STAT_AREA])
        if luas_px > 0.2 * tinggi * lebar:
            continue
        luas_um2 = luas_px * umpx ** 2
        d_eq = 2.0 * math.sqrt(luas_um2 / math.pi)
        x0, y0, w0, h0 = (int(stat[i, j]) for j in range(4))
        sub = label[y0:y0 + h0, x0:x0 + w0] == i
        titik = (np.column_stack(np.where(sub))[:, ::-1] + np.array([x0, y0])).astype(np.float32)
        if len(titik) >= 3:
            (_, _), (w, h), _ = cv2.minAreaRect(titik)
            lpx = max(w, h)
            panjang, lebar_p = lpx * umpx, max(min(w, h), 1.0) * umpx
        else:
            lpx = 1.0
            panjang = lebar_p = d_eq
        rasio = panjang / lebar_p
        if d_eq < c.min_um and panjang < c.min_um:
            continue
        if panjang > c.max_um:
            continue
        sol = min(1.0, luas_px / _luas_hull(sub))
        rata = bgr[y0:y0 + h0, x0:x0 + w0][sub].mean(axis=0)
        partikel.append({
            "id": len(partikel) + 1, "panjang_um": panjang, "lebar_um": lebar_p, "diameter_um": d_eq,
            "rasio": rasio, "solidity": sol, "kecil": lpx < 8,
            "warna": nama_warna(float(rata[2]), float(rata[1]), float(rata[0])),
            "bentuk": klasifikasi(rasio, panjang, d_eq, sol, lpx, c),
            "bbox": (x0, y0, w0, h0),
        })
    return {"partikel": partikel, "umpx": umpx, "ambang": float(ambang),
            "luas_mm2": (lebar * umpx) * (tinggi * umpx) / 1e6, "ukuran_px": (lebar, tinggi)}


def gambar_tanda(bgr, partikel):
    """Foto RGB dengan kotak berwarna menurut bentuk."""
    img = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).copy()
    for p in partikel:
        x, y, w, h = p["bbox"]
        col = WARNA_RGB[p["bentuk"]]
        cv2.rectangle(img, (max(x - 3, 0), max(y - 3, 0)), (x + w + 3, y + h + 3), col, 2)
    return img


# ---------- profil dan kemiripan ----------
def kompak(partikel):
    """Partikel -> daftar ringkas [panjang, rasio, solidity, indeks bentuk] (maks SH_MAX)."""
    a = [[round(p["panjang_um"], 1), round(p["rasio"], 2), round(p["solidity"], 2), SHAPES.index(p["bentuk"])]
         for p in partikel]
    if len(a) > SH_MAX:
        langkah = len(a) / SH_MAX
        a = [a[int(i * langkah)] for i in range(SH_MAX)]
    return a


def profil_dari_items(items, n_total=None):
    n = len(items)
    fr = {s: (sum(1 for t in items if t[3] == i) / n if n else 0.0) for i, s in enumerate(SHAPES)}
    med = lambda k: float(np.median([t[k] for t in items])) if n else float("nan")
    return {"n": int(n_total if n_total is not None else n), "fr": fr,
            "medL": med(0), "medRatio": med(1), "medSol": med(2)}


def profil(partikel):
    return profil_dari_items(kompak(partikel), len(partikel))


def jarak(a, b):
    d2 = sum((a["fr"][s] - b["fr"][s]) ** 2 for s in SHAPES)
    d2 += math.log10(a["medL"] / b["medL"]) ** 2
    d2 += ((a["medRatio"] - b["medRatio"]) / 3.0) ** 2
    d2 += ((a["medSol"] - b["medSol"]) / 0.3) ** 2
    return math.sqrt(d2)


def cocokkan(prof, bank, top=3):
    """Daftar (kemiripan 0-1, entri) dari yang paling mirip."""
    hasil = []
    for e in bank:
        p = e.get("profile")
        if p and p.get("n") and prof["n"]:
            hasil.append((math.exp(-1.6 * jarak(prof, p)), e))
    hasil.sort(key=lambda x: -x[0])
    return hasil[:top]


def diagnosis(partikel):
    n = len(partikel)
    prof = profil(partikel)
    urut = sorted(SHAPES, key=lambda s: -prof["fr"][s])
    top = urut[0]
    share = prof["fr"][top]
    yakin = "sedang" if (n >= 10 and share >= 0.6) else "rendah"
    catatan = []
    if yakin == "rendah":
        catatan.append("Partikel kurang dari 10, dugaan belum kuat. Ambil beberapa foto dari titik berbeda." if n < 10
                       else "Tidak ada bentuk yang jelas dominan; sampel kemungkinan campuran.")
    return {"profil": prof, "dominan": top, "share": share, "yakin": yakin, "urut": urut, "catatan": catatan}
