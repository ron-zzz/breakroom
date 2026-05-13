from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__, template_folder='signup_templates')
CORS(app)

def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="breakroomdb"
    )

@app.route("/signup", methods=["POST"])
def signup():
    data = request.json
    db = get_db()
    cursor = db.cursor()
    try:
        # Combine first and last name for your 'full_name' column
        full_name = f"{data['firstName']} {data['lastName']}"
        hashed_pw = generate_password_hash(data['password'])
        
        # Insert into user_account
        cursor.execute(
            "INSERT INTO user_account (full_name, date_of_birth, email, password, role) VALUES (%s, %s, %s, %s, %s)",
            (full_name, data['dob'], data['email'], hashed_pw, data['role'])
        )
        user_id = cursor.lastrowid

        # Insert into customer table if they are a player
        if data['role'] == 'Customer':
            cursor.execute("INSERT INTO customer (customer_id, billiard_class) VALUES (%s, %s)", 
                           (user_id, data.get('ranking')))

        db.commit()
        return jsonify({"success": True, "message": "Registration Complete! ✅"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 400
    finally:
        db.close()
        
@app.route("/login", methods=["POST"])
def login():
    data = request.json
    email = data.get('email')
    password = data.get('password')

    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        # Check if user exists in the user_account table
        cursor.execute("SELECT * FROM user_account WHERE email = %s", (email,))
        user = cursor.fetchone()

        if user and check_password_hash(user['password'], password):
            return jsonify({
                "success": True, 
                "message": "Login successful! ✅",
                "user": {
                    "name": user['full_name'],
                    "role": user['role']
                }
            })
        else:
            return jsonify({"success": False, "message": "Invalid email or password ❌"}), 401
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        db.close()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/signup-choice')
def signup_choice():
    return render_template('signup-choice.html')

@app.route('/signup-player')
def signup_player():
    return render_template('signup-player.html')

@app.route('/signup-owner')
def signup_owner():
    return render_template('signup-owner.html')

@app.route('/signup-picture')
def signup_picture():
    return render_template('signup-picture.html')

if __name__ == "__main__":
    app.run(debug=True, port=5500)

