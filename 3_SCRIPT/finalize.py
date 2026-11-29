"""Verifikasi kandidat & susun output akhir (judol + pinjol), dipisah NEW/known dan dipecah per 1000.
Usage: python -I finalize.py [hasil] [final] [--per 1000] [--anggota budi,sari,...] [--pakai-cek-lama] [--ikut-mati]

- [hasil]  folder data mentah. Semua 2_DATA_MENTAH/<nama>/database_kandidat.csv digabung (kolom "anggota").
- KOORDINATOR saja yang menjalankan ke 1_HASIL_SIAP_SUBMIT. Anggota lain: arahkan ke 3_SCRIPT/out (tidak di-push).
- --anggota        bagi URUTAN_SUBMIT ke tiap anggota, per kiriman 20 link (batas form IMPHNEN).
- --pakai-cek-lama pakai hasil cek situs di detail_verifikasi.csv lama (tanpa internet) untuk domain yang sudah pernah dicek.
                   Jangan dipakai menjelang submit: situs judol cepat mati/pindah, cek ulang dulu.
- --ikut-mati      kandidat dengan judul kuat tapi situsnya mati ikut masuk urutan (paling akhir).
                   Default: dipisah ke cadangan_situs_mati.txt karena panitia membuka link saat menilai.

Aturan lomba: http/https, tanpa port/user/IP, maks 300 karakter, 1 link per baris.
Kunci duplikat: rules.norm_key (path tetap dihitung, peka huruf besar-kecil).
"""
import sys, csv, shutil, ipaddress, argparse, datetime, collections
from pathlib import Path
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).parent))
from rules import (body_hits, is_whitelisted, is_negative, is_protected, norm_key, host_key, submit_url, has_path,
                   link_of, toggle_www)
from db import load_db, row_key, fetch as http_fetch, page_meta, utf8_console, UA_GOOGLEBOT

CATS = ("judol", "pinjol")
# pinjol lebih rawan salah (berita/situs resmi), jadi syaratnya lebih ketat
MIN_BODY = {"judol": 2, "pinjol": 3}
MIN_TITLE = {"judol": 2, "pinjol": 2}
MIN_SCORE_B = {"judol": 6, "pinjol": 8}
# halaman di domain terlindungi (.go.id dll.): situs aslinya bisa memuat ARTIKEL tentang judi,
# jadi wajib hidup, isi halaman kuat, DAN judul halamannya sendiri berbau judol (dan bukan judul
# anti-judi, lihat rules.NEGATIVE_TITLE). Tidak ada tier B.
MIN_BODY_PROTECTED, MIN_TITLE_PROTECTED = 4, 1
BATCH = 20  # maks link per kiriman di form IMPHNEN
# B_cloaking: judol hanya tampil ke Googlebot. Panitia membuka dengan browser biasa -> rawan Ditolak,
# jadi tidak masuk URUTAN_SUBMIT; dipisah ke cadangan_cloaking.txt beserta usulan catatan.
TIERS = ("A_verified", "B_title_live", "B_title_dead", "B_cloaking", "C_weak")
CLOAK_NOTE = "Konten judol tampil saat dibuka sebagai Googlebot (cloaking). Cek: curl -A Googlebot <link>"
META_FIELDS = ("page_title", "og_title", "og_site", "meta_desc")

def valid_form(u):
    p = urlparse(u)
    try:
        if p.scheme not in ("http", "https") or not p.hostname or p.port or p.username or p.password: return False
    except ValueError:  # port tidak valid
        return False
    try: ipaddress.ip_address(p.hostname); return False
    except ValueError: pass
    return "." in p.hostname and p.hostname != "localhost" and len(u) <= 300

def fetch(url):
    """-> (html huruf kecil, hidup?)"""
    doc, ok, _ = http_fetch(url)
    return doc.lower(), ok

def tier_of(cat, row, ok, bh):
    titles = " ".join(filter(None, [row.get("title"), *(row.get(k) for k in META_FIELDS[:3])]))
    if is_negative(titles): return "C_weak"
    th = body_hits(cat, titles.lower())
    if row.get("protected"):
        return "A_verified" if ok and bh >= MIN_BODY_PROTECTED and th >= MIN_TITLE_PROTECTED else "C_weak"
    if ok and bh >= MIN_BODY[cat]: return "A_verified"
    if th >= MIN_TITLE[cat] and int(row["score"]) >= MIN_SCORE_B[cat]:
        return "B_title_live" if ok else "B_title_dead"
    return "C_weak"

