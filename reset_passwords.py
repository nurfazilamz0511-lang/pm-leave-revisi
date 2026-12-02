
from werkzeug.security import generate_password_hash
from app import db_connect

accounts = {
    "foreman": "foreman123",
    "manager": "manager123",
    "hr": "hr123",
    "admin1": "admin123",
}

with db_connect() as conn, conn.cursor() as cur:
    for username, password in accounts.items():
        cur.execute(
            """
            UPDATE users
            SET password = %s,
                is_active = TRUE,
                updated_at = CURRENT_TIMESTAMP
            WHERE username = %s
            RETURNING username
            """,
            (generate_password_hash(password), username),
        )
        result = cur.fetchone()

        if result:
            print(f"Berhasil reset: {username}")
        else:
            print(f"AKUN TIDAK DITEMUKAN: {username}")

    conn.commit()

print("Selesai. Password akun yang ditemukan sudah diperbarui.")
