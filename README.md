# PM Leave — PostgreSQL

Aplikasi Flask PM Leave dengan data akun, pengajuan cuti, dan riwayat approval tersimpan di PostgreSQL. Foto profil disimpan di `static/uploads/profiles/` dan nama file tersimpan di kolom `users.profile_photo`.

## 1. Persiapan
Buka PowerShell pada folder ini lalu jalankan:
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 2. Atur koneksi PostgreSQL
Default koneksi yang dipakai aplikasi: `postgresql://postgres:dila123@localhost:5432/pm_leave`. Jika password atau nama database berbeda, atur di PowerShell (ganti sesuai konfigurasi komputer kamu):
```powershell
$env:DATABASE_URL="postgresql://postgres:PASSWORD_KAMU@localhost:5432/pm_leave"
```
Pastikan database `pm_leave` sudah dibuat dan service PostgreSQL aktif. Aplikasi membuat tabel `users`, `leave_requests`, dan `approval_history` bila belum ada, serta menambah kolom yang diperlukan tanpa menghapus data yang ada.

## 3. Jalankan
```powershell
python app.py
```
Buka http://127.0.0.1:5000

## Akun demo
Akun demo hanya otomatis dibuat bila tabel `users` benar-benar kosong:
- Employee: `nurfazila` / `password123`
- Foreman: `foreman` / `foreman123`
- Manager: `manager` / `manager123`
- HR: `hr` / `hr123`

Untuk Admin Personalia, gunakan akun yang sudah ada di database atau tambahkan melalui SQL/manajemen akun. Role `Admin` dan `Admin Personalia` dapat membuka menu Kelola Akun.

## Catatan
- Pengajuan cuti dan tindakan approval disimpan ke PostgreSQL, tidak lagi di list Python.
- Foto profil maksimum 5 MB, format PNG/JPG/JPEG/WEBP.
- Bila tabel `users` lama memiliki struktur sangat berbeda, backup database dahulu dan kirim pesan error persisnya untuk penyesuaian.
