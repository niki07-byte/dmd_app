"""Bank data bersama: SQLite. Satu berkas dipakai semua pengguna aplikasi (di server yang sama)."""
import json
import os
import sqlite3
import time
import uuid

import dmd_core as core

DB_PATH = os.environ.get("DMD_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bank.db"))


def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=30, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("""CREATE TABLE IF NOT EXISTS entries(
        id TEXT PRIMARY KEY, name TEXT NOT NULL, polymer TEXT, note TEXT, mode TEXT, fov REAL,
        created REAL, photos INTEGER, total INTEGER, items TEXT, profile TEXT, thumb BLOB)""")
    return c


def _row(r, with_items=False):
    d = {"id": r["id"], "name": r["name"], "polymer": r["polymer"] or "", "note": r["note"] or "",
         "mode": r["mode"], "fov": r["fov"], "created": r["created"], "photos": r["photos"] or 0,
         "total": r["total"] or 0, "profile": json.loads(r["profile"]), "thumb": r["thumb"]}
    if with_items:
        d["items"] = json.loads(r["items"])
    return d


def daftar():
    c = _conn()
    try:
        return [_row(r) for r in c.execute("SELECT * FROM entries ORDER BY created DESC")]
    finally:
        c.close()


def simpan(items, n_partikel, n_foto, thumb, target_id=None, nama="", polimer="", catatan="", mode="curk", fov=3.0):
    """Tambah entri baru, atau gabungkan ke entri yang ada. Aman bila banyak orang menulis bersamaan."""
    if not items:
        raise ValueError("Tidak ada partikel untuk disimpan.")
    c = _conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT * FROM entries WHERE id=?", (target_id,)).fetchone() if target_id else None
        if row is None:
            if not nama.strip():
                c.execute("ROLLBACK")
                raise ValueError("Beri nama referensi.")
            eid = "b" + uuid.uuid4().hex[:10]
            merged, photos, total = list(items), n_foto, n_partikel
            if len(merged) > core.SH_MAX:
                st = len(merged) / core.SH_MAX
                merged = [merged[int(i * st)] for i in range(core.SH_MAX)]
            prof = core.profil_dari_items(merged, total)
            c.execute("INSERT INTO entries VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                      (eid, nama.strip(), "" if polimer == "Belum diketahui" else polimer, catatan.strip(), mode, fov,
                       time.time(), photos, total, json.dumps(merged), json.dumps(prof), thumb))
        else:
            eid = row["id"]
            merged = json.loads(row["items"]) + list(items)
            if len(merged) > core.SH_MAX:
                st = len(merged) / core.SH_MAX
                merged = [merged[int(i * st)] for i in range(core.SH_MAX)]
            photos = (row["photos"] or 0) + n_foto
            total = (row["total"] or 0) + n_partikel
            prof = core.profil_dari_items(merged, total)
            c.execute("UPDATE entries SET items=?, profile=?, photos=?, total=? WHERE id=?",
                      (json.dumps(merged), json.dumps(prof), photos, total, eid))
        c.execute("COMMIT")
        return eid
    except Exception:
        try:
            c.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        c.close()


def hapus(eid):
    c = _conn()
    try:
        c.execute("DELETE FROM entries WHERE id=?", (eid,))
    finally:
        c.close()


def ekspor_json():
    c = _conn()
    try:
        out = []
        for r in c.execute("SELECT * FROM entries ORDER BY created"):
            d = _row(r, with_items=True)
            d["thumb"] = None if d["thumb"] is None else __import__("base64").b64encode(d["thumb"]).decode()
            out.append(d)
        return json.dumps({"dmd": 2, "bank": out}, ensure_ascii=False)
    finally:
        c.close()


def impor_json(teks):
    """Muat cadangan. Entri dengan id yang sudah ada dilewati. Mengembalikan jumlah yang ditambahkan."""
    import base64
    o = json.loads(teks)
    arr = o["bank"] if isinstance(o, dict) else o
    c = _conn()
    n = 0
    try:
        c.execute("BEGIN IMMEDIATE")
        for d in arr:
            if not d.get("items") or not d.get("name"):
                continue
            if c.execute("SELECT 1 FROM entries WHERE id=?", (d["id"],)).fetchone():
                continue
            prof = core.profil_dari_items(d["items"], d.get("total") or len(d["items"]))
            thumb = base64.b64decode(d["thumb"]) if d.get("thumb") else None
            c.execute("INSERT INTO entries VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                      (d["id"], d["name"], d.get("polymer", ""), d.get("note", ""), d.get("mode", "curk"),
                       d.get("fov", 3.0), d.get("created", time.time()), d.get("photos", 1),
                       d.get("total", len(d["items"])), json.dumps(d["items"]), json.dumps(prof), thumb))
            n += 1
        c.execute("COMMIT")
        return n
    except Exception:
        try:
            c.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        c.close()


def muat_dari_folder(folder, cfg):
    """Isi bank dari folder bank_data/<label>/*.jpg (polimer = teks sebelum garis bawah pertama).
    Hanya dijalankan bila bank masih kosong. Mengembalikan jumlah entri yang dibuat."""
    import cv2
    if not os.path.isdir(folder) or daftar():
        return 0
    n = 0
    for label in sorted(os.listdir(folder)):
        d = os.path.join(folder, label)
        if not os.path.isdir(d):
            continue
        items, parts, foto, thumb = [], 0, 0, None
        for f in sorted(os.listdir(d)):
            if not f.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp")):
                continue
            with open(os.path.join(d, f), "rb") as fh:
                img = core.decode(fh.read())
            if img is None:
                continue
            h = core.analisis(img, cfg)
            if not h["partikel"]:
                continue
            items += core.kompak(h["partikel"]); parts += len(h["partikel"]); foto += 1
            if thumb is None:
                thumb = buat_thumb(img)
        if items:
            pol = label.split("_")[0]
            simpan(items, parts, foto, thumb, nama=label.replace("_", " "), polimer=pol, mode=cfg.mode, fov=cfg.fov_mm)
            n += 1
    return n


def buat_thumb(bgr, lebar=160):
    import cv2
    h, w = bgr.shape[:2]
    f = lebar / max(h, w)
    kecil = cv2.resize(bgr, (max(1, int(w * f)), max(1, int(h * f))), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", kecil, [cv2.IMWRITE_JPEG_QUALITY, 70])
    return buf.tobytes() if ok else None
