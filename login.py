from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
import os

app = Flask(__name__, static_folder=".", static_url_path="")
CORS(app)
# ── DB connection ────────────────────────────────────────────
def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        port=int(os.getenv("DB_PORT", "3307")),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "breakroomdb")
    )


# ════════════════════════════════════════════════════════════
#  POST /signup
#  Called from signup-picture.html after the user fills the
#  form (player or owner). Payload comes from localStorage
#  'tempSignupData' assembled in signup-player.html or
#  signup-owner.html.
#
#  Player payload keys:
#    firstName, lastName, dob, username, email,
#    password, ranking, role = 'Customer'
#
#  Owner payload keys:
#    firstName, lastName, dob, username, email,
#    password, hallName, hallLocation, role = 'Owner'
# ════════════════════════════════════════════════════════════
@app.route("/signup", methods=["POST"])
def signup():
    data = request.json

    # ── Basic validation ─────────────────────────────────────
    required = ["firstName", "lastName", "email", "password", "dob", "role"]
    missing  = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({"success": False,
                        "message": f"Missing fields: {', '.join(missing)}"}), 400

    # Normalise role to lowercase for the DB enum
    raw_role = data["role"]               # 'Customer' or 'Owner' from frontend
    role     = raw_role.lower()           # 'customer' or 'owner' for DB
    if role not in ("customer", "owner"):
        return jsonify({"success": False,
                        "message": "Role must be Customer or Owner"}), 400

    full_name = f"{data['firstName'].strip()} {data['lastName'].strip()}"
    hashed_pw = generate_password_hash(data["password"])

    # Player-only: ranking / billiard class
    ranking = data.get("ranking") or None
    if ranking == "NULL":       # frontend sends the string "NULL" for Unranked
        ranking = None

    gender = (data.get("gender") or "").strip() or None

    # Owner-only: hall details
    hall_name     = (data.get("hallName")     or "").strip() or None
    hall_location = (data.get("hallLocation") or "").strip() or None

    db     = get_db()
    cursor = db.cursor()
    try:
        # ── Insert into unified users table ──────────────────
        cursor.execute(
            """
            INSERT INTO users
                (full_name, email, password_hash, date_of_birth, role, billiard_class, gender)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (full_name, data["email"], hashed_pw, data["dob"], role, ranking, gender)
        )
        user_id = cursor.lastrowid

        # ── If owner, also create the billiard_hall row ──────
        # The owner is immediately linked to their hall so they
        # can start adding tables after logging in.
        if role == "owner" and hall_name:
            location = (hall_location or "").strip()

            cursor.execute(
                """
                INSERT INTO billiard_hall
                    (owner_id, hall_name, street_address, location)
                VALUES (%s, %s, %s, %s)
                """,
                (user_id, hall_name, "", location)
            )

        db.commit()

        return jsonify({
            "success": True,
            "message": "Registration complete ✅",
            "user_id": user_id
        })

    except mysql.connector.IntegrityError:
        db.rollback()
        return jsonify({"success": False,
                        "message": "An account with that email already exists."}), 409
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  POST /login
#  Payload: { email, password }
#  Returns role capitalised ('Customer' / 'Owner') to match
#  the existing login.html redirect logic.
# ════════════════════════════════════════════════════════════
@app.route("/login", methods=["POST"])
def login():
    data     = request.json
    email    = (data.get("email") or "").strip()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"success": False,
                        "message": "Email and password are required"}), 400

    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT user_id, full_name, email, password_hash, role
            FROM   users
            WHERE  email = %s AND is_deleted = 0
            """,
            (email,)
        )
        user = cursor.fetchone()

        if user and check_password_hash(user["password_hash"], password):
            # Capitalise role so existing login.html logic still works:
            # result.user.role === 'Owner'  →  ownerhub.html
            # result.user.role === 'Customer' → playerhub.html
            return jsonify({
                "success": True,
                "message": "Login successful ✅",
                "user": {
                    "user_id":         user["user_id"],
                    "name":            user["full_name"],
                    "email":           user["email"],
                    "role":            user["role"].capitalize()
                }
            })
        else:
            return jsonify({"success": False,
                            "message": "Invalid email or password ❌"}), 401

    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  POST /check-email
#  Lightweight duplicate-check called while the user is typing.
#  Payload: { email }
# ════════════════════════════════════════════════════════════
@app.route("/check-email", methods=["POST"])
def check_email():
    email = (request.json.get("email") or "").strip()
    if not email:
        return jsonify({"available": False}), 400

    db     = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("SELECT 1 FROM users WHERE email = %s", (email,))
        taken = cursor.fetchone() is not None
        return jsonify({"available": not taken})
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  POST /reset-password
#  Payload: { email, new_password }
#  Verifies the email exists, then updates the password hash.
# ════════════════════════════════════════════════════════════
@app.route("/verify-identity", methods=["POST"])
def verify_identity():
    data          = request.json or {}
    email         = (data.get("email") or "").strip()
    date_of_birth = (data.get("date_of_birth") or "").strip()

    if not email or not date_of_birth:
        return jsonify({"success": False,
                        "message": "Email and date of birth are required"}), 400

    db     = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            "SELECT user_id FROM users WHERE email = %s AND date_of_birth = %s AND is_deleted = 0",
            (email, date_of_birth)
        )
        row = cursor.fetchone()
        if not row:
            return jsonify({"success": False,
                            "message": "Email address or date of birth is incorrect."}), 400
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route("/reset-password", methods=["POST"])
def reset_password():
    data          = request.json or {}
    email         = (data.get("email") or "").strip()
    date_of_birth = (data.get("date_of_birth") or "").strip()
    new_password  = data.get("new_password") or ""

    if not email or not date_of_birth or not new_password:
        return jsonify({"success": False,
                        "message": "Email, date of birth, and new password are required"}), 400

    if len(new_password) < 8:
        return jsonify({"success": False,
                        "message": "Password must be at least 8 characters"}), 400

    db     = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            "SELECT user_id, password_hash FROM users WHERE email = %s AND date_of_birth = %s AND is_deleted = 0",
            (email, date_of_birth)
        )
        row = cursor.fetchone()
        if not row:
            return jsonify({"success": False,
                            "message": "Email address or date of birth is incorrect."}), 400

        if check_password_hash(row["password_hash"], new_password):
            return jsonify({"success": False,
                            "message": "New password must be different from your current password."}), 400

        new_hash = generate_password_hash(new_password)
        cursor.execute(
            "UPDATE users SET password_hash = %s WHERE email = %s",
            (new_hash, email)
        )
        db.commit()
        return jsonify({"success": True, "message": "Password reset successfully"})

    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()

@app.route("/")
def home():
    return app.send_static_file("login.html")


if __name__ == "__main__":
    app.run(debug=True, port=5000)