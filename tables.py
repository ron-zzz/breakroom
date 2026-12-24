from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
import os
import re
from datetime import date, timedelta, datetime

try:
    from groq import Groq
    _groq = Groq(api_key=os.getenv("GROQ_API_KEY"))
except Exception:
    _groq = None

_GROQ_MODEL = "llama-3.3-70b-versatile"

app = Flask(__name__)
CORS(app)

# Bridge to XAMPP MySQL
def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        port=int(os.getenv("DB_PORT", "3306")),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "breakroomdb")
    )

# ROUTE: Save the booking
@app.route('/add_booking', methods=['POST'])
def add_booking():
    data = request.get_json() 
    db = get_db()
    cursor = db.cursor(dictionary=True)

    try:       
        overlap_query = """
            SELECT booking_id FROM booking
            WHERE table_id = %s
              AND start_time < %s
              AND end_time   > %s
        """
        cursor.execute(overlap_query, (
            data['table_id'],
            data['end_time'],    # new end must be after existing start
            data['start_time'],  # new start must be before existing end
        ))
        conflict = cursor.fetchone()

        if conflict:
            return jsonify({
                "error": "This table is already booked during that time. Please choose a different time slot."
            }), 409

        # Check operating hours
        cursor.execute("""
            SELECT bh.hours FROM billiard_table bt
            JOIN billiard_hall bh ON bt.hall_id = bh.hall_id
            WHERE bt.table_id = %s
        """, (data['table_id'],))
        hall_row = cursor.fetchone()
        if not hall_row or not hall_row.get('hours'):
            return jsonify({"error": "This hall has not configured its operating hours yet. Booking is currently unavailable."}), 400
        def _to_min(s):
            m = re.match(r'(\d{1,2}):(\d{2})\s*(AM|PM)', s.strip(), re.I)
            if not m: return None
            h, mn, ap = int(m[1]), int(m[2]), m[3].upper()
            if ap == 'AM' and h == 12: h = 0
            if ap == 'PM' and h != 12: h += 12
            return h * 60 + mn
        parts = re.split(r'\s*[–—-]\s*', hall_row['hours'])
        if len(parts) == 2:
            op, cl = _to_min(parts[0]), _to_min(parts[1])
            if op is not None and cl is not None:
                start_dt = datetime.fromisoformat(data['start_time'])
                end_dt = datetime.fromisoformat(data['end_time'])
                bm = start_dt.hour * 60 + start_dt.minute
                em = end_dt.hour * 60 + end_dt.minute
                overnight = cl <= op
                start_in = (bm >= op or bm < cl) if overnight else (bm >= op and bm < cl)
                crossed = end_dt.date() > start_dt.date()
                if overnight:
                    end_in = (em % 1440 <= cl if crossed else em >= op) if bm >= op else (em <= cl)
                else:
                    end_in = not crossed and em <= cl
                if not start_in or not end_in:
                    return jsonify({"error": f"Booking must start and end within operating hours ({hall_row['hours']})."}), 400

        reservation_fee = float(data.get('reservation_fee', 0))
        insert_query = """
            INSERT INTO booking (customer_id, table_id, start_time, end_time, reserved_hours, total_amount, reservation_fee, payment_method)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        values = (
            data['customer_id'],
            data['table_id'],
            data['start_time'],
            data['end_time'],
            data['hours'],
            data['total'],
            reservation_fee,
            data.get('payment_method', 'Cash on Site')
        )
        cursor.execute(insert_query, values)
        db.commit()
        return jsonify({"message": "Table successfully booked!", "booking_id": cursor.lastrowid}), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/get_bookings', methods=['GET'])
def get_bookings():
    hall_id     = request.args.get('hall_id')
    limit       = int(request.args.get('limit', 0))
    include_all = request.args.get('all', '0') == '1'
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        base = """
            SELECT b.booking_id,
                   COALESCE(u.full_name, b.player_name) AS full_name,
                   bt.table_number, b.table_id,
                   b.start_time, b.end_time, b.reserved_hours, b.total_amount,
                   b.reservation_fee, b.player_name, b.customer_id,
                   b.payment_method, b.payment_status
            FROM booking b
            LEFT JOIN users u ON b.customer_id = u.user_id
            JOIN billiard_table bt ON b.table_id = bt.table_id
        """
        time_filter = "" if include_all else " AND b.end_time > NOW()"
        if hall_id:
            sql    = base + f" WHERE bt.hall_id = %s AND b.is_cleared = 0{time_filter} ORDER BY b.start_time DESC"
            params = (hall_id,)
        else:
            cleared_filter = " AND b.is_cleared = 0"
            sql    = base + (f" WHERE b.end_time > NOW(){cleared_filter} ORDER BY b.start_time DESC"
                             if not include_all else f" WHERE b.is_cleared = 0 ORDER BY b.start_time DESC")
            params = ()
        if limit:
            sql += f" LIMIT {limit}"
        cursor.execute(sql, params)
        results = cursor.fetchall()
        for r in results:
            for k in ('start_time', 'end_time'):
                if r[k] and hasattr(r[k], 'isoformat'):
                    r[k] = r[k].isoformat()
            for k in ('reserved_hours', 'total_amount', 'reservation_fee'):
                if r[k] is not None:
                    r[k] = float(r[k])
        return jsonify(results)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/bookings/<int:booking_id>/payment_status', methods=['PATCH'])
def update_payment_status(booking_id):
    data = request.get_json()
    status = data.get('payment_status')
    if status not in ('paid', 'unpaid'):
        return jsonify({"success": False, "message": "Invalid status"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT payment_status FROM booking WHERE booking_id = %s", (booking_id,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"success": False, "message": "Booking not found"}), 404
        if row['payment_status'] == 'paid' and status == 'unpaid':
            return jsonify({"success": False, "message": "Paid bookings cannot be reverted to unpaid"}), 403
        cursor2 = db.cursor()
        cursor2.execute("UPDATE booking SET payment_status = %s WHERE booking_id = %s", (status, booking_id))
        db.commit()
        cursor2.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/bookings/<int:booking_id>', methods=['DELETE'])
def cancel_booking(booking_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT payment_status FROM booking WHERE booking_id = %s", (booking_id,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"success": False, "message": "Booking not found"}), 404
        if row['payment_status'] != 'unpaid':
            return jsonify({"success": False, "message": "Only unpaid bookings can be cancelled"}), 403
        cursor2 = db.cursor()
        cursor2.execute("DELETE FROM booking WHERE booking_id = %s", (booking_id,))
        db.commit()
        cursor2.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/bookings/clear', methods=['POST'])
def clear_booking_history():
    hall_id = request.args.get('hall_id')
    if not hall_id:
        return jsonify({"success": False, "message": "hall_id required"}), 400
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("""
            UPDATE booking b
            JOIN billiard_table bt ON b.table_id = bt.table_id
            SET b.is_cleared = 1
            WHERE bt.hall_id = %s AND b.end_time < NOW() AND b.is_cleared = 0
        """, (hall_id,))
        db.commit()
        return jsonify({"success": True, "cleared": cursor.rowcount})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ── Table CRUD ───────────────────────────────────────────────

@app.route('/tables', methods=['GET'])
def get_tables():
    owner_id = request.args.get('owner_id')
    hall_id  = request.args.get('hall_id')
    if not owner_id and not hall_id:
        return jsonify({"success": False, "message": "owner_id or hall_id required"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        if owner_id:
            cursor.execute(
                "SELECT hall_id FROM billiard_hall WHERE owner_id = %s LIMIT 1", (owner_id,)
            )
            hall = cursor.fetchone()
            if not hall:
                return jsonify({"success": False, "message": "No hall found for this owner"}), 404
            target_hall_id = hall['hall_id']
        else:
            target_hall_id = int(hall_id)
        cursor.execute(
            "SELECT table_id, table_number, hourly_rate, table_status "
            "FROM billiard_table WHERE hall_id = %s ORDER BY table_id ASC",
            (target_hall_id,)
        )
        rows = cursor.fetchall()
        for r in rows:
            r['hourly_rate'] = float(r['hourly_rate'])
            # Normalise: front-end uses 'available' | 'closed' (DB stores 'occupied' for closed)
            if r['table_status'] == 'occupied':
                r['table_status'] = 'closed'
        return jsonify({"success": True, "tables": rows})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/tables', methods=['POST'])
def create_table():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"success": False, "message": "Request body must be valid JSON"}), 400
    required = ['owner_id', 'table_number', 'hourly_rate', 'table_status']
    missing = [f for f in required if data.get(f) is None]
    if missing:
        return jsonify({"success": False, "message": f"Missing: {', '.join(missing)}"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT hall_id FROM billiard_hall WHERE owner_id = %s LIMIT 1", (data['owner_id'],)
        )
        hall = cursor.fetchone()
        if not hall:
            return jsonify({"success": False, "message": "No hall found for this owner"}), 404
        cursor.execute(
            "INSERT INTO billiard_table (hall_id, table_number, hourly_rate, table_status) "
            "VALUES (%s, %s, %s, %s)",
            (hall['hall_id'], data['table_number'], data['hourly_rate'], data['table_status'])
        )
        db.commit()
        return jsonify({"success": True, "table_id": cursor.lastrowid}), 201
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/tables/<int:table_id>', methods=['PUT'])
def update_table(table_id):
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"success": False, "message": "Request body must be valid JSON"}), 400
    allowed = {'table_number', 'hourly_rate', 'table_status'}
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return jsonify({"success": False, "message": "No updatable fields provided"}), 400
    db = get_db()
    cursor = db.cursor()
    try:
        set_clause = ", ".join(f"{k} = %s" for k in updates)
        values = list(updates.values()) + [table_id]
        cursor.execute(f"UPDATE billiard_table SET {set_clause} WHERE table_id = %s", values)
        db.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/tables/<int:table_id>/status', methods=['PATCH'])
def toggle_table_status(table_id):
    """Toggle a table between 'available' and 'closed'.
    Accepts optional JSON body: { "table_status": "available" | "closed" }
    If no body is given, the current status is flipped automatically.
    'closed' is stored as 'occupied' in the DB enum; the API surface uses 'closed'
    so the front-end stays consistent.
    """
    data = request.get_json(silent=True) or {}
    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        # ── 1. Fetch current status ───────────────────────────────────────
        cursor.execute(
            "SELECT table_status FROM billiard_table WHERE table_id = %s",
            (table_id,)
        )
        row = cursor.fetchone()
        if not row:
            return jsonify({"success": False, "message": "Table not found"}), 404

        current_db = row['table_status']   # 'available' | 'reserved' | 'occupied'

        # ── 2. Determine desired new status ──────────────────────────────
        if 'table_status' in data:
            requested = data['table_status'].lower()
            if requested not in ('available', 'closed'):
                return jsonify({"success": False,
                                "message": "table_status must be 'available' or 'closed'"}), 400
            new_db = 'occupied' if requested == 'closed' else 'available'
        else:
            # Toggle: anything that isn't 'available' → close it; 'available' → open it
            new_db = 'available' if current_db != 'available' else 'occupied'

        # ── 3. Persist ────────────────────────────────────────────────────
        cursor.execute(
            "UPDATE billiard_table SET table_status = %s WHERE table_id = %s",
            (new_db, table_id)
        )
        db.commit()

        # Return the status using the front-end vocabulary ('closed' not 'occupied')
        api_status = 'closed' if new_db == 'occupied' else 'available'
        return jsonify({"success": True, "table_status": api_status})

    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/tables/<int:table_id>', methods=['DELETE'])
def delete_table(table_id):
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("SELECT COUNT(*) FROM booking WHERE table_id = %s", (table_id,))
        if cursor.fetchone()[0] > 0:
            return jsonify({
                "success": False,
                "message": "Cannot delete a table that has existing bookings."
            }), 409
        cursor.execute("DELETE FROM billiard_table WHERE table_id = %s", (table_id,))
        db.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/halls/<int:hall_id>', methods=['GET'])
def get_hall(hall_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT bh.hall_id, bh.owner_id, bh.hall_name, bh.description,
                   bh.street_address, bh.location, bh.hours,
                   bh.postal_code, bh.contact_number, bh.header_color, bh.hall_icon,
                   COUNT(DISTINCT bt.table_id)   AS table_count,
                   ROUND(AVG(hr.star_rating), 1) AS avg_rating
            FROM   billiard_hall bh
            LEFT JOIN billiard_table bt ON bt.hall_id = bh.hall_id
            LEFT JOIN hall_review    hr ON hr.hall_id = bh.hall_id
            WHERE  bh.hall_id = %s
            GROUP  BY bh.hall_id, bh.owner_id, bh.hall_name, bh.description,
                      bh.street_address, bh.location, bh.hours,
                      bh.postal_code, bh.contact_number, bh.header_color, bh.hall_icon
        """, (hall_id,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"success": False, "message": "Hall not found"}), 404
        if row['avg_rating'] is not None:
            row['avg_rating'] = float(row['avg_rating'])
        return jsonify({"success": True, "hall": row})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/halls/<int:hall_id>', methods=['PATCH'])
