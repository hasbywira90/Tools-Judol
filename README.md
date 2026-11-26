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

- **Duplikat dengan data sendiri:** dicegah otomatis oleh `2_DATA_MENTAH/database_kandidat.csv`.
  Setiap pencarian baru digabung ke file ini, dan domain yang sudah ada tidak ditambahkan lagi.
  **Jangan hapus folder `2_DATA_MENTAH/`**, dan selalu `git pull` dulu sebelum mencari
  supaya data terbaru dari anggota tim lain ikut terbawa.
- **Duplikat dengan daftar publik:** butuh blocklist hasil `git clone` di atas. Domain yang sudah
  ada di blocklist ditandai `known`, yang belum ditandai `NEW`. Prioritaskan submit yang `NEW`.
- **Cek akhir:** `finalize.py` membaca ulang semua file hasil dan berhenti dengan error jika masih
  ada duplikat. Kunci duplikat (`rules.norm_key`) mengikuti aturan lomba: buang http/https, `www.`,
  query `?`, fragmen `#`, dan `/` di akhir; huruf kecil **hanya** di nama domain; **path tetap dihitung**
  dan peka huruf besar-kecil (`tokobudi.id/produk` ≠ `tokobudi.id`).
- **Duplikat dengan tim lain:** domain `known` sudah ada di blocklist publik, jadi besar kemungkinan
  sudah diklaim tim lain. Hasil dipisah ke file `*_NEW_*` dan `*_known_*`, dan `URUTAN_SUBMIT.txt`
  menaruh NEW lebih dulu. Submit NEW secepatnya saat form dibuka (Sab 5 Des 00.00 WIB).

## Cara pakai

```
python -I -u 3_SCRIPT/hunt.py        # cari kandidat baru (maks 100 pencarian/jam tanpa API key)
python -I 3_SCRIPT/finalize.py       # verifikasi, buang duplikat, susun 1_HASIL_SIAP_SUBMIT
```

### Kerja tim (tiap anggota punya folder sendiri)

```
git checkout main && git pull
python -I -u 3_SCRIPT/hunt.py 2_DATA_MENTAH/<nama>    # simpan ke folder sendiri -> tidak konflik saat push
```

`hunt.py` ikut membaca database anggota lain di `2_DATA_MENTAH/`, jadi domain yang sudah ditemukan
teman tidak dicari lagi. **Push hanya folder `2_DATA_MENTAH/<nama>` milikmu.**
Perubahan script dikerjakan di branch baru.

**Satu orang saja** yang menjalankan `finalize.py` (script ini menghapus dan menulis ulang seluruh
`1_HASIL_SIAP_SUBMIT/`). Script menggabungkan semua database anggota, lalu membagi link ke tiap
anggota per kiriman 20 link:

```
python -I 3_SCRIPT/finalize.py --anggota hammad,budi,sari,andi
```

Hasilnya ada di `1_HASIL_SIAP_SUBMIT/4_PER_ANGGOTA/<nama>/kiriman_001.txt`, dan seterusnya. Tiap file
berisi satu kiriman, jadi tinggal salin ke form. Link dibagi bergiliran supaya semua anggota mulai dari
prioritas tertinggi, dan tidak ada link yang dikirim dua orang (duplikat dari tim sendiri juga dihitung Duplikat).

### Menjelang submit (4–5 Des)

Jalankan ulang `hunt.py` lalu `finalize.py` **tanpa** `--pakai-cek-lama`. Situs judol cepat mati dan
berganti domain, sedangkan panitia membuka link saat menilai. Kandidat yang judulnya kuat tapi situsnya
mati dipisah ke `cadangan_situs_mati.txt` dan tidak disubmit (pakai `--ikut-mati` untuk menyertakannya
di urutan paling akhir).

`--pakai-cek-lama` memakai hasil cek di `detail_verifikasi.csv` tanpa membuka situs. Ini hanya untuk
menyusun ulang folder dengan cepat, bukan untuk persiapan submit.

### Link ber-path

Kalau halaman utama tidak menunjukkan konten judi tapi urlscan merekam path tertentu (misalnya situs sah
yang diretas dan disisipi judol di satu halaman), `finalize.py` mengecek URL ber-path itu dan mengirimnya.
Halaman utama situs seperti itu terlihat normal dan berpeluang Ditolak.

API key urlscan.io (opsional, gratis) memberi kuota lebih besar:

```
$env:URLSCAN_API_KEY="isi-key"       # PowerShell
```

## Catatan

- Deteksi berbasis kata kunci. Hasil pinjol perlu ditinjau manual sebelum dipakai, dan tidak ikut
  `URUTAN_SUBMIT.txt` maupun `4_PER_ANGGOTA`. Banyak di antaranya calo gadai BPKB, yang belum tentu pinjol ilegal.
- `finalize.py` membuka tiap kandidat langsung dari koneksimu. Kalau DNS ISP memblokir situs judi
  (Internet Positif), banyak situs akan terbaca "mati". Pakai DNS publik atau DoH supaya hasilnya akurat.
- Repo ini harus tetap **private** sampai submit selesai, supaya daftar NEW tidak diambil tim lain.
- Sumber blocklist: [arfshl/anti-gambling-domains](https://github.com/arfshl/anti-gambling-domains), [hagezi/dns-blocklists](https://github.com/hagezi/dns-blocklists), [azzandwi1/identifying-indonesian-gambling-websites...](https://github.com/azzandwi1/identifying-indonesian-gambling-websites-using-multimodal-late-fusion-technique).
