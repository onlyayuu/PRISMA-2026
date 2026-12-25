# PRISMA (Platform Ringkasan & Intelligence Manajemen Organisasi)

**AXIS 2026 | Frontend Development Competition | GALAKSI 2026**

* **Kategori:** B (Organizational Management & Governance)
* **Tim:** ASURA
* **Perguruan Tinggi:** Universitas Ahmad Dahlan
* **Status proyek:** Siap dinilai

---

## 1. Ringkasan Proyek

Organisasi kemahasiswaan (seperti HIMA) sering menghadapi kendala dalam mengelola arsip kepengurusan lintas periode, memantau status pengajuan program kerja, dan mengevaluasi efektivitas kegiatan secara objektif. Data yang tersebar di berbagai dokumen terpisah membuat proses pengambilan keputusan untuk periode berikutnya menjadi lambat dan kurang terukur.

**PRISMA** hadir sebagai platform manajemen dan *intelligence* organisasi berbasis web yang menyatukan pengelolaan periode kepengurusan, struktur divisi dan anggota, siklus pengajuan hingga penyelesaian program kerja, serta evaluasi kinerja berbasis data. Melalui fitur analisis evaluasi otomatis dan rekomendasi periode berikutnya, pengurus dapat memantau tren performa organisasi, membandingkan anggaran rencana versus realisasi, dan mengidentifikasi kendala utama secara cepat dalam satu antarmuka yang bersih, responsif, dan mendukung mode terang/gelap.

---

## 2. Kategori Studi Kasus

* **A.** Business & Enterprise Digitalization: digitalisasi proses bisnis, produk, transaksi, dan persediaan.
* **B.** Organizational Management & Governance: pengajuan layanan, persetujuan, dan pemantauan administrasi organisasi.
* **C.** Collaborative Digital Enterprise Platform: manajemen proyek, kolaborasi, pembagian tugas, dan ringkasan aktivitas.

**Kategori terpilih:** **B. Organizational Management & Governance**  
Alasan kesesuaian: PRISMA berfokus pada tata kelola administrasi organisasi secara menyeluruh—mulai dari manajemen periode kepengurusan, struktur divisi dan anggota, alur status program kerja (*Draf*, *Diajukan*, *Disetujui*, *Ditolak*, *Selesai*), hingga evaluasi program dan penyusunan rekomendasi strategis untuk periode kepengurusan berikutnya.

---

## 3. Fitur Utama

| No. | Fitur | Peran pengguna | Keterangan |
| :--- | :--- | :--- | :--- |
| 1 | Navigasi ke fitur utama | Admin / Pengurus | Sidebar navigasi responsif ke halaman Dashboard, Periode Kepengurusan, Divisi & Anggota, Program Kerja, Evaluasi, Analisis Evaluasi, dan Rekomendasi Periode Berikutnya, dilengkapi *theme toggle* (terang/gelap). |
| 2 | Pencarian atau penyaringan data | Admin / Pengurus | Fitur pencarian global serta filter status program kerja (*Semua*, *Draf*, *Diajukan*, *Disetujui*, *Ditolak*, *Selesai*) untuk memudahkan penelusuran data secara instan. |
| 3 | Manajemen Organisasi & Siklus Program Kerja | Admin / Pengurus | Pengelolaan periode kepengurusan, pembagian divisi dan penambahan anggota melalui modal interaktif, pencatatan program kerja, serta pengisian form evaluasi program (target vs realisasi, rating 1–5, catatan kendala, dan unggah bukti). |
| 4 | Analisis Evaluasi & Rekomendasi Otomatis | Admin / Pengurus / Pembina | Visualisasi skor performa evaluasi, tren antarperiode, daftar kendala utama, perbandingan anggaran rencana vs realisasi, *pop-up* hasil analisis, serta rekomendasi keputusan per divisi untuk periode berikutnya. |

---

## 4. Teknologi yang Digunakan

* **Teknologi frontend:** HTML5, CSS3, JavaScript (Vanilla), Jinja2 Template Engine.
* **Sumber data:** API / Backend internal menggunakan Python (Flask) dengan SQLAlchemy ORM dan basis data PostgreSQL (Neon).
* **Hosting:** Vercel (Deployment) & Neon (Managed PostgreSQL).

---

## 5. Alur Pengguna

