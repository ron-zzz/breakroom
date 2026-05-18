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

        
        insert_query = """
            INSERT INTO booking (customer_id, table_id, start_time, end_time, reserved_hours, total_amount) 
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        values = (
            data['customer_id'], 
            data['table_id'], 
            data['start_time'], 
            data['end_time'], 
            data['hours'], 
            data['total']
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
    db = get_db()
    cursor = db.cursor(dictionary=True)
    
    query = """
        SELECT ua.full_name, bt.table_number, b.start_time, b.end_time 
        FROM booking b
        JOIN user_account ua ON b.customer_id = ua.user_id
        JOIN billiard_table bt ON b.table_id = bt.table_id
        ORDER BY b.start_time ASC
    """
    cursor.execute(query)
    results = cursor.fetchall()
    
    cursor.close()
    db.close()
    return jsonify(results)

# ── Table CRUD ───────────────────────────────────────────────

@app.route('/tables', methods=['GET'])
def get_tables():
    owner_id = request.args.get('owner_id')
    if not owner_id:
        return jsonify({"success": False, "message": "owner_id required"}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT hall_id FROM billiard_hall WHERE owner_id = %s LIMIT 1", (owner_id,)
        )
        hall = cursor.fetchone()
        if not hall:
            return jsonify({"success": False, "message": "No hall found for this owner"}), 404
        cursor.execute(
            "SELECT table_id, table_number, hourly_rate, table_status "
            "FROM billiard_table WHERE hall_id = %s ORDER BY table_id ASC",
            (hall['hall_id'],)
        )
        rows = cursor.fetchall()
        for r in rows:
            r['hourly_rate'] = float(r['hourly_rate'])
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


@app.route('/halls', methods=['GET'])
def get_halls():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT bh.hall_id, bh.owner_id, bh.hall_name, bh.city, bh.province,
                   COUNT(DISTINCT bt.table_id)   AS table_count,
                   MIN(bt.hourly_rate)            AS min_rate,
                   ROUND(AVG(hr.star_rating), 1) AS avg_rating
            FROM   billiard_hall bh
            LEFT JOIN billiard_table bt ON bt.hall_id = bh.hall_id
            LEFT JOIN hall_review    hr ON hr.hall_id = bh.hall_id
            GROUP  BY bh.hall_id, bh.owner_id, bh.hall_name, bh.city, bh.province
            ORDER  BY bh.hall_id ASC
        """)
        rows = cursor.fetchall()
        for r in rows:
            for k in ('min_rate', 'avg_rating'):
                if r[k] is not None:
                    r[k] = float(r[k])
        return jsonify({"success": True, "halls": rows})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


if __name__ == "__main__":
    app.run(debug=True, port=5000)