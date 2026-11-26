# Tools Deteksi Link Judol & Pinjol

Mencari, memverifikasi, dan mengumpulkan link/domain judi online (judol) dan pinjaman online (pinjol) mencurigakan dari urlscan.io. Hasilnya disusun rapi per 1000 link dan tanpa duplikat.

Panduan lengkap isi folder ada di [BACA_SAYA.txt](BACA_SAYA.txt).

## Struktur

| Folder | Isi |
|---|---|
| `1_HASIL_SIAP_SUBMIT/` | Hasil akhir yang sudah diverifikasi: `1_JUDOL`, `2_PINJOL`, `3_GABUNGAN` (per 1000 link) |
| `2_DATA_MENTAH/<nama>/` | Kandidat hasil pencarian tiap anggota, sebelum disaring |
| `3_SCRIPT/` | Program (`hunt.py`, `finalize.py`, `rules.py`, `seeds.txt`, `detect_collect.py`) |
| `4_CEK_URL_MANUAL/` | Cek daftar URL sendiri terhadap blocklist |

## Persiapan (WAJIB, sekali saja)

> **⚠️ Wajib `git clone` tiga repo blocklist di bawah sebelum mencari link lagi.**
> Tanpa blocklist, script tidak bisa mengenali domain yang sudah ada di daftar publik.
> Semua domain akan ditandai `NEW`, padahal banyak yang sudah dikenal dan kemungkinan besar
> sudah disubmit tim lain, jadi berisiko dihitung **Duplikat** oleh panitia.

Script memakai blocklist dari tiga repo publik. Jalankan dari folder utama repo ini:

```
git clone --depth 1 https://github.com/arfshl/anti-gambling-domains
git clone --depth 1 https://github.com/hagezi/dns-blocklists
git clone --depth 1 https://github.com/azzandwi1/identifying-indonesian-gambling-websites-using-multimodal-late-fusion-technique
```

Butuh Python 3.10 atau lebih baru. Tidak perlu library tambahan.

Kalau blocklist belum di-clone, `hunt.py` akan menampilkan peringatan saat dijalankan.

## Pencegahan duplikat

- **Duplikat dengan data sendiri:** dicegah otomatis oleh `2_DATA_MENTAH/<nama>/database_kandidat.csv`.
  Setiap pencarian baru digabung ke file ini, dan domain yang sudah ada tidak ditambahkan lagi.
  **Jangan hapus folder `2_DATA_MENTAH/`**, dan selalu `git pull` dulu sebelum mencari
  supaya data terbaru dari anggota tim lain ikut terbawa.
- **Duplikat dengan daftar publik:** butuh blocklist hasil `git clone` di atas. Domain yang sudah
  ada di blocklist ditandai `known`, yang belum ditandai `NEW`. Prioritaskan submit yang `NEW`.
- **Cek akhir:** `finalize.py` membaca ulang semua file hasil dan berhenti dengan error jika masih
  ada duplikat (normalisasi sesuai aturan lomba: tanpa http/https, tanpa `www.`, huruf kecil).

## Cara pakai

```
python -I -u 3_SCRIPT/hunt.py --nama hasby   # cari kandidat baru, ganti "hasby" dengan namamu
python -I 3_SCRIPT/finalize.py               # KOORDINATOR saja: gabung data semua anggota & susun hasil akhir
```

## Kerja tim (3 orang)

1. **Data mentah per orang.** Tiap anggota menyimpan ke folder namanya sendiri (`2_DATA_MENTAH/hasby/`, dst.)
   lewat `--nama`. Karena tiap orang hanya mengubah folder miliknya, tidak ada konflik saat push.
   Domain yang sudah ditemukan anggota lain otomatis dilewati.
2. **Hasil akhir hanya oleh koordinator.** Koordinator `git pull`, menjalankan `finalize.py`
   (menggabungkan data semua anggota dan membuang duplikat), lalu push `1_HASIL_SIAP_SUBMIT/`.
   Anggota lain jangan mengubah folder ini, cukup `git pull`.
3. **Perubahan kode lewat branch.** `git checkout -b nama-perubahan`, push, lalu buat Pull Request.
4. **Urutan kerja harian:** `git pull`, lalu `hunt.py --nama <nama>`, lalu `git add -A`, `git commit`, `git push`.
5. **Bagi tugas submit per file** (misal `url_0001-1000` untuk orang 1, `url_1001-2000` untuk orang 2),
   supaya tim tidak mengirim link yang sama dua kali.
6. **Jangan mencari bersamaan dari satu WiFi.** Kuota urlscan 100 pencarian/jam per IP.

API key urlscan.io (opsional, gratis) memberi kuota lebih besar:

```
$env:URLSCAN_API_KEY="isi-key"       # PowerShell
```

## Catatan

- Deteksi berbasis kata kunci. Hasil pinjol perlu ditinjau manual sebelum dipakai.
- Sumber blocklist: [arfshl/anti-gambling-domains](https://github.com/arfshl/anti-gambling-domains), [hagezi/dns-blocklists](https://github.com/hagezi/dns-blocklists), [azzandwi1/identifying-indonesian-gambling-websites...](https://github.com/azzandwi1/identifying-indonesian-gambling-websites-using-multimodal-late-fusion-technique).
