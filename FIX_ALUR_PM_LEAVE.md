FIX ALUR PM LEAVE
=================

Perubahan utama:
1. Admin dan Admin Personalia memiliki akses penuh, termasuk dashboard, pengelolaan akun, pengajuan, riwayat, pengaturan, dan approval.
2. Admin Personalia mencari karyawan berdasarkan NIK lalu mengirim pengajuan kepada satu role: Foreman, Kepala, Mandor, Manager, atau HR.
3. Approval hanya tampil pada antrean role yang dituju. Approver selain Admin/Admin Personalia harus cocok dengan role tujuan dan nama akun yang dipilih pada pengajuan.
4. Persetujuan dari approver tujuan langsung mengubah status menjadi Disetujui. Penolakan mengubah status menjadi Ditolak [role].
5. Jatah cuti tahunan dapat diedit di Kelola Akun > Edit Akun. Default jatah adalah 12 hari.
6. Pemakaian jatah tahunan dihitung dan dipotong dari saldo hanya setelah status menjadi Disetujui. Hari yang melebihi saldo ditandai Unpaid; cuti khusus/sakit tidak memakai jatah tahunan.

Menjalankan:
1. Ekstrak ZIP ke folder baru.
2. Aktifkan virtual environment yang digunakan di komputer Anda.
3. Jalankan `pip install -r requirements.txt` bila dependensi belum tersedia.
4. Pastikan DATABASE_URL di app.py sesuai password dan nama database PostgreSQL lokal Anda.
5. Jalankan `python app.py`.

Catatan:
- Perubahan schema menggunakan CREATE/ALTER TABLE IF NOT EXISTS, tidak menghapus data lama.
- Buat backup database sebelum menjalankan aplikasi versi baru.
- Pastikan akun atasan memiliki Role yang tepat (Foreman, Kepala, Mandor, Manager, atau HR) dan nama/jabatan sesuai.