def check(row):
    """Cek halaman utama dulu. Kalau bukti tidak cukup dan sumber merekam path tertentu
    (mis. situs sah yang diretas dan disisipi judol di satu halaman), cek & kirim URL ber-path itu.
    Domain terlindungi (.go.id dll.): HANYA URL ber-path yang dicek, halaman utama tidak pernah dikirim."""
    cat = row["category"]
    prot = is_protected(row["domain"])
    orig = row.get("url") or ""
    if orig and host_key(orig) != row["domain"]: orig = ""
    targets = [] if prot else [link_of(orig or row["domain"], keep_path=False)]
    if has_path(orig): targets.append(link_of(orig))
    need = MIN_BODY_PROTECTED if prot else MIN_BODY[cat]
    tried = []
    for t in targets:
        if not valid_form(t): continue
        raw, ok, _ = http_fetch(t)
        if not ok and not raw:  # gagal tersambung: coba dengan/tanpa www.
            t2 = toggle_www(t)
            raw2, ok2, _ = http_fetch(t2)
            if ok2 or raw2: t, raw, ok = t2, raw2, ok2
        tried.append((t, ok, body_hits(cat, raw.lower()), page_meta(raw)))
        if ok and tried[-1][2] >= need: break  # bukti cukup: pakai link ini
    else:
        tried = tried[:1]  # tidak ada yang cukup: pakai target pertama
    t, ok, bh, meta = tried[-1] if tried else ((targets or [submit_url(row["domain"])])[0], False, 0, {})
    r = {**row, **{k: meta.get(k, "") for k in META_FIELDS}, "protected": prot,
         "submit": t, "key": norm_key(t), "live": ok, "body_hits": bh}
    r["tier"] = tier_of(cat, r, ok, bh)
    # halaman ber-path yang tampak bersih: cek cloaking (judol hanya untuk Googlebot)
    if r["tier"] in ("C_weak", "B_title_dead") and "/" in r["key"] and valid_form(t):
        raw, gok, _ = http_fetch(t, ua=UA_GOOGLEBOT)
        g = {**r, **page_meta(raw)}
        if gok and not is_negative(g.get("page_title")) and tier_of(cat, g, True, body_hits(cat, raw.lower())) == "A_verified":
            r.update(tier="B_cloaking", cloak_title=g.get("page_title", "")[:150])
    return r

def from_old(row, old):
    """Pakai hasil cek lama (tanpa internet)."""
    ok = str(old.get("live")) == "True"
    bh = int(old.get("body_hits") or 0)
    t = old.get("submit") or submit_url(row["domain"])
    r = {**row, **{k: old.get(k, "") for k in META_FIELDS}, "protected": is_protected(row["domain"]),
         "submit": t, "key": norm_key(t), "live": ok, "body_hits": bh, "cloak_title": old.get("cloak_title", "")}
    tier = "B_cloaking" if old.get("tier") == "B_cloaking" else tier_of(row["category"], r, ok, bh)
    return {**r, "tier": tier}

def load_submitted(folder):
    """Kunci semua link di <folder>/**/*.txt (catatan link yang sudah dikirim anggota, lihat tandai_submit.py)."""
    keys = set()
    for f in Path(folder).rglob("*.txt"):
        for l in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            l = l.strip()
            if l and not l.startswith("#"): keys.add(norm_key(l.split()[0]))
    return keys

def old_key(r):
    """Kunci baris detail_verifikasi.csv lama, disamakan dengan db.row_key."""
    d = host_key(r["domain"])
    return (r.get("key") or norm_key(r.get("submit") or d)) if is_protected(d) else d

