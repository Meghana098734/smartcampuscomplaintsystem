from flask import Flask, render_template, request, redirect, session
import mysql.connector
import os
from werkzeug.security import generate_password_hash, check_password_hash
from config import DB_CONFIG

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-secret")


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)


# --------------------------------------------------
# STUDENT REGISTER
# --------------------------------------------------

@app.route("/")
def home():
    return render_template("register.html")


@app.route("/register", methods=["POST"])
def register():

    name = request.form["name"]
    student_id = request.form["student_id"]
    email = request.form["email"]
    phone = request.form["phone"]
    department = request.form["department"]
    password = request.form["password"]

    hashed_password = generate_password_hash(password)

    connection = get_db_connection()
    cursor = connection.cursor()

    query = """
        INSERT INTO students
        (student_id, name, email, phone, department, password)
        VALUES (%s, %s, %s, %s, %s, %s)
    """

    values = (
        student_id,
        name,
        email,
        phone,
        department,
        hashed_password
    )

    try:
        cursor.execute(query, values)
        connection.commit()

    except mysql.connector.Error as err:
        return f"Error: {err}"

    finally:
        cursor.close()
        connection.close()

    return redirect("/login")


# --------------------------------------------------
# STUDENT LOGIN PAGE
# --------------------------------------------------

@app.route("/login")
def login_page():
    return render_template("login.html")


# --------------------------------------------------
# STUDENT LOGIN
# --------------------------------------------------

@app.route("/login", methods=["POST"])
def login():

    email = request.form["email"]
    password = request.form["password"]

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    query = """
        SELECT *
        FROM students
        WHERE email = %s
    """

    cursor.execute(query, (email,))
    student = cursor.fetchone()

    cursor.close()
    connection.close()

    if student is None:
        return render_template(
            "login.html",
            error="Invalid email or password."
        )

    if not check_password_hash(student["password"], password):
        return render_template(
            "login.html",
            error="Invalid email or password."
        )

    # IMPORTANT:
    # Store database primary key "id"
    # because complaints.student_id refers to students.id

    session["student_id"] = student["id"]
    session["student_name"] = student["name"]

    return redirect("/dashboard")


# --------------------------------------------------
# STUDENT DASHBOARD
# --------------------------------------------------

@app.route("/dashboard")
def dashboard():

    if "student_id" not in session:
        return redirect("/login")

    student_id = session["student_id"]
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT COUNT(*) AS total FROM complaints WHERE student_id = %s", (student_id,))
        total_complaints = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM complaints WHERE student_id = %s AND status = 'Pending'", (student_id,))
        pending = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM complaints WHERE student_id = %s AND status = 'In Progress'", (student_id,))
        in_progress = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM complaints WHERE student_id = %s AND status = 'Resolved'", (student_id,))
        resolved = cursor.fetchone()["total"]

        return render_template(
            "dashboard.html",
            total_complaints=total_complaints,
            pending=pending,
            in_progress=in_progress,
            resolved=resolved
        )

    except mysql.connector.Error as err:
        return f"Database error: {err}"

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()


@app.route("/logout")
def logout():

    session.clear()

    return redirect("/login")


# --------------------------------------------------
# SUBMIT COMPLAINT
# --------------------------------------------------

@app.route("/submit_complaint", methods=["GET", "POST"])
def submit_complaint():

    if "student_id" not in session:
        return redirect("/login")

    # Show form
    if request.method == "GET":
        return render_template("submit_complaint.html")

    # Get form data
    title = request.form["title"]
    description = request.form["description"]
    category = request.form["category"]
    department = request.form["department"]
    priority = request.form["priority"]

    # IMPORTANT:
    # This is students.id
    student_id = session["student_id"]

    connection = get_db_connection()
    cursor = connection.cursor()

    query = """
        INSERT INTO complaints
        (
            student_id,
            title,
            description,
            category,
            department,
            priority
        )
        VALUES (%s, %s, %s, %s, %s, %s)
    """

    values = (
        student_id,
        title,
        description,
        category,
        department,
        priority
    )

    try:
        cursor.execute(query, values)
        connection.commit()

    except mysql.connector.Error as err:
        return f"Error: {err}"

    finally:
        cursor.close()
        connection.close()

    return redirect("/my_complaints")


# --------------------------------------------------
# MY COMPLAINTS
# --------------------------------------------------

@app.route("/my_complaints")
def my_complaints():

    if "student_id" not in session:
        return redirect("/login")

    student_id = session["student_id"]

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    query = """
        SELECT
            id,
            title,
            description,
            category,
            department,
            priority,
            status,
            created_at,
            updated_at
        FROM complaints
        WHERE student_id = %s
        ORDER BY created_at DESC
    """

    cursor.execute(query, (student_id,))

    complaints = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "my_complaints.html",
        complaints=complaints
    )


