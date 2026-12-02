-- PM Leave Admin fields for PostgreSQL
-- Aman dijalankan berulang kali karena memakai IF NOT EXISTS.

ALTER TABLE users ADD COLUMN IF NOT EXISTS nik VARCHAR(50);
ALTER TABLE users ADD COLUMN IF NOT EXISTS is_active BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login TIMESTAMP;
ALTER TABLE users ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE users ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

-- Contoh pengisian NIK akun lama (ubah sesuai NIK sebenarnya):
-- UPDATE users SET nik='1234567890' WHERE username='nurfazila';
-- UPDATE users SET nik='1234567891' WHERE username='foreman';
-- UPDATE users SET nik='1234567892' WHERE username='manager';
-- UPDATE users SET nik='1234567893' WHERE username='hr';
