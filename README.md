# Tools Deteksi Link Judol & Pinjol

Mencari, memverifikasi, dan mengumpulkan link/domain judi online (judol) dan pinjaman online (pinjol) mencurigakan dari urlscan.io. Hasilnya disusun rapi per 1000 link dan tanpa duplikat.

Panduan lengkap isi folder ada di [BACA_SAYA.txt](BACA_SAYA.txt).

## Struktur

| Folder | Isi |
|---|---|
| `1_HASIL_SIAP_SUBMIT/` | Hasil akhir yang sudah diverifikasi: `1_JUDOL`, `2_PINJOL`, `3_GABUNGAN` (per 1000 link) |
| `2_DATA_MENTAH/` | Kandidat hasil pencarian sebelum disaring |
| `3_SCRIPT/` | Program (`hunt.py`, `finalize.py`, `rules.py`, `seeds.txt`, `detect_collect.py`) |
| `4_CEK_URL_MANUAL/` | Cek daftar URL sendiri terhadap blocklist |

## Persiapan (sekali saja)

Script memakai blocklist dari tiga repo publik. Jalankan dari folder utama repo ini:

```
git clone --depth 1 https://github.com/arfshl/anti-gambling-domains
git clone --depth 1 https://github.com/hagezi/dns-blocklists
git clone --depth 1 https://github.com/azzandwi1/identifying-indonesian-gambling-websites-using-multimodal-late-fusion-technique
```

Butuh Python 3.10 atau lebih baru. Tidak perlu library tambahan.

## Cara pakai

```
python -I -u 3_SCRIPT/hunt.py        # cari kandidat baru (maks 100 pencarian/jam tanpa API key)
python -I 3_SCRIPT/finalize.py       # verifikasi, buang duplikat, susun 1_HASIL_SIAP_SUBMIT
```

API key urlscan.io (opsional, gratis) memberi kuota lebih besar:

```
$env:URLSCAN_API_KEY="isi-key"       # PowerShell
```

## Catatan

- Deteksi berbasis kata kunci. Hasil pinjol perlu ditinjau manual sebelum dipakai.
- Sumber blocklist: [arfshl/anti-gambling-domains](https://github.com/arfshl/anti-gambling-domains), [hagezi/dns-blocklists](https://github.com/hagezi/dns-blocklists), [azzandwi1/identifying-indonesian-gambling-websites...](https://github.com/azzandwi1/identifying-indonesian-gambling-websites-using-multimodal-late-fusion-technique).
