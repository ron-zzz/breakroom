from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector

app = Flask(__name__)
CORS(app)

# Class hierarchy — A is highest, E is lowest
CLASS_RANK = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5}


def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="breakroomdb"
    )


# ════════════════════════════════════════════════════════════
#  GET /tournaments
# ════════════════════════════════════════════════════════════
@app.route("/tournaments", methods=["GET"])
def get_tournaments():
    owner_id = request.args.get("owner_id")
    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        if owner_id:
            cursor.execute("""
                SELECT t.*,
                       bh.hall_name,
                       u.full_name AS organizer_name,
                       (SELECT COUNT(*) FROM tournament_registration tr
                        WHERE tr.tournament_id = t.tournament_id) AS registered_count
                FROM   tournament t
                JOIN   billiard_hall bh ON t.hall_id = bh.hall_id
                JOIN   users u          ON t.organizer_id = u.user_id
                WHERE  t.organizer_id = %s
                ORDER  BY t.tournament_date ASC
            """, (owner_id,))
        else:
            cursor.execute("""
                SELECT t.*,
                       bh.hall_name,
                       u.full_name AS organizer_name,
                       (SELECT COUNT(*) FROM tournament_registration tr
                        WHERE tr.tournament_id = t.tournament_id) AS registered_count
                FROM   tournament t
                JOIN   billiard_hall bh ON t.hall_id = bh.hall_id
                JOIN   users u          ON t.organizer_id = u.user_id
                ORDER  BY t.tournament_date ASC
            """)

        rows = cursor.fetchall()

        for r in rows:
            for k, v in r.items():
                if hasattr(v, 'isoformat'):
                    r[k] = v.isoformat()
                elif hasattr(v, '__float__'):
                    r[k] = float(v)

        return jsonify({"success": True, "tournaments": rows})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  POST /tournaments
# ════════════════════════════════════════════════════════════
@app.route("/tournaments", methods=["POST"])
def create_tournament():
    data = request.json
    required = ["organizer_id", "tournament_name", "tournament_date",
                "registration_deadline", "registration_fee",
                "allowed_class", "game_mode", "slots", "prize_amount"]
    missing = [f for f in required if data.get(f) in (None, "")]
    if missing:
        return jsonify({"success": False,
                        "message": f"Missing: {', '.join(missing)}"}), 400

    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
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
            data["tournament_date"],
            data["registration_deadline"],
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
    data       = request.json
    organizer  = data.get("organizer_id")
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

        set_clause = ", ".join(f"{k} = %s" for k in updates)
        values     = list(updates.values()) + [tournament_id]
        cursor.execute(f"UPDATE tournament SET {set_clause} WHERE tournament_id = %s",
                       values)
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
# ════════════════════════════════════════════════════════════
@app.route("/tournaments/<int:tournament_id>", methods=["DELETE"])
def delete_tournament(tournament_id):
    organizer = request.json.get("organizer_id") if request.json else None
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
# ════════════════════════════════════════════════════════════
@app.route("/tournaments/<int:tournament_id>/status", methods=["PATCH"])
def set_status(tournament_id):
    data      = request.json
    organizer = data.get("organizer_id")
    status    = (data.get("status") or "").lower()
    valid     = {"open", "closed", "ongoing", "cancelled"}

    if not organizer or status not in valid:
        return jsonify({"success": False,
                        "message": f"organizer_id and status ({'/'.join(valid)}) required"}), 400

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
    data        = request.json
    customer_id = data.get("customer_id")
    payment     = data.get("payment_method", "")

    if not customer_id or not payment:
        return jsonify({"success": False,
                        "message": "customer_id and payment_method are required"}), 400

    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        # ── Fetch tournament info ─────────────────────────
        cursor.execute(
            "SELECT slots, tournament_status, allowed_class "
            "FROM tournament WHERE tournament_id = %s",
            (tournament_id,)
        )
        t = cursor.fetchone()
        if not t:
            return jsonify({"success": False, "message": "Tournament not found"}), 404
        if t["tournament_status"] != "open":
            return jsonify({"success": False,
                            "message": "Registration is not open for this tournament"}), 409

        # ── Fetch player's stored billiard_class from DB ──
        cursor.execute(
            "SELECT billiard_class FROM users WHERE user_id = %s",
            (customer_id,)
        )
        user = cursor.fetchone()
        if not user:
            return jsonify({"success": False, "message": "Player not found"}), 404

        player_class  = (user.get("billiard_class") or "").upper().strip()
        allowed_class = (t.get("allowed_class") or "").strip()

        # ── Class eligibility check (skip when "Open") ────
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

        # ── Slot count check ──────────────────────────────
        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM tournament_registration WHERE tournament_id = %s",
            (tournament_id,)
        )
        filled = cursor.fetchone()["cnt"]
        if filled >= t["slots"]:
            return jsonify({"success": False, "message": "This tournament is full"}), 409

        # ── Duplicate check ───────────────────────────────
        cursor.execute(
            "SELECT 1 FROM tournament_registration "
            "WHERE tournament_id = %s AND customer_id = %s",
            (tournament_id, customer_id)
        )
        if cursor.fetchone():
            return jsonify({"success": False,
                            "message": "You are already registered for this tournament"}), 409

        # ── Insert registration ───────────────────────────
        cursor.execute("""
            INSERT INTO tournament_registration
                (tournament_id, customer_id, billiard_class)
            VALUES (%s, %s, %s)
        """, (tournament_id, customer_id, player_class))
        db.commit()
        return jsonify({"success": True, "message": "Registration confirmed ✅"})

    except mysql.connector.IntegrityError:
        db.rollback()
        return jsonify({"success": False, "message": "Already registered"}), 409
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


if __name__ == "__main__":
    app.run(debug=True, port=5002)