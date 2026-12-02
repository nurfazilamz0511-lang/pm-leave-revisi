PM Leave - Integrasi Admin Personalia

1. Cadangkan app.py lama sebelum menggantinya.
2. Ganti app.py dengan app.py dari paket ini.
3. Salin templates/pengajuan_personalia.html ke folder templates project Anda.
4. Pastikan akun yang dipakai memiliki role persis: Admin Personalia.
5. Pastikan akun Super Admin memiliki role persis: Admin.
6. Jalankan app.py; ensure_db_schema menambahkan kolom baru tanpa menghapus data.

Catatan:
- Kolom annual_leave_quota ditambahkan ke users dengan default 12 hari.
- Jika tiap karyawan memiliki jatah berbeda, ubah annual_leave_quota di database.
- Pengajuan baru ditujukan langsung ke Foreman, Manager, atau HR yang dipilih.
- Tipe cuti disimpan saat pengajuan dibuat. Riwayat lama akan menampilkan '-' untuk tipe yang belum tersimpan.
- Hitungan jumlah hari saat ini menggunakan hari kalender (termasuk akhir pekan).

REVISI APPROVAL (27-10-2026)
- Menu approval memakai label yang sama: "Approval" untuk semua role.
- Super Admin/Admin/Admin Personalia dapat melihat antrean semua status Menunggu; role Foreman, Kepala, Mandor, Manager, dan HR hanya melihat antrean sesuai tahap role masing-masing.
- Nama "Mengetahui" dan "Menyetujui" disimpan pada kolom database terpisah. Kolom menyetujui_manager ditambahkan otomatis oleh ensure_db_schema().
- Daftar nama approver pada formulir diambil dari akun aktif PostgreSQL, bukan nama hardcoded. Pilihan nama penyetuju mengikuti jabatan yang dipilih.
- Saat proses approval, role biasa wajib cocok dengan tahap dan nama penyetuju yang tersimpan. Riwayat tindakan dicatat ke tabel approval_history.
- Pastikan DATABASE_URL menunjuk ke database PostgreSQL PM Leave yang benar, lalu jalankan aplikasi agar migrasi kolom otomatis diterapkan.
