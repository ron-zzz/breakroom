from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
from datetime import datetime
import os

app = Flask(__name__)
CORS(app)

# Class hierarchy — A is highest, E is lowest
CLASS_RANK = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5}


def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        port=int(os.getenv("DB_PORT", "3306")),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "breakroomdb")
    )


# ── Helpers ──────────────────────────────────────────────────────────────────

def parse_datetime(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required")
    normalized = value.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(normalized, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    raise ValueError(f"{field_name} must be a valid datetime (YYYY-MM-DDTHH:MM)")

def serialize_row(row):
    """Convert datetime/Decimal fields to JSON-safe types."""
    for k, v in row.items():
        if hasattr(v, 'isoformat'):
            row[k] = v.isoformat()
        elif hasattr(v, '__float__'):
            row[k] = float(v)
    return row

def verify_owner(cursor, tournament_id, organizer_id):
    """
    Checks the tournament exists and belongs to organizer_id.
    Returns (row, error_response) — one of them will be None.
    """
    cursor.execute(
        "SELECT organizer_id FROM tournament WHERE tournament_id = %s",
        (tournament_id,)
    )
    row = cursor.fetchone()
    if not row:
        return None, (jsonify({"success": False, "message": "Tournament not found"}), 404)
    stored = row[0] if isinstance(row, tuple) else row["organizer_id"]
    if str(stored) != str(organizer_id):
        return None, (jsonify({"success": False, "message": "Not authorised"}), 403)
    return row, None

def get_json_or_400():
    """
    Safely parse the request body as JSON.
    Returns (data, None) on success or (None, error_response) on failure.
    """
    data = request.get_json(silent=True)
    if data is None:
        return None, (jsonify({"success": False,
                               "message": "Request body must be valid JSON"}), 400)
    return data, None


# ════════════════════════════════════════════════════════════
#  GET /tournaments
# ════════════════════════════════════════════════════════════
@app.route("/tournaments", methods=["GET"])
def get_tournaments():
    owner_id = request.args.get("owner_id")
    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        # FIX: single query instead of two near-identical blocks
        query = """
            SELECT t.*,
                   bh.hall_name,
                   u.full_name AS organizer_name,
                   (SELECT COUNT(*) FROM tournament_registration tr
                    WHERE tr.tournament_id = t.tournament_id) AS registered_count
            FROM   tournament t
            JOIN   billiard_hall bh ON t.hall_id   = bh.hall_id
            JOIN   users         u  ON t.organizer_id = u.user_id
        """
        params = ()
        if owner_id:
            query += " WHERE t.organizer_id = %s"
            params = (owner_id,)
        query += " ORDER BY t.tournament_date ASC"

        cursor.execute(query, params)
        rows = [serialize_row(r) for r in cursor.fetchall()]
        return jsonify({"success": True, "tournaments": rows})

    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  POST /tournaments
#  Create a new tournament (Owner only).
#  Payload (JSON):
#    organizer_id, tournament_name, tournament_date,
#    registration_deadline, registration_fee, allowed_class,
#    game_mode, slots, prize_amount
# ════════════════════════════════════════════════════════════
@app.route("/tournaments", methods=["POST"])
def create_tournament():
    # FIX: safe JSON parsing
    data, err = get_json_or_400()
    if err:
        return err

    required = ["organizer_id", "tournament_name", "tournament_date",
                "registration_deadline", "registration_fee",
                "allowed_class", "game_mode", "slots", "prize_amount"]
    missing = [f for f in required if data.get(f) in (None, "")]
    if missing:
        return jsonify({"success": False,
                        "message": f"Missing fields: {', '.join(missing)}"}), 400

    # FIX: validate datetime strings properly before hitting the DB
    try:
        tournament_date       = parse_datetime(data["tournament_date"],       "tournament_date")
        registration_deadline = parse_datetime(data["registration_deadline"], "registration_deadline")
    except ValueError as e:
        return jsonify({"success": False, "message": str(e)}), 400

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if tournament_date <= now:
        return jsonify({"success": False,
                        "message": "Tournament date must be in the future"}), 400

    if registration_deadline >= tournament_date:
        return jsonify({"success": False,
                        "message": "Registration deadline must be before the tournament date"}), 400

    try:
        reg_fee   = float(data["registration_fee"])
        prize_amt = float(data["prize_amount"])
        slots_f   = float(data["slots"])
    except (ValueError, TypeError):
        return jsonify({"success": False, "message": "Invalid numeric value"}), 400

    if reg_fee != int(reg_fee):
        return jsonify({"success": False,
                        "message": "Entry fee must be a whole number"}), 400
    if prize_amt != int(prize_amt):
        return jsonify({"success": False,
                        "message": "Prize pool must be a whole number"}), 400
    if slots_f != int(slots_f):
        return jsonify({"success": False,
                        "message": "Slots must be a whole number"}), 400

    reg_fee   = int(reg_fee)
    prize_amt = int(prize_amt)
    slots_cnt = int(slots_f)

    if reg_fee < 0 or reg_fee > 5000:
        return jsonify({"success": False,
                        "message": "Entry fee must be between ₱0 and ₱5,000"}), 400
    if prize_amt < 0 or prize_amt > 500000:
        return jsonify({"success": False,
                        "message": "Prize pool must be between ₱0 and ₱500,000"}), 400
    if slots_cnt < 2 or slots_cnt > 256:
        return jsonify({"success": False,
                        "message": "Slots must be between 2 and 256"}), 400

    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        # FIX: verify the organizer_id actually belongs to an Owner role
        cursor.execute(
            "SELECT role FROM users WHERE user_id = %s",
            (data["organizer_id"],)
        )
        user = cursor.fetchone()
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404
        if user["role"] != "owner":
            return jsonify({"success": False,
                            "message": "Only owners can create tournaments"}), 403

        # Resolve the owner's hall
        cursor.execute(
            "SELECT hall_id FROM billiard_hall WHERE owner_id = %s LIMIT 1",
            (data["organizer_id"],)
        )
        hall = cursor.fetchone()
        if not hall:
            return jsonify({"success": False,
                            "message": "No billiard hall found for this owner. "
                                       "Please register your hall first."}), 404

        cursor.execute("""
            INSERT INTO tournament
                (hall_id, organizer_id, tournament_name, tournament_date,
                 registration_deadline, registration_fee, allowed_class,
                 game_mode, slots, tournament_status, prize_amount)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'open', %s)
        """, (
            hall["hall_id"],
            data["organizer_id"],
            data["tournament_name"],
            tournament_date,
            registration_deadline,
            data["registration_fee"],
            data["allowed_class"],
            data["game_mode"],
            data["slots"],
            data["prize_amount"]
        ))
        db.commit()
        return jsonify({"success": True,
                        "message": "Tournament created ✅",
                        "tournament_id": cursor.lastrowid})

    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  PUT /tournaments/<id>
# ════════════════════════════════════════════════════════════
@app.route("/tournaments/<int:tournament_id>", methods=["PUT"])
def update_tournament(tournament_id):
    # FIX: safe JSON parsing
    data, err = get_json_or_400()
    if err:
        return err

    organizer = data.get("organizer_id")
    if not organizer:
        return jsonify({"success": False, "message": "organizer_id required"}), 400

    allowed_fields = {
        "tournament_name", "tournament_date", "registration_deadline",
        "registration_fee", "allowed_class", "game_mode",
        "slots", "prize_amount", "tournament_status"
    }
    updates = {k: v for k, v in data.items() if k in allowed_fields}
    if not updates:
        return jsonify({"success": False, "message": "No updatable fields provided"}), 400

    # FIX: validate any datetime strings that were sent
    try:
        if "tournament_date" in updates:
            updates["tournament_date"] = parse_datetime(updates["tournament_date"], "tournament_date")
        if "registration_deadline" in updates:
            updates["registration_deadline"] = parse_datetime(updates["registration_deadline"], "registration_deadline")
    except ValueError as e:
        return jsonify({"success": False, "message": str(e)}), 400

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if "tournament_date" in updates and updates["tournament_date"] <= now:
        return jsonify({"success": False,
                        "message": "Tournament date must be in the future"}), 400

    if "registration_fee" in updates:
        try:
            fee_f = float(updates["registration_fee"])
            if fee_f != int(fee_f):
                return jsonify({"success": False,
                                "message": "Entry fee must be a whole number"}), 400
            if not (0 <= int(fee_f) <= 5000):
                return jsonify({"success": False,
                                "message": "Entry fee must be between ₱0 and ₱5,000"}), 400
            updates["registration_fee"] = int(fee_f)
        except (ValueError, TypeError):
            return jsonify({"success": False, "message": "Invalid registration_fee"}), 400

    if "prize_amount" in updates:
        try:
            prize_f = float(updates["prize_amount"])
            if prize_f != int(prize_f):
                return jsonify({"success": False,
                                "message": "Prize pool must be a whole number"}), 400
            if not (0 <= int(prize_f) <= 500000):
                return jsonify({"success": False,
                                "message": "Prize pool must be between ₱0 and ₱500,000"}), 400
            updates["prize_amount"] = int(prize_f)
        except (ValueError, TypeError):
            return jsonify({"success": False, "message": "Invalid prize_amount"}), 400

    if "slots" in updates:
        try:
            slots_f = float(updates["slots"])
            if slots_f != int(slots_f):
                return jsonify({"success": False,
                                "message": "Slots must be a whole number"}), 400
            if not (2 <= int(slots_f) <= 256):
                return jsonify({"success": False,
                                "message": "Slots must be between 2 and 256"}), 400
            updates["slots"] = int(slots_f)
        except (ValueError, TypeError):
            return jsonify({"success": False, "message": "Invalid slots value"}), 400

    db     = get_db()
    cursor = db.cursor()
    try:
        # FIX: ownership check extracted to shared helper
        _, err = verify_owner(cursor, tournament_id, organizer)
        if err:
            return err

        set_clause = ", ".join(f"{k} = %s" for k in updates)
        values     = list(updates.values()) + [tournament_id]
        cursor.execute(
            f"UPDATE tournament SET {set_clause} WHERE tournament_id = %s",
            values
        )
        db.commit()
        return jsonify({"success": True, "message": "Tournament updated ✅"})

    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  DELETE /tournaments/<id>
#  Permanently delete a tournament (owner only).
# ════════════════════════════════════════════════════════════
@app.route("/tournaments/<int:tournament_id>", methods=["DELETE"])
def delete_tournament(tournament_id):
    # FIX: safe JSON parsing instead of request.json.get() which crashes on bad body
    data, err = get_json_or_400()
    if err:
        return err

    organizer = data.get("organizer_id")
    if not organizer:
        return jsonify({"success": False, "message": "organizer_id required"}), 400

    db     = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            "SELECT organizer_id FROM tournament WHERE tournament_id = %s",
            (tournament_id,)
        )
        row = cursor.fetchone()
        if not row:
            return jsonify({"success": False, "message": "Tournament not found"}), 404
        if str(row[0]) != str(organizer):
            return jsonify({"success": False, "message": "Not authorised"}), 403

        # Remove registrations first (in case FK doesn't cascade)
        cursor.execute(
            "DELETE FROM tournament_registration WHERE tournament_id = %s",
            (tournament_id,)
        )
        cursor.execute(
            "DELETE FROM tournament WHERE tournament_id = %s",
            (tournament_id,)
        )
        db.commit()
        return jsonify({"success": True, "message": "Tournament deleted"})

    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  PATCH /tournaments/<id>/status
#  Payload: { organizer_id, status }
# ════════════════════════════════════════════════════════════
@app.route("/tournaments/<int:tournament_id>/status", methods=["PATCH"])
def set_status(tournament_id):
    # FIX: safe JSON parsing
    data, err = get_json_or_400()
    if err:
        return err

    organizer = data.get("organizer_id")
    status    = (data.get("status") or "").lower()
    valid     = {"open", "closed", "ongoing", "cancelled"}

    if not organizer:
        return jsonify({"success": False, "message": "organizer_id is required"}), 400
    if status not in valid:
        return jsonify({"success": False,
                        "message": f"status must be one of: {', '.join(sorted(valid))}"}), 400

    db     = get_db()
    cursor = db.cursor()
    try:
        _, err = verify_owner(cursor, tournament_id, organizer)
        if err:
            return err

        cursor.execute(
            "UPDATE tournament SET tournament_status = %s WHERE tournament_id = %s",
            (status, tournament_id)
        )
        db.commit()
        return jsonify({"success": True, "message": f"Status set to {status}"})

    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  POST /tournaments/<id>/register
#  Player registers for a tournament.
#  Server-side validates the player's billiard_class against
#  the tournament's allowed_class.
# ════════════════════════════════════════════════════════════
@app.route("/tournaments/<int:tournament_id>/register", methods=["POST"])
def register_player(tournament_id):
    data, err = get_json_or_400()
    if err:
        return err

    customer_id  = data.get("customer_id")
    payment      = (data.get("payment_method") or "").strip()
    phone_number = (data.get("phone_number") or "").strip()

    if not customer_id or not payment:
        return jsonify({"success": False,
                        "message": "customer_id and payment_method are required"}), 400

    # Determine payment_status based on method
    payment_status = "Paid" if payment in ("GCash", "Maya") else "Unpaid"

    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT slots, tournament_status, allowed_class FROM tournament WHERE tournament_id = %s",
            (tournament_id,)
        )
        t = cursor.fetchone()
        if not t:
            return jsonify({"success": False, "message": "Tournament not found"}), 404
        if t["tournament_status"] != "open":
            return jsonify({"success": False,
                            "message": "Registration is not open for this tournament"}), 409

        # Fetch player's billiard_class from DB
        cursor.execute(
            "SELECT billiard_class FROM users WHERE user_id = %s",
            (customer_id,)
        )
        user = cursor.fetchone()
        if not user:
            return jsonify({"success": False, "message": "Player not found"}), 404

        player_class  = (user.get("billiard_class") or "").upper().strip()
        allowed_class = (t.get("allowed_class") or "").strip()

        if allowed_class and allowed_class != "Open":
            if not player_class:
                return jsonify({"success": False,
                                "message": "You haven't set your billiard class yet. "
                                           "Please set it in your Player Hub settings before joining a tournament."}), 400
            p_rank = CLASS_RANK.get(player_class)
            a_rank = CLASS_RANK.get(allowed_class.upper())
            if p_rank and a_rank:
                if p_rank < a_rank:
                    return jsonify({"success": False,
                                    "message": f"Your class ({player_class}) is too high for this event. "
                                               f"This tournament only allows Class {allowed_class} players."}), 400
                if p_rank > a_rank:
                    return jsonify({"success": False,
                                    "message": f"Your class ({player_class}) is too low for this event. "
                                               f"This tournament requires Class {allowed_class} players."}), 400

        # Count current registrations
        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM tournament_registration WHERE tournament_id = %s",
            (tournament_id,)
        )
        filled = cursor.fetchone()["cnt"]
        if filled >= t["slots"]:
            return jsonify({"success": False, "message": "This tournament is full"}), 409

        # Duplicate check
        cursor.execute(
            "SELECT 1 FROM tournament_registration "
            "WHERE tournament_id = %s AND customer_id = %s",
            (tournament_id, customer_id)
        )
        if cursor.fetchone():
            return jsonify({"success": False,
                            "message": "You are already registered for this tournament"}), 409

        # Insert registration
        cursor.execute("""
            INSERT INTO tournament_registration
                (tournament_id, customer_id, billiard_class, payment_method, payment_status, phone_number)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (tournament_id, customer_id, player_class or None,
              payment, payment_status, phone_number or None))
        db.commit()
        return jsonify({"success": True, "message": "Registration confirmed ✅",
                        "payment_status": payment_status})

    except mysql.connector.IntegrityError:
        db.rollback()
        return jsonify({"success": False, "message": "Already registered"}), 409
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  GET /players/<user_id>/registrations
#  Returns list of tournaments a player is registered in.
# ════════════════════════════════════════════════════════════
@app.route("/players/<int:user_id>/registrations", methods=["GET"])
def get_player_registrations(user_id):
    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT tournament_id
            FROM tournament_registration
            WHERE customer_id = %s
        """, (user_id,))
        rows = cursor.fetchall()
        return jsonify({
            "success": True,
            "registrations": [
                {"tournament_id": r["tournament_id"], "payment_method": None, "payment_status": None}
                for r in rows
            ]
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  GET /tournaments/<id>/registrations?owner_id=X
#  Returns all registrations for a tournament (owner only).
# ════════════════════════════════════════════════════════════
@app.route("/tournaments/<int:tournament_id>/registrations", methods=["GET"])
def get_tournament_registrations(tournament_id):
    owner_id = request.args.get("owner_id")
    if not owner_id:
        return jsonify({"success": False, "message": "owner_id is required"}), 400

    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        _, err = verify_owner(cursor, tournament_id, owner_id)
        if err:
            return err

        # Fetch tournament details
        cursor.execute("""
            SELECT t.tournament_name, t.tournament_date, t.registration_fee,
                   t.prize_amount, t.allowed_class, t.slots,
                   bh.hall_name
            FROM tournament t
            JOIN billiard_hall bh ON t.hall_id = bh.hall_id
            WHERE t.tournament_id = %s
        """, (tournament_id,))
        tournament = serialize_row(cursor.fetchone())

        # Fetch registrations with user data joined
        cursor.execute("""
            SELECT tr.registration_id,
                   tr.customer_id,
                   COALESCE(u.full_name, tr.player_name) AS display_name,
                   COALESCE(u.email,     tr.player_email) AS display_email,
                   COALESCE(tr.billiard_class, u.billiard_class) AS billiard_class,
                   tr.payment_method,
                   tr.payment_status,
                   tr.registered_at
            FROM tournament_registration tr
            LEFT JOIN users u ON tr.customer_id = u.user_id
            WHERE tr.tournament_id = %s
            ORDER BY tr.registered_at ASC
        """, (tournament_id,))
        regs = [serialize_row(r) for r in cursor.fetchall()]

        return jsonify({
            "success": True,
            "tournament": tournament,
            "registrations": regs
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  POST /tournaments/<id>/registrations/walkin
#  Owner adds a walk-in player.
# ════════════════════════════════════════════════════════════
@app.route("/tournaments/<int:tournament_id>/registrations/walkin", methods=["POST"])
def add_walkin(tournament_id):
    data, err = get_json_or_400()
    if err:
        return err

    owner_id       = data.get("owner_id")
    player_name    = (data.get("player_name")    or "").strip()
    player_email   = (data.get("player_email")   or "").strip()
    payment_method = (data.get("payment_method") or "Cash on Site").strip()
    phone_number   = (data.get("phone_number")   or "").strip()

    if not owner_id:
        return jsonify({"success": False, "message": "owner_id is required"}), 400
    if not player_name:
        return jsonify({"success": False, "message": "player_name is required"}), 400
    if payment_method in ("GCash", "PayMaya") and not phone_number:
        return jsonify({"success": False, "message": "Phone number is required for e-wallet payments"}), 400

    payment_status = "Paid" if payment_method in ("GCash", "PayMaya") else "Unpaid"

    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        _, err = verify_owner(cursor, tournament_id, owner_id)
        if err:
            return err

        cursor.execute(
            "SELECT slots, tournament_status, allowed_class FROM tournament WHERE tournament_id = %s",
            (tournament_id,)
        )
        t = cursor.fetchone()
        if t["tournament_status"] not in ("open", "ongoing"):
            return jsonify({"success": False,
                            "message": "Cannot add walk-ins to a closed tournament"}), 409

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM tournament_registration WHERE tournament_id = %s",
            (tournament_id,)
        )
        filled = cursor.fetchone()["cnt"]
        if filled >= t["slots"]:
            return jsonify({"success": False, "message": "This tournament is full"}), 409

        walkin_class = (t.get("allowed_class") or "").strip() or None

        cursor.execute("""
            INSERT INTO tournament_registration
                (tournament_id, customer_id, billiard_class, payment_method, payment_status,
                 phone_number, player_name, player_email)
            VALUES (%s, NULL, %s, %s, %s, %s, %s, %s)
        """, (tournament_id, walkin_class, payment_method, payment_status,
              phone_number or None, player_name, player_email or None))
        db.commit()
        return jsonify({"success": True, "message": "Walk-in added",
                        "registration_id": cursor.lastrowid})
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  PATCH /tournaments/<id>/registrations/<reg_id>/payment
#  Owner updates payment status of a registration.
# ════════════════════════════════════════════════════════════
@app.route("/tournaments/<int:tournament_id>/registrations/<int:reg_id>/payment",
           methods=["PATCH"])
def update_payment_status(tournament_id, reg_id):
    data, err = get_json_or_400()
    if err:
        return err

    owner_id       = data.get("owner_id")
    payment_status = (data.get("payment_status") or "").strip()

    if not owner_id:
        return jsonify({"success": False, "message": "owner_id is required"}), 400
    if payment_status not in ("Unpaid", "Paid"):
        return jsonify({"success": False,
                        "message": "payment_status must be 'Unpaid' or 'Paid'"}), 400

    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        _, err = verify_owner(cursor, tournament_id, owner_id)
        if err:
            return err

        cursor.execute(
            "SELECT registration_id FROM tournament_registration "
            "WHERE registration_id = %s AND tournament_id = %s",
            (reg_id, tournament_id)
        )
        if not cursor.fetchone():
            return jsonify({"success": False, "message": "Registration not found"}), 404

        cursor.execute(
            "UPDATE tournament_registration SET payment_status = %s "
            "WHERE registration_id = %s",
            (payment_status, reg_id)
        )
        db.commit()
        return jsonify({"success": True, "message": f"Payment status set to {payment_status}"})
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


if __name__ == "__main__":
    app.run(debug=False, port=5002)
