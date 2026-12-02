# PM Leave - Admin + PostgreSQL

## Fitur Admin
- Dashboard akun: total, aktif, nonaktif, role, aktivitas terbaru.
- NIK tampil di dashboard dan daftar akun.
- Kelola Akun: cari, filter role/status, edit, aktifkan/nonaktifkan.
- Pengaturan Akun: daftar akun dan tombol **+ Tambah Akun**.
- Form **Tambah Akun** sengaja tersembunyi dan baru muncul di bawah tabel setelah tombol diklik.
- Password akun tetap disimpan dalam bentuk hash Werkzeug.

## 1. Install dependency
```powershell
pip install -r requirements.txt
```

## 2. Set PostgreSQL connection
PowerShell:
```powershell
$env:DATABASE_URL="postgresql://postgres:PASSWORD@localhost:5432/palma_leave"
```
Sesuaikan database, username, dan password PostgreSQL kamu.

## 3. Jalankan aplikasi
```powershell
python app.py
```
Saat aplikasi dijalankan, kolom berikut otomatis ditambahkan ke tabel `users` jika belum ada:
- `nik`
- `is_active`
- `last_login`
- `created_at`
- `updated_at`

## 4. Buat akun Admin
Setelah `DATABASE_URL` benar:
```powershell
python create_admin.py
```
Default jika dikosongkan:
- username: `admin`
- password: `admin123`

Setelah login, gunakan **Pengaturan Akun > Tambah Akun** untuk membuat akun berikutnya.

## Struktur users yang digunakan
Kolom utama yang dipakai:
`id, username, password, name, email, department, position, role, phone, nik, is_active, last_login, created_at, updated_at`

Data lama seperti username `nurfazila`, `foreman`, `manager`, dan `hr` tetap digunakan. Kode tidak mengganti hash password yang sudah ada.
