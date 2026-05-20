from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
import os

app = Flask(__name__)
CORS(app)

# Bridge to XAMPP MySQL
def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        port=int(os.getenv("DB_PORT", "3307")),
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

        
        insert_query = """
            INSERT INTO booking (customer_id, table_id, start_time, end_time, reserved_hours, total_amount, payment_method)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        values = (
            data['customer_id'],
            data['table_id'],
            data['start_time'],
            data['end_time'],
            data['hours'],
            data['total'],
            data.get('payment_method', 'Cash on Site')
        )
        cursor.execute(insert_query, values)
        db.commit()
        return jsonify({"message": "Table successfully booked!"}), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route('/get_bookings', methods=['GET'])
def get_bookings():
    hall_id = request.args.get('hall_id')
    limit   = int(request.args.get('limit', 0))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        base = """
            SELECT b.booking_id, u.full_name, bt.table_number, b.table_id,
                   b.start_time, b.end_time, b.reserved_hours, b.total_amount,
                   b.payment_method, b.payment_status
            FROM booking b
            JOIN users u ON b.customer_id = u.user_id
            JOIN billiard_table bt ON b.table_id = bt.table_id
        """
        if hall_id:
            sql = base + " WHERE bt.hall_id = %s ORDER BY b.start_time DESC"
            params = (hall_id,)
        else:
            sql = base + " ORDER BY b.start_time DESC"
            params = ()
        if limit:
            sql += f" LIMIT {limit}"
        cursor.execute(sql, params)
        results = cursor.fetchall()
        for r in results:
            for k in ('start_time', 'end_time'):
                if r[k] and hasattr(r[k], 'isoformat'):
                    r[k] = r[k].isoformat()
            for k in ('reserved_hours', 'total_amount'):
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
    cursor = db.cursor()
    try:
        cursor.execute(
            "UPDATE booking SET payment_status = %s WHERE booking_id = %s",
            (status, booking_id)
        )
        db.commit()
        return jsonify({"success": True})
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
                   bh.postal_code, bh.contact_number, bh.header_color,
                   COUNT(DISTINCT bt.table_id)   AS table_count,
                   ROUND(AVG(hr.star_rating), 1) AS avg_rating
            FROM   billiard_hall bh
            LEFT JOIN billiard_table bt ON bt.hall_id = bh.hall_id
            LEFT JOIN hall_review    hr ON hr.hall_id = bh.hall_id
            WHERE  bh.hall_id = %s
            GROUP  BY bh.hall_id, bh.owner_id, bh.hall_name, bh.description,
                      bh.street_address, bh.location, bh.hours,
                      bh.postal_code, bh.contact_number, bh.header_color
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
    allowed = {'hall_name', 'description', 'street_address', 'location', 'hours', 'header_color'}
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
                   b.reserved_hours, b.total_amount, b.payment_status, b.created_at,
                   bt.table_number, bh.hall_name, bh.hall_id
            FROM booking b
            JOIN billiard_table bt ON b.table_id = bt.table_id
            JOIN billiard_hall bh ON bt.hall_id = bh.hall_id
            WHERE b.customer_id = %s
            ORDER BY b.start_time DESC
        """, (customer_id,))
        rows = cursor.fetchall()
        for r in rows:
            for k in ('start_time', 'end_time', 'created_at'):
                if r[k] is not None and hasattr(r[k], 'isoformat'):
                    r[k] = r[k].isoformat()
            for k in ('reserved_hours', 'total_amount'):
                if r[k] is not None:
                    r[k] = float(r[k])
        return jsonify({"success": True, "bookings": rows})
    except Exception as e:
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
                   u.full_name AS player_name
            FROM booking b
            JOIN users u ON b.customer_id = u.user_id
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
                COALESCE(SUM(CASE WHEN b.payment_status = 'paid' THEN b.total_amount ELSE 0 END), 0) AS revenue_this_month,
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
                COALESCE(SUM(CASE WHEN b.payment_status = 'paid' THEN b.total_amount ELSE 0 END), 0) AS revenue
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


@app.route('/halls', methods=['GET'])
def get_halls():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT bh.hall_id, bh.owner_id, bh.hall_name, bh.description,
                   bh.street_address, bh.location, bh.hours, bh.header_color,
                   COUNT(DISTINCT bt.table_id)          AS table_count,
                   ROUND(AVG(bt.hourly_rate), 0)         AS avg_rate,
                   ROUND(AVG(hr.star_rating), 1)         AS avg_rating
            FROM   billiard_hall bh
            LEFT JOIN billiard_table bt ON bt.hall_id = bh.hall_id
            LEFT JOIN hall_review    hr ON hr.hall_id = bh.hall_id
            GROUP  BY bh.hall_id, bh.owner_id, bh.hall_name, bh.description,
                      bh.street_address, bh.location, bh.hours, bh.header_color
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


if __name__ == "__main__":
    app.run(debug=True, port=5001)