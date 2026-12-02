PERBAIKAN PM LEAVE - APPROVAL & SALDO CUTI

Perubahan:
1. Admin Personalia dapat mengatur Jatah Cuti Tahunan (hari) pada formulir pengajuan.
2. Setiap pengajuan menyimpan username akun yang dipilih sebagai pihak Mengetahui dan username pihak Menyetujui.
3. Pengajuan masuk ke pihak Mengetahui terlebih dahulu. Setelah diketahui, pengajuan diteruskan ke role dan akun penyetuju yang dipilih Admin Personalia.
4. Approver biasa hanya melihat dan memproses pengajuan yang memang ditugaskan ke akunnya. Admin/Super Admin/Admin Personalia dapat melihat antrean untuk pemantauan.
5. Saldo cuti tahunan dihitung/dipotong hanya saat pengajuan berstatus Disetujui final.
6. Schema baru ditambahkan secara aman oleh ensure_db_schema saat aplikasi dijalankan; data lama tidak dihapus.

CARA MENJALANKAN (Windows PowerShell):
1. Ekstrak ZIP.
2. Buka folder PM_Leave.
3. Buat/aktifkan virtual environment bila diperlukan:
   python -m venv venv
   .\venv\Scripts\Activate.ps1
4. Pasang dependensi:
   python -m pip install -r requirements.txt
5. Atur DATABASE_URL sesuai password PostgreSQL lokal Anda. Contoh:
   $env:DATABASE_URL = "postgresql://postgres:PASSWORD_POSTGRES_ANDA@localhost:5432/pm_leave"
   $env:SECRET_KEY = "ganti-dengan-kunci-rahasia"
6. Jalankan:
   python app.py
7. Buka http://127.0.0.1:5000

PENTING:
- Pastikan akun atasan dibuat dengan role yang sama dengan pilihan penyetuju (Foreman, Kepala, Mandor, Manager, atau HR) dan akun aktif.
- Admin Personalia harus memilih akun Mengetahui dan akun Menyetujui dari daftar.
- Uji dahulu dengan data salinan/backup database. Jangan jalankan pada database produksi tanpa backup.
