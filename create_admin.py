import os
import psycopg
from werkzeug.security import generate_password_hash

DATABASE_URL = os.environ.get("DATABASE_URL", "")
if not DATABASE_URL:
    raise SystemExit("DATABASE_URL belum diisi.")

username = input("Username Admin [admin]: ").strip() or "admin"
password = input("Password Admin [admin123]: ").strip() or "admin123"
name = input("Nama Admin [Administrator]: ").strip() or "Administrator"
email = input("Email Admin [admin@palma.local]: ").strip() or "admin@palma.local"
nik = input("NIK Admin: ").strip()

with psycopg.connect(DATABASE_URL) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM users WHERE username=%s", (username,))
        if cur.fetchone():
            raise SystemExit(f"Username '{username}' sudah ada.")
        cur.execute("""
            INSERT INTO users (username, password, name, email, department, position, role, phone, nik, is_active, created_at, updated_at)
            VALUES (%s,%s,%s,%s,%s,%s,'Admin',%s,%s,TRUE,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
        """, (username, generate_password_hash(password), name, email, "IT", "Administrator", "08xxxxxxxxxx", nik))
    conn.commit()
print(f"Admin '{username}' siap digunakan.")