def update_hall(hall_id):
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"success": False, "message": "Request body must be valid JSON"}), 400
    allowed = {'hall_name', 'description', 'street_address', 'location', 'hours', 'header_color', 'hall_icon'}
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return jsonify({"success": False, "message": "No updatable fields provided"}), 400
    db = get_db()
    cursor = db.cursor()
    try:
        set_clause = ", ".join(f"{k} = %s" for k in updates)
        values = list(updates.values()) + [hall_id]
        cursor.execute(f"UPDATE billiard_hall SET {set_clause} WHERE hall_id = %s", values)
        db.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/bookings', methods=['GET'])
def get_player_bookings():
    customer_id = request.args.get('customer_id')
    if not customer_id:
        return jsonify({"success": False, "message": "customer_id required"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT b.booking_id, b.table_id, b.start_time, b.end_time,
                   b.reserved_hours, b.total_amount, b.reservation_fee,
                   b.payment_status, b.created_at,
                   bt.table_number, bh.hall_name, bh.hall_id,
                   hr.star_rating AS review_rating
            FROM booking b
            JOIN billiard_table bt ON b.table_id = bt.table_id
            JOIN billiard_hall bh ON bt.hall_id = bh.hall_id
            LEFT JOIN hall_review hr ON hr.booking_id = b.booking_id
            WHERE b.customer_id = %s
            ORDER BY b.start_time DESC
        """, (customer_id,))
        rows = cursor.fetchall()
        for r in rows:
            for k in ('start_time', 'end_time', 'created_at'):
                if r[k] is not None and hasattr(r[k], 'isoformat'):
                    r[k] = r[k].isoformat()
            for k in ('reserved_hours', 'total_amount', 'reservation_fee'):
                if r[k] is not None:
                    r[k] = float(r[k])
            if r.get('review_rating') is not None:
                r['review_rating'] = int(r['review_rating'])
        return jsonify({"success": True, "bookings": rows})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/bookings/walkin', methods=['POST'])
def add_walkin_booking():
    data           = request.get_json()
    owner_id       = data.get('owner_id')
    table_id       = data.get('table_id')
    player_name    = (data.get('player_name') or '').strip()
    player_email   = (data.get('player_email') or '').strip() or None
    start_time     = data.get('start_time')
    end_time       = data.get('end_time')
    hours          = data.get('hours')
    total          = float(data.get('total', 0))
    payment_method = data.get('payment_method', 'Cash on Site')
    phone_number   = (data.get('phone_number') or '').strip() or None
    reservation_fee = float(data.get('reservation_fee', 0))

    if not owner_id:
        return jsonify({"success": False, "message": "owner_id required"}), 400
    if not player_name:
        return jsonify({"success": False, "message": "player_name required"}), 400
    if payment_method in ('GCash', 'Maya') and not phone_number:
        return jsonify({"success": False, "message": "Phone number required for GCash/Maya"}), 400

    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT bh.hall_id FROM billiard_table bt
            JOIN billiard_hall bh ON bt.hall_id = bh.hall_id
            WHERE bt.table_id = %s AND bh.owner_id = %s
        """, (table_id, owner_id))
        if not cursor.fetchone():
            return jsonify({"success": False, "message": "Table not found or not owned by you"}), 403

        cursor.execute("""
            SELECT booking_id FROM booking
            WHERE table_id = %s AND start_time < %s AND end_time > %s
        """, (table_id, end_time, start_time))
        if cursor.fetchone():
            return jsonify({"success": False, "message": "This table is already booked during that time."}), 409

        cursor.execute("""
            SELECT bh.hours FROM billiard_table bt
            JOIN billiard_hall bh ON bt.hall_id = bh.hall_id
            WHERE bt.table_id = %s
        """, (table_id,))
        hall_row = cursor.fetchone()
        if hall_row and hall_row.get('hours'):
            def _to_min(s):
                m = re.match(r'(\d{1,2}):(\d{2})\s*(AM|PM)', s.strip(), re.I)
                if not m: return None
                h, mn, ap = int(m[1]), int(m[2]), m[3].upper()
                if ap == 'AM' and h == 12: h = 0
                if ap == 'PM' and h != 12: h += 12
                return h * 60 + mn
            parts = re.split(r'\s*[–—-]\s*', hall_row['hours'])
            if len(parts) == 2:
                op, cl = _to_min(parts[0]), _to_min(parts[1])
                if op is not None and cl is not None:
                    start_dt = datetime.fromisoformat(start_time)
                    end_dt   = datetime.fromisoformat(end_time)
                    bm = start_dt.hour * 60 + start_dt.minute
                    em = end_dt.hour  * 60 + end_dt.minute
                    overnight = cl <= op
                    start_in  = (bm >= op or bm < cl) if overnight else (bm >= op and bm < cl)
                    crossed   = end_dt.date() > start_dt.date()
                    if overnight:
                        end_in = (em % 1440 <= cl if crossed else em >= op) if bm >= op else (em <= cl)
                    else:
                        end_in = not crossed and em <= cl
                    if not start_in or not end_in:
                        return jsonify({"success": False,
                            "message": f"Booking must start and end within operating hours ({hall_row['hours']})."}), 400

        payment_status = 'paid' if payment_method in ('GCash', 'Maya') else 'unpaid'
        cursor.execute("""
            INSERT INTO booking
              (customer_id, table_id, player_name, player_email, start_time, end_time,
               reserved_hours, total_amount, reservation_fee, payment_method, payment_status)
            VALUES (NULL, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (table_id, player_name, player_email, start_time, end_time,
              hours, total, reservation_fee, payment_method, payment_status))
        db.commit()
        return jsonify({"success": True, "booking_id": cursor.lastrowid}), 201
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/tables/<int:table_id>/bookings', methods=['GET'])
def get_table_bookings(table_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT b.booking_id, b.start_time, b.end_time, b.reserved_hours,
                   COALESCE(u.full_name, b.player_name) AS player_name
            FROM booking b
            LEFT JOIN users u ON b.customer_id = u.user_id
            WHERE b.table_id = %s
              AND b.end_time > NOW()
            ORDER BY b.start_time ASC
        """, (table_id,))
        rows = cursor.fetchall()
        for r in rows:
            for k in ('start_time', 'end_time'):
                if r[k] and hasattr(r[k], 'isoformat'):
                    r[k] = r[k].isoformat()
            if r['reserved_hours'] is not None:
                r['reserved_hours'] = float(r['reserved_hours'])
        return jsonify({"success": True, "bookings": rows})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/hall_stats', methods=['GET'])
def hall_stats():
    hall_id = request.args.get('hall_id')
    if not hall_id:
        return jsonify({"success": False, "message": "hall_id required"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT
                COUNT(b.booking_id) AS bookings_this_month,
                COALESCE(SUM(CASE WHEN b.payment_status IN ('paid', 'confirmed') THEN b.total_amount ELSE 0 END), 0) AS revenue_this_month,
                COALESCE(SUM(b.reserved_hours) / NULLIF(COUNT(b.booking_id), 0), 0) AS avg_session
            FROM booking b
            JOIN billiard_table bt ON b.table_id = bt.table_id
            WHERE bt.hall_id = %s
              AND MONTH(b.start_time) = MONTH(NOW())
              AND YEAR(b.start_time)  = YEAR(NOW())
        """, (hall_id,))
        stats = cursor.fetchone()
        cursor.execute(
            "SELECT COUNT(*) AS active_tables FROM billiard_table WHERE hall_id = %s AND table_status = 'available'",
            (hall_id,)
        )
        tables = cursor.fetchone()
        cursor.execute(
            "SELECT ROUND(AVG(star_rating), 1) AS avg_rating FROM hall_review WHERE hall_id = %s",
            (hall_id,)
        )
        rating = cursor.fetchone()
        return jsonify({
            "success": True,
            "bookings_this_month": int(stats['bookings_this_month']),
            "revenue_this_month":  float(stats['revenue_this_month']),
            "avg_session":         round(float(stats['avg_session'] or 0), 1),
            "active_tables":       int(tables['active_tables']),
            "avg_rating":          float(rating['avg_rating']) if rating['avg_rating'] else None
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/weekly_revenue', methods=['GET'])
def weekly_revenue():
    hall_id = request.args.get('hall_id')
    if not hall_id:
        return jsonify({"success": False, "message": "hall_id required"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        # DAYOFWEEK: 1=Sun 2=Mon 3=Tue 4=Wed 5=Thu 6=Fri 7=Sat
        # YEARWEEK mode 1 = ISO week (Monday start)
        cursor.execute("""
            SELECT
                DAYOFWEEK(b.start_time) AS dow,
                COALESCE(SUM(CASE WHEN b.payment_status IN ('paid', 'confirmed') THEN b.total_amount ELSE 0 END), 0) AS revenue
            FROM booking b
            JOIN billiard_table bt ON b.table_id = bt.table_id
            WHERE bt.hall_id = %s
              AND YEARWEEK(b.start_time, 1) = YEARWEEK(NOW(), 1)
            GROUP BY DAYOFWEEK(b.start_time)
        """, (hall_id,))
        rows = cursor.fetchall()
        dow_map = {r['dow']: float(r['revenue']) for r in rows}
        days = [
            {'day': 'Mon', 'revenue': dow_map.get(2, 0)},
            {'day': 'Tue', 'revenue': dow_map.get(3, 0)},
            {'day': 'Wed', 'revenue': dow_map.get(4, 0)},
            {'day': 'Thu', 'revenue': dow_map.get(5, 0)},
            {'day': 'Fri', 'revenue': dow_map.get(6, 0)},
            {'day': 'Sat', 'revenue': dow_map.get(7, 0)},
            {'day': 'Sun', 'revenue': dow_map.get(1, 0)},
        ]
        return jsonify({"success": True, "days": days})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/peak_hours', methods=['GET'])
def peak_hours():
    hall_id = request.args.get('hall_id')
    if not hall_id:
        return jsonify({"success": False, "message": "hall_id required"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT HOUR(b.start_time) AS hour_of_day, COUNT(b.booking_id) AS booking_count
            FROM booking b
            JOIN billiard_table bt ON b.table_id = bt.table_id
            WHERE bt.hall_id = %s
              AND MONTH(b.start_time) = MONTH(NOW())
              AND YEAR(b.start_time)  = YEAR(NOW())
            GROUP BY HOUR(b.start_time)
        """, (hall_id,))
        rows = cursor.fetchall()
        hour_map = {r['hour_of_day']: int(r['booking_count']) for r in rows}
        hours = [{'hour': h, 'bookings': hour_map.get(h, 0)} for h in range(24)]
        return jsonify({"success": True, "hours": hours})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/table_revenue', methods=['GET'])
def table_revenue():
    hall_id = request.args.get('hall_id')
    if not hall_id:
        return jsonify({"success": False, "message": "hall_id required"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT bt.table_number, bt.table_id,
                   COUNT(b.booking_id) AS booking_count,
                   COALESCE(SUM(CASE WHEN b.payment_status IN ('paid', 'confirmed') THEN b.total_amount ELSE 0 END), 0) AS revenue
            FROM billiard_table bt
            LEFT JOIN booking b ON b.table_id = bt.table_id
                AND MONTH(b.start_time) = MONTH(NOW())
                AND YEAR(b.start_time)  = YEAR(NOW())
            WHERE bt.hall_id = %s
            GROUP BY bt.table_id, bt.table_number
            ORDER BY revenue DESC
        """, (hall_id,))
        rows = cursor.fetchall()
        for r in rows:
            r['revenue'] = float(r['revenue'])
            r['booking_count'] = int(r['booking_count'])
        return jsonify({"success": True, "tables": rows})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/monthly_trend', methods=['GET'])
def monthly_trend():
    hall_id = request.args.get('hall_id')
    if not hall_id:
        return jsonify({"success": False, "message": "hall_id required"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT YEARWEEK(b.start_time, 1) AS week_key,
                   MIN(DATE(b.start_time))   AS week_start,
                   COALESCE(SUM(CASE WHEN b.payment_status IN ('paid', 'confirmed') THEN b.total_amount ELSE 0 END), 0) AS revenue
            FROM booking b
            JOIN billiard_table bt ON b.table_id = bt.table_id
            WHERE bt.hall_id = %s
              AND b.start_time >= DATE_SUB(CURDATE(), INTERVAL 28 DAY)
            GROUP BY YEARWEEK(b.start_time, 1)
            ORDER BY week_key ASC
            LIMIT 4
        """, (hall_id,))
        rows = cursor.fetchall()
        result = []
        for r in rows:
            ws = r['week_start']
            result.append({
                'week_start': ws.isoformat() if hasattr(ws, 'isoformat') else str(ws),
                'revenue': float(r['revenue'])
            })
        # Pad to 4 weeks if fewer results
        today = date.today()
        existing_keys = {r['week_start'] for r in result}
        for i in range(3, -1, -1):
            d = today - timedelta(days=i * 7)
            monday = d - timedelta(days=d.weekday())
            k = monday.isoformat()
            if k not in existing_keys and len(result) < 4:
                result.insert(0, {'week_start': k, 'revenue': 0})
        return jsonify({"success": True, "weeks": result[-4:]})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


def _build_ai_context(hall_id, db):
    """Fetch all hall stats from DB and return a plain-text context string for Gemini."""
    cursor = db.cursor(dictionary=True)
    try:
        # Hall name
        cursor.execute("SELECT hall_name FROM billiard_hall WHERE hall_id = %s", (hall_id,))
        hall_row = cursor.fetchone()
        hall_name = hall_row['hall_name'] if hall_row else f"Hall #{hall_id}"

        # Monthly stats
        cursor.execute("""
            SELECT COUNT(b.booking_id) AS bookings_this_month,
                   COALESCE(SUM(CASE WHEN b.payment_status='paid' THEN b.total_amount ELSE 0 END),0) AS revenue_this_month,
                   COALESCE(SUM(b.reserved_hours)/NULLIF(COUNT(b.booking_id),0),0) AS avg_session
            FROM booking b JOIN billiard_table bt ON b.table_id=bt.table_id
            WHERE bt.hall_id=%s AND MONTH(b.start_time)=MONTH(NOW()) AND YEAR(b.start_time)=YEAR(NOW())
        """, (hall_id,))
        stats = cursor.fetchone()

        cursor.execute("SELECT COUNT(*) AS active FROM billiard_table WHERE hall_id=%s AND table_status='available'", (hall_id,))
        active = cursor.fetchone()['active']

        cursor.execute("SELECT ROUND(AVG(star_rating),1) AS rating FROM hall_review WHERE hall_id=%s", (hall_id,))
        rating_row = cursor.fetchone()
        rating = float(rating_row['rating']) if rating_row and rating_row['rating'] else None

        # Weekly revenue
        cursor.execute("""
            SELECT DAYOFWEEK(b.start_time) AS dow,
                   COALESCE(SUM(CASE WHEN b.payment_status='paid' THEN b.total_amount ELSE 0 END),0) AS revenue
            FROM booking b JOIN billiard_table bt ON b.table_id=bt.table_id
            WHERE bt.hall_id=%s AND YEARWEEK(b.start_time,1)=YEARWEEK(NOW(),1)
            GROUP BY DAYOFWEEK(b.start_time)
        """, (hall_id,))
        dow_map = {r['dow']: float(r['revenue']) for r in cursor.fetchall()}
        week_days = [('Mon',2),('Tue',3),('Wed',4),('Thu',5),('Fri',6),('Sat',7),('Sun',1)]

        # 4-week trend
        cursor.execute("""
            SELECT YEARWEEK(b.start_time,1) AS wk, MIN(DATE(b.start_time)) AS ws,
                   COALESCE(SUM(CASE WHEN b.payment_status='paid' THEN b.total_amount ELSE 0 END),0) AS rev
            FROM booking b JOIN billiard_table bt ON b.table_id=bt.table_id
            WHERE bt.hall_id=%s AND b.start_time >= DATE_SUB(CURDATE(), INTERVAL 28 DAY)
            GROUP BY YEARWEEK(b.start_time,1) ORDER BY wk ASC LIMIT 4
        """, (hall_id,))
        trend_rows = cursor.fetchall()

        # Peak hours (top 5)
        cursor.execute("""
            SELECT HOUR(b.start_time) AS hr, COUNT(*) AS cnt
            FROM booking b JOIN billiard_table bt ON b.table_id=bt.table_id
            WHERE bt.hall_id=%s AND MONTH(b.start_time)=MONTH(NOW()) AND YEAR(b.start_time)=YEAR(NOW())
            GROUP BY HOUR(b.start_time) ORDER BY cnt DESC LIMIT 5
        """, (hall_id,))
        peak_rows = cursor.fetchall()

        # Table revenue
        cursor.execute("""
            SELECT bt.table_number,
                   COALESCE(SUM(CASE WHEN b.payment_status='paid' THEN b.total_amount ELSE 0 END),0) AS rev,
                   COUNT(b.booking_id) AS cnt
            FROM billiard_table bt
            LEFT JOIN booking b ON b.table_id=bt.table_id
                AND MONTH(b.start_time)=MONTH(NOW()) AND YEAR(b.start_time)=YEAR(NOW())
            WHERE bt.hall_id=%s GROUP BY bt.table_id, bt.table_number ORDER BY rev DESC
        """, (hall_id,))
        table_rows = cursor.fetchall()

        lines = [
            f'You are an AI assistant for BreakRoom, a web-based billiards hall booking and management platform. '
            f'You are currently helping the owner of a hall called "{hall_name}".',
            '',
            'ABOUT BREAKROOM:',
            '- Players can browse billiard halls, book tables online, track their bookings in the Player Hub, and rate halls after payment is confirmed.',
            '- To book a table: players click "Booking" in the navigation bar, select a hall, pick a table and time slot, then submit.',
            '- Hall owners manage their halls, tables, bookings, and payments through the Owner Hub.',
            '- Owners can view detailed analytics (revenue, peak hours, table performance) on the Reports page (where this chat is).',
            '- Players rate a hall only after the owner marks their booking as paid.',
            '- The platform supports multiple halls; each hall can have multiple billiard tables.',
            '',
            'YOUR ROLE: Answer questions about both the platform features AND the analytics data below. Be concise and helpful.',
            '',
            f'ANALYTICS DATA FOR "{hall_name}" (this month):',
            f'- Bookings: {int(stats["bookings_this_month"])}',
            f'- Revenue (paid): ₱{float(stats["revenue_this_month"]):.2f}',
            f'- Avg session: {round(float(stats["avg_session"] or 0), 1)} hrs  |  Active tables: {active}  |  Rating: {f"{rating}/5" if rating else "N/A"}',
            '',
            'THIS WEEK (Mon-Sun):',
        ]
        for day_name, dow in week_days:
            lines.append(f'- {day_name}: ₱{dow_map.get(dow, 0):.2f}')

        lines.append('')
        lines.append('4-WEEK TREND:')
        for r in trend_rows:
            ws = r['ws'].isoformat() if hasattr(r['ws'], 'isoformat') else str(r['ws'])
            lines.append(f'- Week of {ws}: ₱{float(r["rev"]):.2f}')

        lines.append('')
        lines.append('PEAK BOOKING HOURS (this month, top 5):')
        for r in peak_rows:
            lines.append(f'- {r["hr"]}:00-{r["hr"]+1}:00 -> {r["cnt"]} bookings')

        lines.append('')
        lines.append('TABLE REVENUE (this month):')
        for r in table_rows:
            lines.append(f'- {r["table_number"]}: ₱{float(r["rev"]):.2f} ({int(r["cnt"])} bookings)')

        return '\n'.join(lines)
    finally:
        cursor.close()


def _ai_error_message(e):
    msg = str(e)
    if '429' in msg or 'rate' in msg.lower():
        return "You've hit the Groq rate limit. Wait a moment and try again.", 429
    if '401' in msg or 'api key' in msg.lower() or 'authentication' in msg.lower():
        return "Invalid Groq API key. Check your GROQ_API_KEY environment variable.", 400
    return f"AI error: {msg}", 500


@app.route('/ai_insight', methods=['POST'])
def ai_insight():
    if not _groq:
        return jsonify({"success": False, "message": "AI not configured — install groq package"}), 503
    data = request.get_json(silent=True) or {}
    hall_id = data.get('hall_id')
    if not hall_id:
        return jsonify({"success": False, "message": "hall_id required"}), 400
    db = get_db()
    try:
        context = _build_ai_context(hall_id, db)
        prompt = (
            context + '\n\n'
            'Based on the data above, write a 3-5 sentence business summary for the hall owner. '
            'Highlight the top-earning table, busiest hour, revenue direction week-over-week, '
            'and one actionable recommendation. Use **bold** for key figures.'
        )
        response = _groq.chat.completions.create(
            model=_GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        return jsonify({"success": True, "insight": response.choices[0].message.content})
    except Exception as e:
        msg, code = _ai_error_message(e)
        return jsonify({"success": False, "message": msg}), code
    finally:
        db.close()


@app.route('/ai_chat', methods=['POST'])
def ai_chat():
    if not _groq:
        return jsonify({"success": False, "message": "AI not configured — install groq package"}), 503
    data = request.get_json(silent=True) or {}
    hall_id  = data.get('hall_id')
    messages = data.get('messages', [])
    if not hall_id or not messages:
        return jsonify({"success": False, "message": "hall_id and messages required"}), 400
    messages = messages[-20:]
    db = get_db()
    try:
        context = _build_ai_context(hall_id, db)
        groq_messages = [{"role": "system", "content": context}]
        for m in messages:
            role = "assistant" if m.get("role") in ("assistant", "model") else "user"
            groq_messages.append({"role": role, "content": m["content"]})
        response = _groq.chat.completions.create(
            model=_GROQ_MODEL,
            messages=groq_messages
        )
        return jsonify({"success": True, "reply": response.choices[0].message.content})
    except Exception as e:
        msg, code = _ai_error_message(e)
        return jsonify({"success": False, "message": msg}), code
    finally:
        db.close()


@app.route('/halls', methods=['GET'])
def get_halls():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT bh.hall_id, bh.owner_id, bh.hall_name, bh.description,
                   bh.street_address, bh.location, bh.hours, bh.header_color, bh.hall_icon,
                   COUNT(DISTINCT bt.table_id)          AS table_count,
                   ROUND(AVG(bt.hourly_rate), 0)         AS avg_rate,
                   ROUND(AVG(hr.star_rating), 1)         AS avg_rating
            FROM   billiard_hall bh
            LEFT JOIN billiard_table bt ON bt.hall_id = bh.hall_id
            LEFT JOIN hall_review    hr ON hr.hall_id = bh.hall_id
            GROUP  BY bh.hall_id, bh.owner_id, bh.hall_name, bh.description,
                      bh.street_address, bh.location, bh.hours, bh.header_color, bh.hall_icon
            ORDER  BY bh.hall_id ASC
        """)
        rows = cursor.fetchall()
        for r in rows:
            for k in ('avg_rate', 'avg_rating'):
                if r[k] is not None:
                    r[k] = float(r[k])
        return jsonify({"success": True, "halls": rows})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/player_stats', methods=['GET'])
def player_stats():
    player_id = request.args.get('player_id')
    if not player_id:
        return jsonify({"success": False, "message": "player_id required"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT
                COUNT(*) AS total_bookings,
                COALESCE(SUM(CASE WHEN payment_status = 'paid' THEN total_amount ELSE 0 END), 0) AS total_spent,
                u.created_at
            FROM booking b
            JOIN users u ON b.customer_id = u.user_id
            WHERE b.customer_id = %s
            GROUP BY u.created_at
        """, (player_id,))
        all_time = cursor.fetchone()

        if not all_time:
            cursor.execute("SELECT created_at FROM users WHERE user_id = %s", (player_id,))
            user_row = cursor.fetchone()
            all_time = {"total_bookings": 0, "total_spent": 0.0,
                        "created_at": user_row["created_at"] if user_row else None}

        cursor.execute("""
            SELECT
                COUNT(*) AS month_bookings,
                COALESCE(SUM(CASE WHEN payment_status = 'paid' THEN total_amount ELSE 0 END), 0) AS month_spent
            FROM booking
            WHERE customer_id = %s
              AND MONTH(start_time) = MONTH(NOW())
              AND YEAR(start_time)  = YEAR(NOW())
        """, (player_id,))
        this_month = cursor.fetchone()

        created_at = all_time.get("created_at")
        created_at_str = created_at.isoformat() if created_at and hasattr(created_at, 'isoformat') else str(created_at) if created_at else None

        return jsonify({
            "success": True,
            "total_bookings": int(all_time["total_bookings"]),
            "total_spent":    float(all_time["total_spent"]),
            "month_bookings": int(this_month["month_bookings"]),
            "month_spent":    float(this_month["month_spent"]),
            "created_at":     created_at_str
        })
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/hall_reviews', methods=['GET'])
def get_hall_reviews():
    hall_id = request.args.get('hall_id')
    if not hall_id:
        return jsonify({"success": False, "message": "hall_id required"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT hr.review_id, hr.star_rating, hr.comment, hr.created_at,
                   u.full_name AS reviewer_name
            FROM hall_review hr
            LEFT JOIN users u ON hr.customer_id = u.user_id
            WHERE hr.hall_id = %s
            ORDER BY hr.created_at DESC
            LIMIT 10
        """, (hall_id,))
        rows = cursor.fetchall()
        for r in rows:
            if r['created_at'] and hasattr(r['created_at'], 'isoformat'):
                r['created_at'] = r['created_at'].isoformat()
            if r['star_rating'] is not None:
                r['star_rating'] = int(r['star_rating'])
        return jsonify({"success": True, "reviews": rows})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/hall_reviews', methods=['POST'])
def submit_review():
    data        = request.get_json(silent=True) or {}
    customer_id = data.get('customer_id')
    booking_id  = data.get('booking_id')
    hall_id     = data.get('hall_id')
    star_rating = data.get('star_rating')
    comment     = (data.get('comment') or '').strip()

    if not all([customer_id, booking_id, hall_id, star_rating]):
        return jsonify({"success": False, "message": "customer_id, booking_id, hall_id, star_rating required"}), 400
    try:
        star_rating = int(star_rating)
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "star_rating must be a number 1–5"}), 400
    if star_rating not in (1, 2, 3, 4, 5):
        return jsonify({"success": False, "message": "star_rating must be between 1 and 5"}), 400

    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT b.booking_id, b.end_time, b.customer_id, b.payment_status, bt.hall_id
            FROM booking b
            JOIN billiard_table bt ON b.table_id = bt.table_id
            WHERE b.booking_id = %s
        """, (booking_id,))
        booking = cursor.fetchone()
        if not booking:
            return jsonify({"success": False, "message": "Booking not found"}), 404
        if str(booking['customer_id']) != str(customer_id):
            return jsonify({"success": False, "message": "Unauthorized"}), 403
        if str(booking['hall_id']) != str(hall_id):
            return jsonify({"success": False, "message": "Hall ID mismatch"}), 400
        if booking.get('payment_status') not in ('paid', 'confirmed'):
            return jsonify({"success": False, "message": "You can only rate after payment has been marked as paid."}), 403

        cursor.execute("SELECT review_id FROM hall_review WHERE booking_id = %s", (booking_id,))
        if cursor.fetchone():
            return jsonify({"success": False, "message": "You have already rated this booking"}), 409

        cursor.execute(
            "INSERT INTO hall_review (hall_id, customer_id, booking_id, star_rating, comment) VALUES (%s, %s, %s, %s, %s)",
            (hall_id, customer_id, booking_id, star_rating, comment or None)
        )
        db.commit()

        cursor.execute("SELECT ROUND(AVG(star_rating), 1) AS avg FROM hall_review WHERE hall_id = %s", (hall_id,))
        row = cursor.fetchone()
        new_avg = float(row['avg']) if row and row['avg'] else None
        return jsonify({"success": True, "message": "Review submitted!", "new_avg_rating": new_avg})
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/general_reviews', methods=['GET'])
def get_general_reviews():
    limit = request.args.get('limit', 10, type=int)
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT review_id, reviewer_name, star_rating, visit_type, comment, created_at "
            "FROM general_review ORDER BY created_at DESC LIMIT %s", (limit,)
        )
        rows = cursor.fetchall()
        reviews = []
        for r in rows:
            reviews.append({
                'review_id': r['review_id'],
                'reviewer_name': r['reviewer_name'],
                'star_rating': r['star_rating'],
                'visit_type': r['visit_type'] or '',
                'comment': r['comment'] or '',
                'created_at': r['created_at'].strftime('%B %Y') if r['created_at'] else ''
            })
        return jsonify(reviews)
    except Exception as e:
        return jsonify([])
    finally:
        cursor.close()
        db.close()


@app.route('/general_reviews', methods=['POST'])
def post_general_review():
    data = request.get_json() or {}
    name = (data.get('reviewer_name') or '').strip()
    rating = data.get('star_rating')
    visit_type = (data.get('visit_type') or '').strip() or None
    comment = (data.get('comment') or '').strip() or None
    if not name or not rating:
        return jsonify({'success': False, 'error': 'Name and rating are required.'}), 400
    try:
        rating = int(rating)
        if not (1 <= rating <= 5):
            return jsonify({'success': False, 'error': 'Rating must be 1–5.'}), 400
    except (ValueError, TypeError):
        return jsonify({'success': False, 'error': 'Invalid rating.'}), 400
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            "INSERT INTO general_review (reviewer_name, star_rating, visit_type, comment) VALUES (%s, %s, %s, %s)",
            (name, rating, visit_type, comment)
        )
        db.commit()
        return jsonify({'success': True, 'review_id': cursor.lastrowid})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        cursor.close()
        db.close()


if __name__ == "__main__":
    app.run(debug=True, port=5001)