
from app import db_connect
from werkzeug.security import check_password_hash

with db_connect() as conn, conn.cursor() as cur:
    cur.execute("""
        SELECT username, password
        FROM users
        WHERE LOWER(username) IN ('kepala', 'mandor')
    """)
    rows = cur.fetchall()

for row in rows:
    username = row["username"]
    hashed = row["password"]

    if username.lower() == "kepala":
        cocok = check_password_hash(hashed, "Kepala123!")
    else:
        cocok = check_password_hash(hashed, "Mandor123!")

    print(username, "PASSWORD COCOK:", cocok)
