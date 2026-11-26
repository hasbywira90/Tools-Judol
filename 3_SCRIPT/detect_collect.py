"""Deteksi URL/domain judol dari blocklist lokal & kumpulkan hasilnya.
Usage: python -I detect_collect.py input.txt out_dir
"""
import sys, re, csv
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
LISTS = {
    "anti-gambling-domains": ROOT/"anti-gambling-domains"/"domains.txt",
    "anti-gambling-activeonly": ROOT/"anti-gambling-domains"/"domains-activeonly.txt",
    "hagezi-gambling": ROOT/"dns-blocklists"/"wildcard"/"gambling-onlydomains.txt",
    "ml-dataset-judi": ROOT/"identifying-indonesian-gambling-websites-using-multimodal-late-fusion-technique"/"judi.csv",
}

def load():
    idx = {}
    for name, p in LISTS.items():
        if not p.exists(): continue
        for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            d = line.strip().lower()
            if d and not d.startswith(("#", "!")):
                idx.setdefault(d.lstrip("*."), set()).add(name)
    return idx

def host(s):
    s = s.strip()
    if not s: return None
    h = urlparse(s if "://" in s else "http://" + s).hostname
    return h.lower().rstrip(".") if h else None

def main(inp, out):
    idx = load(); print(f"blocklist: {len(idx)} domain")
    Path(out).mkdir(parents=True, exist_ok=True)
    hits, clean = [], []
    for line in Path(inp).read_text(encoding="utf-8").splitlines():
        h = host(line)
        if not h: continue
        parts = h.split(".")
        src = set()
        for i in range(len(parts) - 1):
            src |= idx.get(".".join(parts[i:]), set())
        (hits if src else clean).append((line.strip(), h, ";".join(sorted(src))))
    with open(Path(out)/"judol_detected.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["url", "host", "sources"]); w.writerows(hits)
    (Path(out)/"judol_domains.txt").write_text("\n".join(sorted({h for _, h, _ in hits})) + "\n")
    (Path(out)/"not_detected.txt").write_text("\n".join(u for u, _, _ in clean) + "\n")
    print(f"diperiksa {len(hits)+len(clean)} | judol {len(hits)} | tidak terdeteksi {len(clean)}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
