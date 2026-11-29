"""TANDAI SUDAH DISUBMIT: catat link yang baru kamu kirim ke form IMPHNEN, supaya tidak dibagikan/dikirim lagi
oleh anggota lain (duplikat dari tim sendiri juga dihitung Duplikat oleh panitia).

Usage:
  python -I 3_SCRIPT/tandai_submit.py --nama hammad 1 2 3          # kiriman_001..003 milikmu sudah dikirim
  python -I 3_SCRIPT/tandai_submit.py --nama hammad --link https://a.com/x https://b.com/   # kiriman manual
lalu:
  git add 5_SUDAH_DISUBMIT/hammad && git commit -m "submit hammad" && git push

Catatan disimpan di 5_SUDAH_DISUBMIT/<nama>/ (hanya folder milikmu -> tidak konflik saat push).
finalize.py membaca semua catatan ini dan tidak akan membagikan link tersebut lagi, walau dijalankan ulang.
Sebelum mencatat, script mengecek apakah ada link yang SUDAH dicatat anggota lain (tanda ada yang dobel).
"""
import sys, argparse, datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from rules import norm_key
from db import utf8_console, add_member_args, member_out
from finalize import load_submitted

def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("kiriman", nargs="*", help="nomor kiriman, mis. 1 2 3 (= kiriman_001.txt ...)")
    ap.add_argument("--nama", required=True)
    ap.add_argument("--link", nargs="*", default=[], help="link yang dikirim manual (di luar file kiriman)")
    ap.add_argument("--hasil", default="1_HASIL_SIAP_SUBMIT")
    ap.add_argument("--sudah", default="5_SUDAH_DISUBMIT")
    a = ap.parse_args()
    nama = member_out(argparse.Namespace(nama=a.nama, root=a.sudah), quiet=True).out  # 5_SUDAH_DISUBMIT/<nama>
    me = Path(nama).name

    links, sources = [], []
    for k in a.kiriman:
        f = Path(a.hasil) / "4_PER_ANGGOTA" / me / f"kiriman_{int(k):03d}.txt"
        if not f.exists(): sys.exit(f"tidak ada {f}. Sudah git pull? Nomor kirimannya benar?")
        links += [l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        sources.append(f.name)
    links += a.link
    if a.link: sources.append("manual")
    if not links: sys.exit("tidak ada link. Contoh: tandai_submit.py --nama hammad 1 2 3")

    # cek bentrok dengan catatan anggota LAIN
    others = load_submitted_except(a.sudah, me)
    clash = [l for l in links if norm_key(l) in others]
    if clash:
        print(f"!! {len(clash)} link SUDAH dicatat anggota lain (kemungkinan jadi Duplikat):")
        for l in clash[:20]: print("   ", l)
        print("!! Kabari tim & jangan kirim pembagian lama lagi. Koordinator: git pull lalu jalankan ulang finalize.py.")

    d = Path(nama); d.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now()
    f = d / f"{now:%Y%m%d_%H%M%S}.txt"
    f.write_text(f"# dikirim oleh {me} pada {now:%d %b %Y %H:%M} ({', '.join(sources)})\n"
                 + "".join(l + "\n" for l in links), encoding="utf-8")
    print(f"{len(links)} link dicatat -> {f}")
    print(f"lanjut: git add {d.as_posix()} && git commit -m \"submit {me}\" && git push")

def load_submitted_except(folder, me):
    keys = set()
    for sub in Path(folder).glob("*"):
        if sub.is_dir() and sub.name != me: keys |= load_submitted(sub)
    return keys

if __name__ == "__main__":
    main()
