from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector

app = Flask(__name__)
CORS(app)

# Bridge to XAMPP MySQL
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="", 
        database="breakroomdb"
    )

# ROUTE: Save the booking
@app.route('/add_booking', methods=['POST'])
def add_booking():
    data = request.get_json() 
    db = get_db_connection()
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
    db = get_db_connection()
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

if __name__ == "__main__":
    app.run(debug=True, port=5000)