# ==================================================
# ADMIN SECTION
# ==================================================


# --------------------------------------------------
# CREATE ADMIN
# --------------------------------------------------

@app.route("/create_admin")
def create_admin():

    name = "Admin"
    email = "admin@smartcampus.com"
    password = "admin123"
    department = "Administration"

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    # Check whether admin already exists
    cursor.execute(
        "SELECT id FROM admins WHERE email = %s",
        (email,)
    )

    existing_admin = cursor.fetchone()

    if existing_admin:
        cursor.close()
        connection.close()

        return "Admin already exists. You can login."

    hashed_password = generate_password_hash(password)

    cursor2 = connection.cursor()

    query = """
        INSERT INTO admins
        (name, email, password, department)
        VALUES (%s, %s, %s, %s)
    """

    values = (
        name,
        email,
        hashed_password,
        department
    )

    try:
        cursor2.execute(query, values)
        connection.commit()

    except mysql.connector.Error as err:
        return f"Error: {err}"

    finally:
        cursor.close()
        cursor2.close()
        connection.close()

    return "Admin created successfully. Email: admin@smartcampus.com"


# --------------------------------------------------
# ADMIN LOGIN
# --------------------------------------------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    if request.method == "GET":
        return render_template("admin_login.html")

    email = request.form["email"]
    password = request.form["password"]

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    query = """
        SELECT *
        FROM admins
        WHERE email = %s
    """

    cursor.execute(query, (email,))
    admin = cursor.fetchone()

    cursor.close()
    connection.close()

    if admin is None:
        return render_template(
            "admin_login.html",
            error="Invalid email or password."
        )

    if not check_password_hash(admin["password"], password):
        return render_template(
            "admin_login.html",
            error="Invalid email or password."
        )

    session["admin_id"] = admin["id"]
    session["admin_name"] = admin["name"]

    return redirect("/admin/dashboard")


# --------------------------------------------------
# ADMIN DASHBOARD
# --------------------------------------------------

@app.route("/admin/dashboard")
def admin_dashboard():

    if "admin_id" not in session:
        return redirect("/admin/login")

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    # Total complaints
    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM complaints
    """)

    total_complaints = cursor.fetchone()["total"]


    # Pending
    cursor.execute("""
        SELECT COUNT(*) AS count
        FROM complaints
        WHERE status = 'Pending'
    """)

    pending = cursor.fetchone()["count"]


    # In Progress
    cursor.execute("""
        SELECT COUNT(*) AS count
        FROM complaints
        WHERE status = 'In Progress'
    """)

    in_progress = cursor.fetchone()["count"]


    # Resolved
    cursor.execute("""
        SELECT COUNT(*) AS count
        FROM complaints
        WHERE status = 'Resolved'
    """)

    resolved = cursor.fetchone()["count"]


    cursor.close()
    connection.close()

    return render_template(
        "admin_dashboard.html",
        total_complaints=total_complaints,
        pending=pending,
        in_progress=in_progress,
        resolved=resolved
    )


# --------------------------------------------------
# ADMIN VIEW ALL COMPLAINTS
# --------------------------------------------------

@app.route("/admin/complaints")
def admin_complaints():

    if "admin_id" not in session:
        return redirect("/admin/login")

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    # IMPORTANT:
    # complaints.student_id = students.id
    # So JOIN using students.id

    query = """
        SELECT
            complaints.id,
            complaints.title,
            complaints.description,
            complaints.category,
            complaints.department,
            complaints.priority,
            complaints.status,
            complaints.created_at,
            complaints.updated_at,

            students.name AS student_name,
            students.student_id AS student_number,
            students.email AS student_email

        FROM complaints

        JOIN students
        ON complaints.student_id = students.id

        ORDER BY complaints.created_at DESC
    """

    cursor.execute(query)

    complaints = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "admin_complaints.html",
        complaints=complaints
    )


# --------------------------------------------------
# UPDATE COMPLAINT STATUS
# --------------------------------------------------

@app.route(
    "/admin/update_complaint/<int:complaint_id>",
    methods=["POST"]
)
def update_complaint(complaint_id):

    if "admin_id" not in session:
        return redirect("/admin/login")

    status = request.form["status"]

    connection = get_db_connection()
    cursor = connection.cursor()

    query = """
        UPDATE complaints
        SET status = %s
        WHERE id = %s
    """

    cursor.execute(
        query,
        (status, complaint_id)
    )

    connection.commit()

    cursor.close()
    connection.close()

    return redirect("/admin/complaints")


# --------------------------------------------------
# ADMIN LOGOUT
# --------------------------------------------------

@app.route("/admin/logout")
def admin_logout():

    session.pop("admin_id", None)
    session.pop("admin_name", None)

    return redirect("/admin/login")


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)