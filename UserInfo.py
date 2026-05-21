from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
import os

app = Flask(__name__)
CORS(app)

def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        port=int(os.getenv("DB_PORT", "3307")),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "breakroomdb")
    )


# ════════════════════════════════════════════════════════════
#  GET /user/<user_id>
# ════════════════════════════════════════════════════════════
@app.route("/user/<int:user_id>", methods=["GET"])
def get_user(user_id):
    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT user_id, full_name, email, date_of_birth,
                   role, billiard_class, gender, created_at
            FROM   users
            WHERE  user_id = %s
            """,
            (user_id,)
        )
        user = cursor.fetchone()
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404

        for k, v in user.items():
            if hasattr(v, 'isoformat'):
                user[k] = v.isoformat()

        return jsonify({"success": True, "user": user})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  PATCH /user/<user_id>/profile
#  Updates name, email, and/or billiard_class.
# ════════════════════════════════════════════════════════════
@app.route("/user/<int:user_id>/profile", methods=["PATCH"])
def update_profile(user_id):
    data = request.json or {}

    first_name = (data.get("first_name") or "").strip()
    last_name  = (data.get("last_name")  or "").strip()
    email      = (data.get("email")      or "").strip()
    has_class  = "billiard_class" in data
    bil_class  = (data.get("billiard_class") or "").strip().upper() if has_class else None
    has_gender = "gender" in data
    gender     = (data.get("gender") or "").strip() if has_gender else None

    updates = {}
    if first_name or last_name:
        db     = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT full_name, email FROM users WHERE user_id = %s", (user_id,))
        current = cursor.fetchone()
        cursor.close()
        db.close()

        if not current:
            return jsonify({"success": False, "message": "User not found"}), 404

        parts     = current["full_name"].split(" ", 1)
        cur_first = parts[0]
        cur_last  = parts[1] if len(parts) > 1 else ""

        new_first = first_name if first_name else cur_first
        new_last  = last_name  if last_name  else cur_last
        updates["full_name"] = f"{new_first} {new_last}".strip()

    if email:
        updates["email"] = email

    if has_class:
        if bil_class in ("", None):
            updates["billiard_class"] = None
        elif bil_class in ("A", "B", "C", "D", "E"):
            updates["billiard_class"] = bil_class
        else:
            return jsonify({"success": False,
                            "message": "billiard_class must be A, B, C, D, or E"}), 400

    if has_gender:
        valid_genders = ("Male", "Female", "Prefer not to say")
        updates["gender"] = gender if gender in valid_genders else None

    if not updates:
        return jsonify({"success": True, "message": "Nothing to update"})

    db     = get_db()
    cursor = db.cursor()
    try:
        set_clause = ", ".join(f"{k} = %s" for k in updates)
        values     = list(updates.values()) + [user_id]
        cursor.execute(
            f"UPDATE users SET {set_clause} WHERE user_id = %s",
            values
        )
        db.commit()

        cursor.execute(
            "SELECT full_name, email, billiard_class FROM users WHERE user_id = %s",
            (user_id,)
        )
        row = cursor.fetchone()
        return jsonify({
            "success":        True,
            "message":        "Profile updated ✅",
            "full_name":      row[0],
            "email":          row[1],
            "billiard_class": row[2]
        })

    except mysql.connector.IntegrityError:
        db.rollback()
        return jsonify({"success": False,
                        "message": "That email is already in use by another account."}), 409
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  PATCH /user/<user_id>/password
# ════════════════════════════════════════════════════════════
@app.route("/user/<int:user_id>/password", methods=["PATCH"])
def update_password(user_id):
    data         = request.json or {}
    old_password = data.get("old_password") or ""
    new_password = data.get("new_password") or ""

    if not old_password or not new_password:
        return jsonify({"success": False,
                        "message": "Both old_password and new_password are required"}), 400

    if len(new_password) < 8:
        return jsonify({"success": False,
                        "message": "New password must be at least 8 characters"}), 400

    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT password_hash FROM users WHERE user_id = %s",
            (user_id,)
        )
        row = cursor.fetchone()
        if not row:
            return jsonify({"success": False, "message": "User not found"}), 404

        if not check_password_hash(row["password_hash"], old_password):
            return jsonify({"success": False,
                            "message": "Old password is incorrect ❌"}), 401

        new_hash = generate_password_hash(new_password)
        cursor.execute(
            "UPDATE users SET password_hash = %s WHERE user_id = %s",
            (new_hash, user_id)
        )
        db.commit()
        return jsonify({"success": True, "message": "Password updated ✅"})

    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  GET /hall/<owner_id>
# ════════════════════════════════════════════════════════════
@app.route("/hall/<int:owner_id>", methods=["GET"])
def get_hall(owner_id):
    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT hall_id, hall_name, street_address, location, hours,
                   postal_code, contact_number, created_at
            FROM   billiard_hall
            WHERE  owner_id = %s
            LIMIT  1
            """,
            (owner_id,)
        )
        hall = cursor.fetchone()
        if not hall:
            return jsonify({"success": False, "message": "No hall found for this owner"}), 404

        str_fields = ["hall_name", "street_address", "location", "hours",
                      "postal_code", "contact_number"]
        for k, v in hall.items():
            if hasattr(v, 'isoformat'):
                hall[k] = v.isoformat()
            elif k in str_fields and v is None:
                hall[k] = ""

        return jsonify({"success": True, "hall": hall})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  PATCH /hall/<hall_id>/info
# ════════════════════════════════════════════════════════════
@app.route("/hall/<int:hall_id>/info", methods=["PATCH"])
def update_hall(hall_id):
    data = request.json or {}

    allowed = ["hall_name", "street_address", "location", "hours",
               "postal_code", "contact_number"]
    updates = {}
    for field in allowed:
        if field in data:
            val = data[field]
            updates[field] = val.strip() if isinstance(val, str) else (val if val is not None else "")

    if not updates:
        return jsonify({"success": True, "message": "Nothing to update"})

    db     = get_db()
    cursor = db.cursor()
    try:
        set_clause = ", ".join(f"{k} = %s" for k in updates)
        values     = list(updates.values()) + [hall_id]
        cursor.execute(
            f"UPDATE billiard_hall SET {set_clause} WHERE hall_id = %s",
            values
        )
        db.commit()

        cursor2 = db.cursor(dictionary=True)
        cursor2.execute(
            "SELECT hall_id, hall_name, street_address, location, hours FROM billiard_hall WHERE hall_id = %s",
            (hall_id,)
        )
        row = cursor2.fetchone()
        cursor2.close()

        return jsonify({"success": True, "message": "Hall updated ✅", "hall": row})

    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  DELETE /user/<user_id>  — soft-delete account
# ════════════════════════════════════════════════════════════
@app.route("/user/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    db     = get_db()
    cursor = db.cursor()
    try:
        # Remove ephemeral cart data
        cursor.execute("""
            DELETE ci FROM cart_item ci
            JOIN cart c ON ci.cart_id = c.cart_id
            WHERE c.customer_id = %s
        """, (user_id,))
        cursor.execute("DELETE FROM cart WHERE customer_id = %s", (user_id,))

        # Soft-delete — all history rows stay intact via FK
        cursor.execute(
            "UPDATE users SET is_deleted = 1 WHERE user_id = %s",
            (user_id,)
        )
        if cursor.rowcount == 0:
            return jsonify({"success": False, "message": "User not found"}), 404

        db.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


if __name__ == "__main__":
    app.run(debug=True, port=5003)