from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, date
from pathlib import Path
import os
import uuid

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
UPLOAD_DIR = Path(app.root_path) / "static" / "uploads" / "profiles"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
# Sesuaikan password jika berbeda dengan PostgreSQL lokal Anda.
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:dila123@localhost:5432/pm_leave")


ROLE_STATUS = {
    "Mengetahui": "Menunggu Mengetahui",
    "Foreman": "Menunggu Foreman",
    "Mandor": "Menunggu Mandor",
    "Kepala": "Menunggu Kepala",
    "Manager": "Menunggu Manager",
    "HR": "Menunggu HR",
}

NEXT_STATUS = {role: "Disetujui" for role in ROLE_STATUS}

REJECTION_STATUS = {
    "Foreman": "Ditolak Foreman",
    "Mandor": "Ditolak Mandor",
    "Kepala": "Ditolak Kepala",
    "Manager": "Ditolak Manager",
    "HR": "Ditolak HR",
}


def db_connect():
    if not psycopg:
        raise RuntimeError("Dependensi psycopg belum terpasang. Jalankan pip install -r requirements.txt")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)


def ensure_db_schema():
    """Buat tabel yang dibutuhkan tanpa menghapus data yang sudah ada."""
    with db_connect() as conn, conn.cursor() as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS users (
            id BIGSERIAL PRIMARY KEY, username VARCHAR(80) UNIQUE NOT NULL,
            password TEXT NOT NULL, name VARCHAR(160) NOT NULL, email VARCHAR(180) NOT NULL DEFAULT '',
            department VARCHAR(120) NOT NULL DEFAULT '', position VARCHAR(120) NOT NULL DEFAULT '',
            role VARCHAR(60) NOT NULL DEFAULT 'Employee', phone VARCHAR(40) NOT NULL DEFAULT '',
            nik VARCHAR(60), is_active BOOLEAN NOT NULL DEFAULT TRUE, last_login TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            profile_photo VARCHAR(255),
            annual_leave_quota INTEGER NOT NULL DEFAULT 12
        )""")
        # Tambahkan kolom bila tabel users sudah ada dari versi sebelumnya.
        for col, definition in [
            ("nik", "VARCHAR(60)"), ("is_active", "BOOLEAN NOT NULL DEFAULT TRUE"),
            ("last_login", "TIMESTAMP"), ("created_at", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"),
            ("updated_at", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"), ("profile_photo", "VARCHAR(255)"),
            ("annual_leave_quota", "INTEGER NOT NULL DEFAULT 12")]:
            cur.execute(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {col} {definition}")
        cur.execute("""CREATE TABLE IF NOT EXISTS leave_requests (
            id BIGSERIAL PRIMARY KEY, employee VARCHAR(80) NOT NULL REFERENCES users(username) ON UPDATE CASCADE,
            employee_name VARCHAR(160) NOT NULL, type VARCHAR(80) NOT NULL,
            start_date DATE NOT NULL, end_date DATE NOT NULL, days INTEGER NOT NULL,
            reason TEXT NOT NULL, status VARCHAR(80) NOT NULL DEFAULT 'Menunggu Foreman',
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            jenis_cuti VARCHAR(80),
            tipe_cuti VARCHAR(40),
            tgl_masuk DATE,
            assigned_role VARCHAR(60),
            sisa_cuti INTEGER
        )""")
        # Tambahkan kolom pada tabel leave_requests yang sudah ada.
        for col, definition in [
            ("jenis_cuti", "VARCHAR(80)"),
            ("tipe_cuti", "VARCHAR(40)"),
            ("tgl_masuk", "DATE"),
            ("assigned_role", "VARCHAR(60)"),
            ("sisa_cuti", "INTEGER"),
            ("cuti_days", "INTEGER"),
            ("unpaid_days", "INTEGER")
        ]:
            cur.execute(f"ALTER TABLE leave_requests ADD COLUMN IF NOT EXISTS {col} {definition}")
        # Kompatibilitas dengan database lama yang masih mewajibkan kolom start/end.
        cur.execute("ALTER TABLE leave_requests ADD COLUMN IF NOT EXISTS start DATE")
        cur.execute("ALTER TABLE leave_requests ADD COLUMN IF NOT EXISTS end_date DATE")
        cur.execute("UPDATE leave_requests SET jenis_cuti = type WHERE jenis_cuti IS NULL")
        # Kolom nama atasan untuk formulir Admin Personalia.
        for col in [
            "mengetahui_manager_1",
            "mengetahui_manager_2",
            "menyetujui_foreman",
            "menyetujui_kepala",
            "menyetujui_mandor",
            "menyetujui_hr",
            "menyetujui_manager",
        ]:
            cur.execute(
                f"ALTER TABLE leave_requests ADD COLUMN IF NOT EXISTS {col} VARCHAR(160)"
            )
        cur.execute("""CREATE TABLE IF NOT EXISTS approval_history (
            id BIGSERIAL PRIMARY KEY, request_id BIGINT NOT NULL REFERENCES leave_requests(id) ON DELETE CASCADE,
            role VARCHAR(60) NOT NULL, action VARCHAR(40) NOT NULL, approver_name VARCHAR(160) NOT NULL,
            acted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        # Penugasan eksplisit agar hanya orang yang dipilih Admin Personalia yang dapat memproses.
        cur.execute("ALTER TABLE leave_requests ADD COLUMN IF NOT EXISTS mengetahui_username VARCHAR(80)")
        cur.execute("ALTER TABLE leave_requests ADD COLUMN IF NOT EXISTS assigned_approver_username VARCHAR(80)")
        cur.execute("ALTER TABLE leave_requests ADD COLUMN IF NOT EXISTS final_approver_role VARCHAR(60)")
        cur.execute("""
            ALTER TABLE leave_requests
            ADD COLUMN IF NOT EXISTS second_approver_username VARCHAR(80)
        """)
                
        

        # Buat akun demo hanya jika tabel users masih kosong; akun yang ada tidak ditimpa.
        cur.execute("SELECT COUNT(*) AS n FROM users")
        if cur.fetchone()["n"] == 0:
            demos = [
                ("nurfazila", "password123", "Nur Fazila", "nurfazila@palma.local", "Human Resources", "Employee", "Employee", "08xxxxxxxxxx"),
                ("foreman", "foreman123", "Budi Foreman", "foreman@palma.local", "Operational", "Foreman", "Foreman", "08xxxxxxxx11"),
                ("manager", "manager123", "Andi Manager", "manager@palma.local", "Operational", "Manager", "Manager", "08xxxxxxxx22"),
                ("hr", "hr123", "Siti HR", "hr@palma.local", "Human Resources", "HR", "HR", "08xxxxxxxx33"),
            ]
            for username, password, name, email, dept, position, role, phone in demos:
                cur.execute("INSERT INTO users (username,password,name,email,department,position,role,phone) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                            (username, generate_password_hash(password), name, email, dept, position, role, phone))
        conn.commit()


def user_by_username(username):
    if not username: return None
    with db_connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM users WHERE username=%s", (username,))
        return cur.fetchone()


def current_user():
    return user_by_username(session.get("user"))


def is_logged_in(): return current_user() is not None

def can_approve(role): return role in ROLE_STATUS or role in {"Super Admin", "Admin", "Admin Personalia"}

def is_admin(user=None):
    """Hanya Super Admin yang boleh mengelola akun."""
    user = user or current_user()
    return bool(user and user.get("role") in {"Super Admin", "Admin"})

def require_login():
    if not is_logged_in(): return redirect(url_for("login"))
    return None

def require_admin():
    guard = require_login()
    if guard: return guard
    if not is_admin():
        flash("Halaman kelola akun hanya dapat diakses Super Admin.", "error")
        return redirect(url_for("dashboard"))
    return None

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def leave_dict(row):
    d = dict(row)

    start_date = d.pop("start_date", None) or d.get("start")
    end_date = d.pop("end_date", None) or d.get("end")

    d["start"] = start_date.isoformat() if start_date else "-"
    d["end"] = end_date.isoformat() if end_date else "-"

    created = d.pop("created_at", None)
    d["created"] = created.strftime("%d %b %Y") if created else "-"

    with db_connect() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT role,
                   action,
                   approver_name AS by,
                   TO_CHAR(acted_at, 'DD Mon YYYY HH24:MI') AS at
            FROM approval_history
            WHERE request_id = %s
            ORDER BY id
        """, (d["id"],))
        d["history"] = [dict(x) for x in cur.fetchall()]

    d["approved_by"] = [
        f'{h["role"]} - {h["by"]}'
        for h in d["history"]
        if h["action"] == "Disetujui"
    ]

    return d


def requests_for_user(username):
    with db_connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM leave_requests WHERE employee=%s ORDER BY created_at DESC, id DESC", (username,))
        rows = cur.fetchall()
    return [leave_dict(r) for r in rows]

def all_requests(status=None):
    with db_connect() as conn, conn.cursor() as cur:
        if status:
            cur.execute("SELECT * FROM leave_requests WHERE status=%s ORDER BY created_at, id", (status,))
        else: 
            cur.execute("SELECT * FROM leave_requests ORDER BY created_at DESC, id DESC")
        rows = cur.fetchall()
    return [leave_dict(r) for r in rows]

@app.context_processor
def inject_globals():
    user = current_user()
    return {"account": user or {"name":"Guest", "position":"", "email":"", "username":"", "profile_photo":None},
            "current_year": datetime.now().year, "current_role": user["role"] if user else None,
            "can_approve": can_approve(user["role"]) if user else False, "is_admin": is_admin(user)}

@app.route("/")
def index(): return redirect(url_for("dashboard" if is_logged_in() else "login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        try: user = user_by_username(username)
        except Exception as exc:
            flash("Tidak dapat terhubung ke PostgreSQL. Periksa DATABASE_URL dan pastikan service PostgreSQL aktif.", "error")
            app.logger.error("Login database error: %s", exc)
            return render_template("login.html")
        if user and not user.get("is_active", True):
            flash("Akun Anda sedang nonaktif. Hubungi Admin Personalia.", "error")
        elif user and check_password_hash(user["password"], password):
            session["user"] = username
            with db_connect() as conn, conn.cursor() as cur:
                cur.execute("UPDATE users SET last_login=CURRENT_TIMESTAMP, updated_at=CURRENT_TIMESTAMP WHERE username=%s", (username,))
                conn.commit()
            flash(f"Selamat datang, {user['name']}.", "success")
            return redirect(url_for("dashboard"))
        else: flash("Username atau password salah.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear(); flash("Anda telah keluar dari PM Leave.", "success"); return redirect(url_for("login"))


@app.route("/dashboard")
def dashboard():
    guard = require_login()
    if guard:
        return guard

    user = current_user()

    # Semua role menggunakan dashboard Super Admin
    with db_connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) AS total FROM users")
        total_accounts = cur.fetchone()["total"]

        cur.execute("""
            SELECT COUNT(*) AS total
            FROM users
            WHERE COALESCE(is_active, TRUE) = TRUE
        """)
        active_accounts = cur.fetchone()["total"]

        cur.execute("SELECT role, COUNT(*) AS total FROM users GROUP BY role")
        roles = {row["role"]: row["total"] for row in cur.fetchall()}

        cur.execute("""
            SELECT username, name, role, last_login, nik
            FROM users
            ORDER BY last_login DESC NULLS LAST
            LIMIT 8
        """)
        activities = cur.fetchall()

    return render_template(
        "admin_dashboard.html",
        active="dashboard",
        total_accounts=total_accounts,
        active_accounts=active_accounts,
        inactive_accounts=total_accounts - active_accounts,
        roles=roles,
        activities=activities,
        account=user,
        current_role=user["role"]
    )

@app.route("/pengajuan-personalia", methods=["GET", "POST"])
def pengajuan_personalia():
    guard = require_login()
    if guard:
        return guard

    user = current_user()
    if user.get("role") not in {"Admin Personalia", "Super Admin", "Admin"}:
        flash("Halaman ini hanya dapat diakses Admin Personalia atau Super Admin.", "error")
        return redirect(url_for("dashboard"))

    nik = request.values.get("nik", "").strip()
    employee = None
    leave_history = []
    sisa_cuti = 12
    
    approvers = {
        "managers": [],
        "foremen": [],
        "kepala": [],
        "mandor": []
    }
 
    try:
        with db_connect() as conn, conn.cursor() as cur:
            # Ambil seluruh akun atasan yang aktif dari PostgreSQL.
            cur.execute("""
                SELECT username, name, role, position
                FROM users
                WHERE COALESCE(is_active, TRUE) = TRUE
                ORDER BY name
            """)
            all_users = cur.fetchall()

            def has_title(person, *keywords):
                role = (person.get("role") or "").strip().lower()
                position = (person.get("position") or "").strip().lower()

                return any(
                    keyword.lower() in role or keyword.lower() in position
                    for keyword in keywords
                )

            approvers["managers"] = [
                p for p in all_users if has_title(p, "manager")
            ]
            approvers["hrs"] = [p for p in all_users if has_title(p, "hr")]
            approvers["foremen"] = [
                p for p in all_users if has_title(p, "foreman")
            ]
            approvers["kepala"] = [
                p for p in all_users if has_title(p, "kepala")
            ]
            approvers["mandor"] = [
                p for p in all_users if has_title(p, "mandor")
            ]

            # Lanjutkan dengan kode if request.method == "POST"
            # yang sudah ada di route kamu.
            if request.method == "POST":
                    nik = request.form.get("nik", "").strip()
                    jenis_cuti = request.form.get("jenis_cuti", "").strip()
                    tujuan_role = request.form.get("tujuan_role", "").strip()
                    start_raw = request.form.get("start_date", "").strip()
                    end_raw = request.form.get("end_date", "").strip()
                    masuk_raw = request.form.get("tgl_masuk", "").strip()
                    reason = request.form.get("alasan", "").strip()

                    # Manager yang mengetahui pengajuan cuti
                    manager = request.form.get("mengetahui_manager", "").strip()
                    manager_1 = manager or None
                    manager_2 = None  # Kolom lama tetap dipertahankan

                   
                    # Ambil pilihan penyetuju dari dropdown nama||jabatan
                    pilihan_penyetuju = request.form.get("menyetujui_nama", "").strip()

                    if "||" in pilihan_penyetuju:
                        nama_atasan, tujuan_role = pilihan_penyetuju.rsplit("||", 1)
                    else:
                        # Kompatibilitas jika form masih memakai dropdown jabatan terpisah
                        nama_atasan = pilihan_penyetuju
                        tujuan_role = request.form.get("menyetujui_role", "").strip()

                    nama_atasan = nama_atasan.strip()
                    tujuan_role = tujuan_role.strip()

                    # Jabatan yang boleh menjadi penyetuju
                    if tujuan_role not in {"Foreman", "Kepala", "Mandor", "Manager", "HR"}:
                        flash("Pilih jabatan approver yang valid.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))

                    if not nama_atasan:
                        flash("Pilih nama atasan yang menyetujui pengajuan.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))

                    foreman = nama_atasan if tujuan_role == "Foreman" else ""
                    kepala = nama_atasan if tujuan_role == "Kepala" else ""
                    mandor = nama_atasan if tujuan_role == "Mandor" else ""
                    hr_name = nama_atasan if tujuan_role == "HR" else ""
                    manager_name = nama_atasan if tujuan_role == "Manager" else ""

                    # Validasi jabatan atasan
                    if tujuan_role not in ROLE_STATUS:
                        flash("Pilih jabatan approver yang valid.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))

                    if not nama_atasan:
                        flash("Pilih nama atasan yang menyetujui pengajuan.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))

                    cur.execute("""
                        SELECT 1 FROM users
                        WHERE name = %s AND role = %s
                          AND COALESCE(is_active, TRUE) = TRUE
                        LIMIT 1
                    """, (nama_atasan, tujuan_role))
                    if not cur.fetchone():
                        flash("Nama penyetuju tidak cocok dengan jabatan atau akun tidak aktif.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))

                    # Validasi jenis cuti
                    if jenis_cuti not in {"Cuti Khusus", "Cuti Tahunan", "Sakit"}:
                        flash("Pilih jenis cuti yang valid.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))

                    # Validasi tanggal
                    try:
                        start_date = datetime.strptime(start_raw, "%Y-%m-%d").date()
                        end_date = datetime.strptime(end_raw, "%Y-%m-%d").date()
                        tgl_masuk = datetime.strptime(masuk_raw, "%Y-%m-%d").date()
                    except (ValueError, TypeError):
                        flash("Tanggal pengajuan belum valid.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))

                    days = (end_date - start_date).days + 1

                    if days <= 0 or tgl_masuk <= end_date or not reason.strip():
                        flash(
                            "Periksa tanggal mulai, tanggal selesai, tanggal masuk kembali, dan alasan cuti.",
                            "error"
                        )
                        return redirect(url_for("pengajuan_personalia", nik=nik))

                    # Cari karyawan berdasarkan NIK
                    cur.execute("""
                        SELECT username, name, nik, position, department,
                            COALESCE(annual_leave_quota, 12) AS annual_leave_quota
                        FROM users
                        WHERE nik = %s AND COALESCE(is_active, TRUE) = TRUE
                        ORDER BY id
                        LIMIT 1
                    """, (nik,))

                    employee = cur.fetchone()

                    if not employee:
                        flash("NIK karyawan tidak ditemukan atau akun tidak aktif.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))

                    # Admin Personalia dapat mengatur jatah cuti tahunan saat membuat pengajuan.
                    try:
                        quota_input = max(0, min(365, int(request.form.get("annual_leave_quota", employee["annual_leave_quota"] or 12))))
                    except (TypeError, ValueError):
                        flash("Jatah cuti tahunan harus berupa angka 0 sampai 365.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))
                    cur.execute("UPDATE users SET annual_leave_quota = %s, updated_at = CURRENT_TIMESTAMP WHERE username = %s",
                                (quota_input, employee["username"]))
                    employee["annual_leave_quota"] = quota_input

                    # Validasi bahwa setiap nama yang dipilih memang ada pada akun aktif.
                    active_names = {(p.get("name") or "").strip() for p in all_users}
                    if any(name and name not in active_names for name in
                        [manager_1, manager_2, foreman, kepala, mandor, hr_name, manager_name]):
                        flash("Nama atasan tidak valid. Pilih kembali dari daftar.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))
                    # Hanya pengajuan Cuti Tahunan yang sudah disetujui final dihitung.
                    # Untuk data lama tanpa cuti_days, hitung seluruh hari pengajuan lama.
                    cur.execute("""
                    SELECT COALESCE(SUM(
                        CASE
                            WHEN cuti_days IS NOT NULL THEN cuti_days
                            ELSE days
                        END
                    ), 0) AS used
                    FROM leave_requests
                    WHERE employee = %s
                    AND status = 'Disetujui'
                    AND COALESCE(jenis_cuti, type) = 'Cuti Tahunan'
                    """, (employee["username"],))
                    used = int(cur.fetchone()["used"] or 0)
                    quota = max(0, int(employee["annual_leave_quota"] or 12))
                    available = max(0, quota - used)

                    if jenis_cuti == "Cuti Tahunan":
                        cuti_days = min(days, available)
                        unpaid_days = max(0, days - cuti_days)
                        if unpaid_days == 0:
                            tipe_cuti = "Cuti"
                        elif cuti_days > 0:
                            tipe_cuti = "Cuti dan Unpaid"
                        else:
                            tipe_cuti = "Unpaid"
                        # Nilai ini adalah perkiraan saldo setelah disetujui.
                        sisa_cuti = max(0, available - cuti_days)
                    else:
                        # Cuti Khusus dan Sakit tidak memakai jatah tahunan.
                        cuti_days = 0
                        unpaid_days = 0
                        tipe_cuti = jenis_cuti
                        sisa_cuti = available
                    # Resolusi username untuk penugasan berdasarkan akun aktif, bukan sekadar nama tampilan.
                    knowing_username = None
                    if manager_1:
                        # Akun Mengetahui harus Manager atau HR yang aktif.
                        cur.execute("""
                            SELECT username FROM users
                            WHERE name = %s
                              AND role IN ('Manager', 'HR')
                              AND COALESCE(is_active, TRUE) = TRUE
                            ORDER BY id LIMIT 1
                        """, (manager_1,))
                        knowing_row = cur.fetchone()
                        knowing_username = knowing_row["username"] if knowing_row else None
                        if not knowing_username:
                            flash("Akun Mengetahui tidak ditemukan, tidak aktif, atau bukan Manager/HR.", "error")
                            return redirect(url_for("pengajuan_personalia", nik=nik))

                    cur.execute("""
                        SELECT username FROM users
                        WHERE name = %s AND role = %s
                          AND COALESCE(is_active, TRUE) = TRUE
                        ORDER BY id LIMIT 1
                    """, (nama_atasan, tujuan_role))
                    assigned_row = cur.fetchone()
                    assigned_username = assigned_row["username"] if assigned_row else None
                    if not assigned_username:
                        flash("Akun penyetuju tidak ditemukan atau tidak aktif.", "error")
                        return redirect(url_for("pengajuan_personalia", nik=nik))

                    # Urutan baru: akun Menyetujui menerima pengajuan terlebih dahulu.
                    # Tahap Mengetahui baru aktif setelah approver pertama menyetujui.
                    initial_status = ROLE_STATUS[tujuan_role]

                    cur.execute("""
                        INSERT INTO leave_requests (
                            employee, employee_name, type, start_date, end_date,
                            start, "end", days, reason, status, jenis_cuti,
                            tipe_cuti, tgl_masuk, assigned_role, sisa_cuti,
                            mengetahui_manager_1, mengetahui_manager_2,
                            menyetujui_foreman, menyetujui_kepala, menyetujui_mandor, menyetujui_hr, menyetujui_manager,
                            cuti_days, unpaid_days, mengetahui_username,
                            assigned_approver_username, final_approver_role
                        ) VALUES (
                            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s
                        )
                    """, (
                        employee["username"], employee["name"], jenis_cuti,
                        start_date, end_date, start_date, end_date, days, reason,
                        initial_status, jenis_cuti, tipe_cuti, tgl_masuk,
                        tujuan_role, sisa_cuti, manager_1 or None, manager_2 or None,
                        foreman or None, kepala or None, mandor or None, hr_name or None, manager_name or None,
                        cuti_days, unpaid_days, knowing_username, assigned_username, tujuan_role,
                    ))
                    conn.commit()
                    flash(
                        f"Pengajuan tersimpan. Tipe cuti: {tipe_cuti}. Pengajuan dikirim ke {tujuan_role}.",
                        "success",
                    )
                    return redirect(url_for("pengajuan_personalia", nik=nik))

            if nik:
                    cur.execute("""
                        SELECT username, name, nik, position, department,
                            COALESCE(annual_leave_quota, 12) AS annual_leave_quota
                        FROM users
                        WHERE nik = %s AND COALESCE(is_active, TRUE) = TRUE
                        ORDER BY id LIMIT 1
                    """, (nik,))
                    employee = cur.fetchone()
                    if employee:
                        cur.execute("""
                            SELECT COALESCE(SUM(COALESCE(cuti_days, days)), 0) AS used
                            FROM leave_requests
                            WHERE employee=%s AND status='Disetujui'
                            AND COALESCE(jenis_cuti, type)='Cuti Tahunan'
                        """, (employee["username"],))
                        used = int(cur.fetchone()["used"] or 0)
                    sisa_cuti = max(0, int(employee["annual_leave_quota"] or 12) - used)
                    cur.execute("""
                        SELECT * FROM leave_requests
                        WHERE employee = %s
                        ORDER BY created_at DESC, id DESC
                    """, (employee["username"],))
                    leave_history = [leave_dict(row) for row in cur.fetchall()]

    except Exception as exc:
        app.logger.exception("Admin Personalia leave form failed")
        flash(f"Terjadi kesalahan saat memproses pengajuan: {exc}", "error")

    return render_template(
        "pengajuan_personalia.html",
        active="pengajuan_personalia",
        nik=nik,
        employee=employee,
        leave_history=leave_history,
        approvers=approvers,
        sisa_cuti=sisa_cuti,
    )


@app.route("/riwayat-cuti")
def riwayat_cuti():
    guard = require_login()
    if guard:
        return guard
    user = current_user()
    if user.get("role") not in {"Admin Personalia", "Super Admin", "Admin"}:
        flash("Halaman ini hanya dapat diakses Admin Personalia atau Super Admin.", "error")
        return redirect(url_for("dashboard"))

    q = request.args.get("q", "").strip()
    try:
        items = all_requests()
        if q:
            q_lower = q.lower()
            items = [
                item for item in items
                if q_lower in str(item.get("employee_name", "")).lower()
                or q_lower in str(item.get("employee", "")).lower()
            ]
    except Exception as exc:
        app.logger.exception("Riwayat cuti gagal dimuat")
        flash(f"Riwayat cuti gagal dimuat: {exc}", "error")
        items = []
    return render_template("riwayat_cuti.html", active="riwayat_cuti", items=items, q=q)


@app.route("/cuti", methods=["GET", "POST"])
def cuti():
    guard = require_login()
    if guard:
        return guard

    user = current_user()
    role = user["role"]

    # Pengajuan cuti hanya melalui Admin Personalia / Super Admin.
    if role in {"Admin Personalia", "Super Admin", "Admin"}:
        return redirect(url_for("pengajuan_personalia"))

    # Foreman, Kepala, Mandor, Manager, dan HR hanya untuk approval.
    if can_approve(role):
        return redirect(url_for("approval"))

    return redirect(url_for("dashboard"))


@app.route("/approval")
def approval():
    guard = require_login()
    if guard:
        return guard

    user = current_user()
    role = (user.get("role") or "").strip()
    username = user.get("username")

    # Hanya role ini yang boleh membuka antrean approval.
    allowed_roles = {
        "Super Admin", "Admin", "Admin Personalia",
        "Foreman", "Kepala", "Mandor", "Manager", "HR"
    }

    if role not in allowed_roles:
        flash("Anda tidak memiliki akses ke halaman approval.", "error")
        return redirect(url_for("dashboard"))

    queue = []

    try:
        with db_connect() as conn, conn.cursor() as cur:
            # Admin dapat melihat seluruh pengajuan yang masih menunggu.
            if role in {"Admin", "Super Admin", "Admin Personalia"}:
                cur.execute("""
                    SELECT *
                    FROM leave_requests
                    WHERE status LIKE %s
                    ORDER BY id DESC
                """, ("Menunggu%",))
            else:
                # Approver hanya melihat pengajuan yang ditugaskan kepadanya.
                cur.execute("""
                    SELECT *
                    FROM leave_requests
                    WHERE status LIKE %s
                      AND (
                          (status = %s AND mengetahui_username = %s)
                          OR
                          (status = %s
                           AND assigned_approver_username = %s
                           AND COALESCE(final_approver_role, assigned_role) = %s)
                      )
                    ORDER BY id DESC
                """, (
                    "Menunggu%",
                    "Menunggu Mengetahui", username,
                    ROLE_STATUS.get(role, ""), username, role
                ))

            queue = [leave_dict(row) for row in cur.fetchall()]

    except Exception as exc:
        app.logger.exception("Approval queue failed")
        flash(f"Gagal memuat antrean approval: {exc}", "error")

    return render_template(
        "approval.html",
        active="approval",
        queue=queue,
        role=role,
        required_status=ROLE_STATUS.get(role, "Semua pengajuan menunggu")
    )



@app.route("/approval/<int:request_id>/<action>", methods=["POST"])
def process_approval(request_id, action):
    guard = require_login()
    if guard:
        return guard
    user = current_user()
    role = user["role"]
    if not can_approve(role):
        flash("Anda tidak memiliki hak approval.", "error")
        return redirect(url_for("dashboard"))
    if action not in {"approve", "reject"}:
        flash("Aksi approval tidak valid.", "error")
        return redirect(url_for("approval"))

    admin_roles = {"Admin", "Super Admin", "Admin Personalia"}
    try:
        with db_connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT * FROM leave_requests WHERE id = %s FOR UPDATE", (request_id,))
            row = cur.fetchone()
            if not row:
                flash("Data pengajuan tidak ditemukan.", "error")
                return redirect(url_for("approval"))
            status = row.get("status") or ""
            if not status.startswith("Menunggu"):
                flash("Pengajuan ini sudah diproses.", "error")
                return redirect(url_for("approval"))

            is_admin = role in admin_roles
            username = user.get("username")
            if not is_admin:
                if status == "Menunggu Mengetahui":
                    permitted = row.get("mengetahui_username") == username
                else:
                    permitted = (
                        status == ROLE_STATUS.get(role)
                        and row.get("assigned_approver_username") == username
                        and (row.get("final_approver_role") or row.get("assigned_role")) == role
                    )
                if not permitted:
                    flash("Pengajuan ini tidak ditugaskan kepada akun Anda.", "error")
                    return redirect(url_for("approval"))

            if action == "reject":
                new_status = REJECTION_STATUS.get(role, f"Ditolak oleh {role}")
                action_text = "Ditolak"
            elif status == "Menunggu Mengetahui":
                # Tahap kedua: Manager/HR menyatakan mengetahui; pengajuan selesai.
                new_status = "Disetujui"
                action_text = "Diketahui"
            else:
                # Tahap pertama: approver yang dipilih menyetujui lebih dahulu.
                # Jika akun Mengetahui dipilih, teruskan ke akun tersebut.
                # Jika tidak dipilih (data lama), persetujuan approver menjadi final.
                if row.get("mengetahui_username"):
                    new_status = "Menunggu Mengetahui"
                else:
                    new_status = "Disetujui"
                action_text = "Disetujui"

            cur.execute("UPDATE leave_requests SET status = %s WHERE id = %s", (new_status, request_id))
            cur.execute("""
                INSERT INTO approval_history (request_id, role, action, approver_name)
                VALUES (%s, %s, %s, %s)
            """, (request_id, role, action_text, user["name"]))

            # Potong saldo hanya setelah persetujuan final, berdasarkan kuota dan pemakaian lain.
            if new_status == "Disetujui" and (row.get("jenis_cuti") or row.get("type")) == "Cuti Tahunan":
                cur.execute("""
                    SELECT COALESCE(SUM(COALESCE(cuti_days, days)), 0) AS used
                    FROM leave_requests
                    WHERE employee = %s AND status = 'Disetujui'
                      AND id <> %s AND COALESCE(jenis_cuti, type) = 'Cuti Tahunan'
                """, (row["employee"], request_id))
                used_other = int(cur.fetchone()["used"] or 0)
                cur.execute("SELECT COALESCE(annual_leave_quota, 12) AS quota FROM users WHERE username = %s", (row["employee"],))
                quota_row = cur.fetchone()
                quota = max(0, int(quota_row["quota"] or 12) if quota_row else 12)
                available = max(0, quota - used_other)
                days = max(0, int(row.get("days") or 0))
                cuti_days = min(days, available)
                unpaid_days = max(0, days - cuti_days)
                tipe_cuti = "Cuti" if unpaid_days == 0 else ("Cuti dan Unpaid" if cuti_days else "Unpaid")
                remaining = max(0, available - cuti_days)
                cur.execute("""
                    UPDATE leave_requests
                    SET cuti_days = %s, unpaid_days = %s, tipe_cuti = %s, sisa_cuti = %s
                    WHERE id = %s
                """, (cuti_days, unpaid_days, tipe_cuti, remaining, request_id))
            conn.commit()
        flash("Pengajuan berhasil diproses.", "success")
    except Exception as exc:
        app.logger.exception("Approval failed")
        flash(f"Gagal memproses approval: {exc}", "error")
    return redirect(url_for("approval"))


@app.route("/approval/<int:request_id>")
def approval_detail(request_id):
    guard = require_login()
    if guard:
        return guard

    user = current_user()
    role = user["role"]

    if role not in {"Super Admin", "Admin", "Admin Personalia", "Foreman", "Kepala", "Mandor", "Manager", "HR"}:
        flash("Anda tidak memiliki akses ke halaman ini.", "error")
        return redirect(url_for("dashboard"))

    try:
        with db_connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM leave_requests WHERE id = %s",
                (request_id,)
            )
            row = cur.fetchone()

            if not row:
                flash("Pengajuan cuti tidak ditemukan.", "error")
                if role == "Admin Personalia":
                    return redirect(url_for("riwayat_cuti"))
                return redirect(url_for("approval"))

            item = leave_dict(row)

        return render_template(
            "approval_detail.html",
            item=item,
            role=role,
            current_role=role,
            active="approval"
        )

    except Exception as exc:
        app.logger.exception("Gagal membuka detail approval")
        flash(f"Gagal membuka detail pengajuan: {exc}", "error")
        if role == "Admin Personalia":
            return redirect(url_for("riwayat_cuti"))
        return redirect(url_for("approval"))


@app.route("/pengaturan", methods=["GET", "POST"])
def settings():
    guard = require_login()
    if guard: return guard
    user = current_user()
    if request.method == "POST":
        name = request.form.get("name", user["name"]).strip() or user["name"]
        email = request.form.get("email", user["email"]).strip()
        phone = request.form.get("phone", user["phone"]).strip()
        photo = request.files.get("profile_photo")
        photo_name = user.get("profile_photo")
        if photo and photo.filename:
            if not allowed_file(photo.filename):
                flash("Foto harus berformat PNG, JPG, JPEG, atau WEBP.", "error"); return redirect(url_for("settings"))
            suffix = photo.filename.rsplit(".",1)[1].lower()
            new_name = f"{user['username']}_{uuid.uuid4().hex}.{suffix}"
            photo.save(UPLOAD_DIR / secure_filename(new_name))
            photo_name = new_name
        try:
            with db_connect() as conn, conn.cursor() as cur:
                cur.execute("UPDATE users SET name=%s,email=%s,phone=%s,profile_photo=%s,updated_at=CURRENT_TIMESTAMP WHERE username=%s", (name,email,phone,photo_name,user["username"]))
                conn.commit()
            flash("Profil berhasil diperbarui dan tersimpan di PostgreSQL.", "success")
        except Exception as exc:
            app.logger.exception("Profile update failed"); flash(f"Gagal menyimpan profil: {exc}", "error")
        return redirect(url_for("settings"))
    return render_template("settings.html", active="settings")

@app.route("/kelola-akun")
def manage_accounts():
    guard = require_admin()
    if guard: return guard
    q = request.args.get("q", "").strip()
    role = request.args.get("role", "")
    status = request.args.get("status", "")
    with db_connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT id,username,name,email,department,position,role,phone,COALESCE(nik,'') AS nik,COALESCE(is_active,TRUE) AS is_active,last_login,profile_photo FROM users ORDER BY id")
        rows = cur.fetchall()
    if q: rows = [x for x in rows if q.lower() in str(x["username"]+" "+x["name"]+" "+str(x["nik"])).lower()]
    if role: rows = [x for x in rows if x["role"] == role]
    if status == "active": rows = [x for x in rows if x["is_active"]]
    elif status == "inactive": rows = [x for x in rows if not x["is_active"]]
    return render_template("manage_accounts.html", active="manage_accounts", accounts=rows, q=q, role_filter=role, status_filter=status)

@app.route("/kelola-akun/<int:user_id>/status", methods=["POST"])
def toggle_account_status(user_id):
    guard = require_admin()
    if guard: return guard
    with db_connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT username,is_active FROM users WHERE id=%s", (user_id,)); row = cur.fetchone()
        if not row: flash("Akun tidak ditemukan.", "error")
        elif row["username"] == session.get("user"): flash("Akun yang sedang digunakan tidak dapat dinonaktifkan.", "error")
        else:
            cur.execute("UPDATE users SET is_active=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s", (not row["is_active"],user_id)); conn.commit()
            flash("Status akun diperbarui.", "success")
    return redirect(url_for("manage_accounts"))


@app.route("/kelola-akun/tambah", methods=["GET", "POST"])
def add_account():
    guard = require_admin()
    if guard:
        return guard

    allowed_roles = {
        "Super Admin", "Admin", "Admin Personalia",
        "Employee", "Foreman", "Kepala", "Mandor",
        "Manager", "HR"
    }

    if request.method == "POST":
        f = request.form

        username = f.get("username", "").strip().lower()
        password = f.get("password", "")
        name = f.get("name", "").strip()
        email = f.get("email", "").strip()
        department = f.get("department", "").strip()
        position = f.get("position", "").strip()
        role = f.get("role", "Employee").strip()
        phone = f.get("phone", "").strip()
        nik = f.get("nik", "").strip()

        try:
            quota = max(0, int(f.get("annual_leave_quota", "12") or 12))
        except ValueError:
            flash("Jatah cuti harus berupa angka yang valid.", "error")
            return redirect(url_for("add_account"))

        if not username or not password or not name:
            flash("Username, password, dan nama wajib diisi.", "error")
            return redirect(url_for("add_account"))

        if role not in allowed_roles:
            flash("Role akun tidak valid.", "error")
            return redirect(url_for("add_account"))

        try:
            with db_connect() as conn, conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (
                        username, password, name, email,
                        department, position, role, phone, nik,
                        annual_leave_quota
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        username,
                        generate_password_hash(password),
                        name,
                        email,
                        department,
                        position,
                        role,
                        phone,
                        nik or None,
                        quota
                    )
                )
                conn.commit()

            flash("Akun baru berhasil ditambahkan.", "success")
            return redirect(url_for("manage_accounts"))

        except Exception as exc:
            app.logger.exception("Gagal menambahkan akun")

            if "unique" in str(exc).lower() or "duplicate key" in str(exc).lower():
                flash("Username sudah digunakan. Gunakan username lain.", "error")
            else:
                flash(f"Gagal menambahkan akun. Periksa log terminal.", "error")

            return redirect(url_for("add_account"))

    return render_template(
        "account_form.html",
        active="manage_accounts",
        account=None,
        edit=False
    )


@app.route("/kelola-akun/<int:user_id>/edit", methods=["GET", "POST"])
def edit_account(user_id):
    guard = require_admin()
    if guard:
        return guard

    allowed_roles = {
        "Super Admin", "Admin", "Admin Personalia",
        "Employee", "Foreman", "Kepala", "Mandor",
        "Manager", "HR"
    }

    with db_connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        account = cur.fetchone()

        if not account:
            flash("Akun tidak ditemukan.", "error")
            return redirect(url_for("manage_accounts"))

        if request.method == "POST":
            f = request.form

            name = f.get("name", "").strip()
            email = f.get("email", "").strip()
            department = f.get("department", "").strip()
            position = f.get("position", "").strip()
            role = f.get("role", "Employee").strip()
            phone = f.get("phone", "").strip()
            nik = f.get("nik", "").strip()

            if not name:
                flash("Nama lengkap wajib diisi.", "error")
                return redirect(url_for("edit_account", user_id=user_id))

            if role not in allowed_roles:
                flash("Role akun tidak valid.", "error")
                return redirect(url_for("edit_account", user_id=user_id))

            try:
                quota = max(
                    0,
                    int(f.get("annual_leave_quota", "12") or 12)
                )
            except ValueError:
                flash("Jatah cuti harus berupa angka yang valid.", "error")
                return redirect(url_for("edit_account", user_id=user_id))

            cur.execute(
                """
                UPDATE users
                SET name = %s,
                    email = %s,
                    department = %s,
                    position = %s,
                    role = %s,
                    phone = %s,
                    nik = %s,
                    annual_leave_quota = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
                """,
                (
                    name, email, department, position,
                    role, phone, nik or None, quota, user_id
                )
            )

            new_password = f.get("password", "").strip()
            if new_password:
                cur.execute(
                    """
                    UPDATE users
                    SET password = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    """,
                    (generate_password_hash(new_password), user_id)
                )

            conn.commit()
            flash("Data akun berhasil diperbarui.", "success")
            return redirect(url_for("manage_accounts"))

    return render_template(
        "account_form.html",
        active="manage_accounts",
        account=account,
        edit=True
    )


@app.errorhandler(413)
def too_large(_):
    flash("Ukuran foto maksimal 5 MB.", "error")
    return redirect(url_for("settings"))


def reset_semua_password():
    password_hash = generate_password_hash("12345678")

    with db_connect() as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE users SET password = %s",
            (password_hash,)
        )
        jumlah_akun = cur.rowcount
        conn.commit()

    print(
        f"[PM Leave] Password berhasil diubah untuk "
        f"{jumlah_akun} akun menjadi 12345678."
    )


if __name__ == "__main__":
    try:
        ensure_db_schema()
        print("[PM Leave] PostgreSQL terhubung; schema siap.")

        # RESET PASSWORD SEMUA AKUN — JALANKAN SATU KALI
        reset_semua_password()

    except Exception as exc:
        print("[PM Leave] GAGAL menghubungkan PostgreSQL:", exc)
        print("Periksa service PostgreSQL dan DATABASE_URL di README.md")

    app.run(debug=True)