1. **Akses Landing Page & Autentikasi:** Pengguna membuka halaman utama (landing page) interaktif PRISMA, lalu masuk melalui tombol menuju halaman `/login`. Jika sesi masih aktif, sistem langsung mengarahkan pengguna ke Dashboard tanpa perlu login ulang.
2. **Menyiapkan Struktur Organisasi:** Pengurus memilih atau menambahkan **Periode kepengurusan**, kemudian mengelola **Divisi dan anggota** (termasuk menambah anggota baru melalui modal *Tambah anggota*).
3. **Mengelola Program Kerja:** Pengurus membuat dan memantau daftar program kerja, menyaring berdasarkan status (*Draf* hingga *Selesai*), serta membuka detail program melalui tombol **Detail** (`/programs/<id>/`).
4. **Evaluasi & Analisis:** Untuk program yang telah selesai, pengguna mengisi **Evaluasi program** (realisasi peserta/pembicara, anggaran, rating 1–5, dan catatan). Setelah disimpan, pengguna dapat melihat **Analisis evaluasi** (skor performa, tren periode, anggaran vs realisasi) serta membuka **Rekomendasi periode berikutnya** untuk dasar pengambilan keputusan.

---

## 6. Menjalankan Karya

### Prasyarat
* Python 3.10 atau lebih baru
* PostgreSQL (opsional untuk lokal, atau gunakan URL Neon PostgreSQL)

### Instalasi dan Menjalankan Secara Lokal
```bash
# 1. Clone repository
git clone [https://github.com/](https://github.com/)[username]/[nama-repo].git
cd PRISMA-2026

# 2. Buat dan aktifkan virtual environment
python -m venv venv
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# macOS / Linux:
source venv/bin/activate

# 3. Install dependensi
pip install -r requirements.txt

# 4. Atur environment variables (.env)
# SECRET_KEY=kunci_rahasia_anda
# DATABASE_URL=postgresql://user:password@host/dbname
# RUN_DB_CREATE_ALL=true

# 5. Jalankan aplikasi Flask
python app.py
Akses aplikasi melalui browser di http://127.0.0.1:5000.
```

## 7. Pengujian Fungsional

| Skenario | Hasil yang diharapkan | Hasil aktual | Status |
| :--- | :--- | :--- | :--- |
| Buka menu utama | Halaman tujuan tampil | Seluruh menu sidebar (Dashboard, Periode, Divisi, Program Kerja, Evaluasi, Analisis, Rekomendasi) tampil sesuai rute | Lulus |
| Coba fitur utama | Hasil sesuai tugas pengguna | Login, tambah/filter program kerja, pengisian evaluasi, serta tampilan hasil analisis dan rekomendasi berjalan lancar | Lulus |
| Navigasi papan ketik | Fokus dapat diikuti | Input form, tombol aksi, dan navigasi modal dapat diakses menggunakan tombol `Tab` dan `Enter` | Lulus |
| Tampilan mobile | Antarmuka responsif | Tata letak dashboard, tabel, kartu metrik, dan sidebar beradaptasi dengan baik di layar ponsel | Lulus |

---

## 8. Tautan Karya

* **Website yang sudah di-deploy:** [https://...]
* **Repository source code:** [https://github.com/...]
* **Video demo (maksimal 3 menit):** [https://...]
* **Dokumen ringkasan PDF (3 sampai 5 halaman):** [Tautan atau nama file]

*Pastikan seluruh tautan dapat diakses oleh dewan juri selama penjurian.*

---

## 9. Akun Demonstrasi untuk Juri

Aplikasi memerlukan login untuk mengakses dashboard dan fitur manajemen organisasi. Kredensial akun demonstrasi dikirimkan melalui kanal pengumpulan resmi atau jalur privat panitia, bukan dicantumkan di README publik.

---

## 10. Tim Pengembang

* **Galuh Ayu Cahyaningrum** — Project Lead & System Analyst
* **Anto** — UI/UX & Frontend
* **Raihan** — Backend & Database
* **Delila** — Intelligence Engine & QA

*(Seluruh anggota telah menyetujui publikasi nama pada repository ini.)*

---

## 11. Lisensi dan Atribusi

Proyek ini dibuat untuk keperluan kompetisi **AXIS 2026 | Frontend Development Competition | GALAKSI 2026**.  
Library, framework, dan layanan pihak ketiga yang digunakan antara lain:
* **Flask & Jinja2** — BSD-3-Clause License
* **SQLAlchemy** — MIT License
* **psycopg2-binary** — LGPL with exceptions
* **Vercel & Neon PostgreSQL** — Layanan deployment dan basis data

---

**AXIS 2026**  
*Where Innovation Meets Web Technology.*
