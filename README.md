# Sistem Temu Balik Dokumen Bahasa Indonesia (IFB-307)

Aplikasi web berbasis **Flask** untuk **Tugas Besar Mata Kuliah Data Mining dan Information Retrieval (IFB-307)** — **Kelompok 2, Institut Teknologi Nasional (ITENAS) Bandung**.

Sistem ini melakukan ekstraksi teks multi-format, preprocessing teks Bahasa Indonesia dengan **Porter Stemmer Bahasa Indonesia (Tala, 2003)**, serta perangkingan relevansi dokumen menggunakan **Okapi BM25**.

## Fitur Utama

- **Pembacaan Multi-Format** — Mendukung `.txt`, `.pdf`, `.docx`, dan `.doc` dengan deteksi *magic bytes* (mampu membedakan `.doc` biner OLE2 asli via Word COM / LibreOffice maupun file teks/RTF/HTML/DOCX yang berekstensi `.doc`).
- **Pipeline Preprocessing 4 Tahap** — Visualisasi *Case Folding*, *Tokenizing*, *Filtering* (stopword Bahasa Indonesia + panjang minimal 2 huruf), dan *Stemming* (Porter Tala, 2003).
- **Analisis Kata Dasar & Transformasi** — Tabel frekuensi kata dasar, aturan transformasi stemming per kata, grafik Top 15, ringkasan seluruh korpus, dan ekspor CSV (UTF-8 BOM, rapi di Excel).
- **Temu Balik Okapi BM25** — Pencarian query dengan preprocessing otomatis, pengaturan interaktif parameter `k1` dan `b`, filter skor > 0, grafik Top 15, ekspor CSV, serta **rincian perhitungan manual** (siap salin dalam format Markdown/LaTeX untuk laporan).
- **Antarmuka Ramah Pengguna** — Filter & urutkan tabel secara instan, pencarian cepat pada pemilih dokumen (dengan navigasi Sebelumnya/Berikutnya), aksi loncat lintas tab, chip contoh query sesuai topik korpus, dan **uji cepat stemmer** interaktif.
- **Berjalan 100% Offline** — Tidak bergantung pada CDN eksternal; seluruh ikon, grafik batang, dan tampilan rumus dirender lokal.

## Struktur Proyek

```text
Tugas_Besar/
├── app.py                          # Server Flask, routing, cache, dan ekspor CSV
├── requirements.txt                # Dependensi utama aplikasi web
├── .gitignore                      # Daftar file/folder yang diabaikan Git
├── README.md                       # Dokumentasi proyek
├── src/
│   ├── __init__.py
│   ├── document_reader.py          # Pemindai folder & ekstraktor multi-format (.txt/.pdf/.docx/.doc)
│   ├── preprocessing.py            # Case folding, tokenizing, filtering, stemming
│   ├── stemmer.py                  # Porter Stemmer Bahasa Indonesia (Tala, 2003)
│   ├── retrieval.py                # Algoritma Okapi BM25 & formatter hitung manual
│   └── stopwords_id.txt            # Daftar stopword Bahasa Indonesia (743 kata)
├── templates/
│   └── index.html                  # Template HTML utama (Jinja2)
├── static/
│   ├── css/
│   │   └── style.css               # Stylesheet utama (responsif & offline-friendly)
│   └── js/
│       └── app.js                  # Interaksi UI (tab, filter, sort, copy, uji stemmer)
├── data_sumber/
│   ├── generate_dokumen.py         # Skrip opsional pembuat korpus (OpenAlex / Wikipedia ID)
│   ├── requirements_generator.txt  # Dependensi tambahan khusus skrip generator
│   └── daftar_jurnal_*.csv         # Metadata sumber jurnal masing-masing anggota
├── dokumen/                        # Korpus dokumen (4 subfolder × 100 dokumen = 400 file)
│   ├── 152024044_naufal/           # Topik: Sistem Informasi
│   ├── 152024077_azizan/           # Topik: Teknik Informatika
│   ├── 152024077_zulfadli/         # Topik: Akuntansi
│   └── 152024_fahkri/              # Topik: Pertanian & Ketahanan Pangan
└── .cache/
    └── extracted_cache.json        # Cache ekstraksi teks (dibuat otomatis saat dijalankan)
```

## Instalasi & Cara Menjalankan

1. **Pastikan Python 3.10+ terinstal**, lalu masuk ke direktori proyek:
   ```bash
   cd Tugas_Besar
   ```

2. **Instal dependensi aplikasi web:**
   ```bash
   pip install -r requirements.txt
   ```
   > Catatan: `pywin32` hanya dibutuhkan di Windows untuk membaca file `.doc` biner asli melalui Microsoft Word COM. Sebagai alternatif lintas platform, sistem juga mendukung LibreOffice (`soffice --headless`).

3. **Jalankan aplikasi:**
   ```bash
   python app.py
   ```

4. **Buka di browser:**
   ```text
   http://127.0.0.1:5000
   ```

## Menjalankan Skrip Generator Korpus (Opsional)

Untuk mengunduh ulang atau membuat korpus baru dari OpenAlex / Wikipedia ID:

```bash
pip install -r data_sumber/requirements_generator.txt
python data_sumber/generate_dokumen.py
```

Sesuaikan variabel `SUMBER`, `TOPIK`, `TOTAL_DOKUMEN`, `OUTPUT_DIR`, dan `META_CSV_OUT` di bagian atas `data_sumber/generate_dokumen.py` sebelum menjalankannya.

## Catatan Teknis

- **Cache Otomatis:** Hasil ekstraksi teks disimpan di `.cache/extracted_cache.json` dan hasil preprocessing di-cache di memori per file berdasarkan `(path, ukuran, waktu ubah)`. Gunakan tombol **Indeks Ulang / Hapus Cache** di sidebar jika ada perubahan file di folder `dokumen/`.
- **Mode Debug Flask:** `use_reloader=False` sengaja diaktifkan di `app.py` agar tidak memunculkan proses ganda yang dapat bentrok dengan Microsoft Word COM saat membaca `.doc` biner di Windows.
- **Stopword:** Tambahkan atau ubah kata pada `src/stopwords_id.txt` lalu indeks ulang untuk memperbarui hasil filtering.
