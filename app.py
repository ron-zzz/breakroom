from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
CORS(app)

# ✅ MySQL connection (XAMPP)
db = mysql.connector.connect(
    host = "localhost",
    user = "root",
    password = "",
    database = "breakroomdb"
)

# ✅ SIGNUP ROUTE
@app.route("/signup", methods=["POST"])
def signup():
    data = request.json
    username = data["username"]
    email = data["email"]
    password = data["password"]

    hashed_password = generate_password_hash(password)

    cursor = db.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
            (username, email, hashed_password)
        )
        db.commit()
        return jsonify({"message": "Account created successfully ✅"})
    except mysql.connector.Error:
        return jsonify({"message": "Email already exists ❌"}), 400


# ✅ LOGIN ROUTE
@app.route("/login", methods=["POST"])
def login():
    data = request.json
    email = data["email"]
    password = data["password"]

    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
    user = cursor.fetchone()

    if user and check_password_hash(user["password"], password):
        return jsonify({"message": "Login successful ✅"})
    else:
        return jsonify({"message": "Invalid email or password ❌"}), 401


# ✅ RUN SERVER
if __name__ == "__main__":
    app.run(debug=True)