def load_candidates(inp):
    """Gabung semua database_kandidat.csv (milik tiap anggota), simpan skor tertinggi per kandidat."""
    files = sorted(Path(inp).rglob("database_kandidat.csv"))
    if not files: sys.exit(f"Tidak ada data di {inp}/<nama>/database_kandidat.csv. Jalankan hunt.py --nama <nama> dulu.")
    merged = {}
    for f in files:
        for k, r in load_db(f).items():
            r["anggota"] = f.parent.name if f.parent != Path(inp) else ""
            cur = merged.get(k)
            if cur is None:
                merged[k] = r
            else:
                known = "known" in (cur["status"], r["status"])
                if int(r["score"]) > int(cur["score"]): merged[k] = cur = r
                if known: cur["status"] = "known"
    print(f"gabung {len(files)} database: {len(merged)} kandidat unik")
    return list(merged.values())

def write_chunks(folder, entries, per, name):
    """folder/<name>_url_0001-1000.txt (link siap submit) & <name>_domain_0001-1000.txt (domain saja)."""
    if not entries: return
    folder.mkdir(parents=True, exist_ok=True)
    width = max(4, len(str(len(entries))))
    for i in range(0, len(entries), per):
        part = entries[i:i+per]
        tag = f"{i+1:0{width}d}-{i+len(part):0{width}d}"
        (folder / f"{name}_url_{tag}.txt").write_text("\n".join(r["submit"] for r in part) + "\n", encoding="utf-8")
        (folder / f"{name}_domain_{tag}.txt").write_text("\n".join(r["domain"] for r in part) + "\n", encoding="utf-8")

def write_csv(path, entries, extra=()):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["domain", "url", *extra, "status", "tier"])
        w.writerows((r["domain"], r["submit"], *(r[e] for e in extra), r["status"], r["tier"]) for r in entries)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp", nargs="?", default="2_DATA_MENTAH")
    ap.add_argument("out", nargs="?", default="1_HASIL_SIAP_SUBMIT")
    ap.add_argument("--per", type=int, default=1000)
    ap.add_argument("--anggota", default="", help="nama anggota dipisah koma, mis. budi,sari,andi")
    ap.add_argument("--pakai-cek-lama", action="store_true")
    ap.add_argument("--ikut-mati", action="store_true")
    ap.add_argument("--sudah", default="5_SUDAH_DISUBMIT",
                    help="folder catatan link yang sudah dikirim anggota (tidak akan dibagikan lagi)")
    a = ap.parse_args()
    utf8_console()
    out = Path(a.out)
    sudah = load_submitted(a.sudah)
    if sudah: print(f"{len(sudah)} link sudah pernah disubmit tim (dari {a.sudah}/) -> tidak dibagikan lagi")

    rows = [r for r in load_candidates(a.inp)
            if valid_form(submit_url(row_key(r))) and not is_whitelisted(r["domain"], allow_protected=True)
            and (not is_protected(r["domain"]) or "/" in row_key(r))]
    old = {}
    if a.pakai_cek_lama and (out / "detail_verifikasi.csv").exists():
        with open(out / "detail_verifikasi.csv", encoding="utf-8") as fh:
            old = {old_key(r): r for r in csv.DictReader(fh)}
    reuse = [r for r in rows if row_key(r) in old]
    todo = [r for r in rows if row_key(r) not in old]
    print(f"cek {len(todo)} kandidat lewat internet" + (f", {len(reuse)} pakai hasil cek lama" if reuse else "") + " ...")
    with ThreadPoolExecutor(30) as ex: res = list(ex.map(check, todo))
    res += [from_old(r, old[row_key(r)]) for r in reuse]
    if not res: sys.exit("tidak ada kandidat yang lolos format/whitelist")

    out.mkdir(parents=True, exist_ok=True)
    # bersihkan output lama yang dibuat script ini
    for d in ["batch_20", "judol", "pinjol", "semua", "1_JUDOL", "2_PINJOL", "3_GABUNGAN", "4_PER_ANGGOTA"]:
        if (out / d).is_dir(): shutil.rmtree(out / d)
    for f in ["LINK_SUBMIT.txt", "links.csv", "report.csv", "_detail.csv", "URUTAN_SUBMIT.txt", "cadangan_situs_mati.txt",
              "cadangan_cloaking.txt"]:
        if (out / f).exists():
            try: (out / f).unlink()
            except PermissionError: print(f"  (lewati {f}: sedang dibuka program lain, hapus manual nanti)")

    rank = {t: i for i, t in enumerate(TIERS)}
    res.sort(key=lambda r: (r["status"] != "NEW", rank[r["tier"]], -int(r["score"])))
    fields = ["domain", "submit", "key", "category", "status", "tier", "live", "body_hits", "score", "source", "anggota",
              "title", *META_FIELDS, "cloak_title", "url", "seen", "query"]
    with open(out / "detail_verifikasi.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore"); w.writeheader(); w.writerows(res)

    # hapus duplikat (kunci aturan lomba); urutan sudah prioritas terbaik dulu
    ok_tiers = {"A_verified", "B_title_live"} | ({"B_title_dead"} if a.ikut_mati else set())
    good, dead, cloaked, keys, dup = [], [], [], set(), 0
    for r in res:
        if r["tier"] == "C_weak": continue
        if r["key"] in keys: dup += 1; continue
        keys.add(r["key"])
        (good if r["tier"] in ok_tiers else cloaked if r["tier"] == "B_cloaking" else dead).append(r)
    print(f"duplikat dibuang: {dup}")
    # link yang sudah dikirim anggota mana pun: keluarkan dari semua daftar, supaya tidak terkirim dua kali
    n_sudah = sum(r["key"] in sudah for r in good + dead + cloaked)
    good, dead, cloaked = ([r for r in L if r["key"] not in sudah] for L in (good, dead, cloaked))

    # urutan submit judol: NEW A -> NEW B hidup -> known A -> known B hidup (-> B mati jika --ikut-mati)
    def prio(r): return ({"A_verified": 0, "B_title_live": 1, "B_title_dead": 4}[r["tier"]] + (0 if r["status"] == "NEW" else 2), -int(r["score"]))
    judol = sorted((r for r in good if r["category"] == "judol"), key=prio)
    pinjol = sorted((r for r in good if r["category"] == "pinjol"), key=prio)
    (out / "URUTAN_SUBMIT.txt").write_text("".join(r["submit"] + "\n" for r in judol), encoding="utf-8")
    if dead:
        (out / "cadangan_situs_mati.txt").write_text("".join(r["submit"] + "\n" for r in dead), encoding="utf-8")
    if cloaked:
        (out / "cadangan_cloaking.txt").write_text(
            "# Judol hanya tampil ke Googlebot; browser biasa melihat halaman normal -> rawan Ditolak.\n"
            "# Kalau mau dicoba: kirim SATU-SATU (bukan mode banyak) dan isi catatan di bawahnya (maks 140 karakter).\n\n"
            + "".join(f"{r['submit']}\n  catatan: {CLOAK_NOTE}\n  judul untuk Googlebot: {r.get('cloak_title', '')}\n\n"
                      for r in cloaked), encoding="utf-8")

    for folder, cat, items in (("1_JUDOL", "judol", judol), ("2_PINJOL", "pinjol", pinjol)):
        for st in ("NEW", "known"):
            write_chunks(out / folder, [r for r in items if r["status"] == st], a.per, f"{cat}_{st}")
        if items: write_csv(out / folder / f"{cat}_semua.csv", items)
    write_chunks(out / "3_GABUNGAN", judol + pinjol, a.per, "gabungan")
    if judol or pinjol:
        write_csv(out / "3_GABUNGAN" / "gabungan_semua.csv", judol + pinjol, extra=("category",))

    # bagi kiriman per anggota: per 20 link, bergiliran supaya semua anggota mulai dari prioritas tertinggi
    names = [n.strip() for n in a.anggota.split(",") if n.strip()]
    per_member = {n: [] for n in names}
    if names:
        batches = [judol[i:i+BATCH] for i in range(0, len(judol), BATCH)]
        for bi, b in enumerate(batches):
            per_member[names[bi % len(names)]].append(b)
        for n, bs in per_member.items():
            d = out / "4_PER_ANGGOTA" / n; d.mkdir(parents=True, exist_ok=True)
            for j, b in enumerate(bs, 1):
                (d / f"kiriman_{j:03d}.txt").write_text("".join(r["submit"] + "\n" for r in b), encoding="utf-8")

    # ---- verifikasi akhir: baca ulang semua file output ----
    def lines(paths): return [l.strip() for p in paths for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    for folder in ("1_JUDOL", "2_PINJOL", "3_GABUNGAN"):
        urls = lines(sorted((out / folder).glob("*_url_*.txt")))
        ks = [norm_key(u) for u in urls]
        assert len(ks) == len(set(ks)), f"DUPLIKAT ditemukan di {folder}"
        assert all(valid_form(u) for u in urls), f"ada link tidak sesuai format di {folder}"
    j = {norm_key(u) for u in lines((out / "1_JUDOL").glob("*_url_*.txt"))}
    p = {norm_key(u) for u in lines((out / "2_PINJOL").glob("*_url_*.txt"))}
    assert not (j & p), "domain muncul di judol DAN pinjol"
    urutan = [norm_key(u) for u in lines([out / "URUTAN_SUBMIT.txt"])]
    assert len(urutan) == len(set(urutan)) and set(urutan) == j, "URUTAN_SUBMIT tidak cocok dengan 1_JUDOL"
    assert not (j | p) & sudah, "ada link yang sudah disubmit ikut dibagikan lagi"
    if names:
        bag = [norm_key(u) for u in lines(sorted((out / "4_PER_ANGGOTA").rglob("kiriman_*.txt")))]
        assert len(bag) == len(set(bag)) and set(bag) == j, "pembagian per anggota tidak cocok / ada dobel"
        assert all(len(lines([f])) <= BATCH for f in (out / "4_PER_ANGGOTA").rglob("kiriman_*.txt"))

    cnt = lambda items, st: sum(r["status"] == st for r in items)
    tcnt = lambda items, t: sum(r["tier"] == t for r in items)
    summary = [f"Hasil deteksi link mencurigakan - {datetime.datetime.now():%d %b %Y %H:%M}"
               + ("  (sebagian pakai cek lama)" if reuse else ""), "",
               f"1_JUDOL     : {len(judol):6d} link  (NEW {cnt(judol, 'NEW')}, known {cnt(judol, 'known')})",
               f"              A_verified {tcnt(judol, 'A_verified')}, B_title_live {tcnt(judol, 'B_title_live')}"
               + (f", B_title_dead {tcnt(judol, 'B_title_dead')}" if a.ikut_mati else ""),
               f"              link ber-path (bukan halaman utama): {sum('/' in r['key'] for r in judol)}"
               f", di situs .go.id/.ac.id/dll. yang diretas: {sum(bool(r['protected']) for r in judol)}",
               "              per sumber: " + ", ".join(f"{s} {c}" for s, c in
                   sorted(collections.Counter(r.get('source') or 'urlscan' for r in judol).items())),
               f"2_PINJOL    : {len(pinjol):6d} link  (TINJAU MANUAL sebelum submit, tidak masuk URUTAN_SUBMIT)",
               f"3_GABUNGAN  : {len(judol) + len(pinjol):6d} link", "",
               "URUTAN_SUBMIT.txt   : judol urut prioritas -> NEW terverifikasi, NEW judul kuat, known terverifikasi, known judul kuat",
               "                      'known' = sudah ada di blocklist publik -> besar kemungkinan diklaim tim lain (Duplikat)"]
    if sudah: summary.append(f"sudah disubmit tim  : {n_sudah} link dikeluarkan (catatan di {a.sudah}/, total {len(sudah)})")
    if dead: summary.append(f"cadangan_situs_mati : {len(dead)} link judul kuat tapi situs mati saat dicek (tidak disubmit)")
    if cloaked: summary.append(f"cadangan_cloaking   : {len(cloaked)} link judol hanya tampil ke Googlebot (tidak disubmit otomatis)")
    if names:
        summary.append("4_PER_ANGGOTA       : " + ", ".join(f"{n} {len(bs)} kiriman/{sum(map(len, bs))} link" for n, bs in per_member.items()))
    summary += ["", f"Kandidat lemah yang dibuang: {tcnt(res, 'C_weak')}",
                "Format nama: <kategori>_<NEW|known>_url_<awal>-<akhir>.txt (link) / _domain_ (domain saja)",
                "Cek duplikat: LULUS (0 duplikat, kunci sesuai aturan lomba: path tetap dihitung)"]
    print("cek duplikat: LULUS")
    (out / "RINGKASAN.txt").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print("\n".join(summary))

if __name__ == "__main__":
    main()
