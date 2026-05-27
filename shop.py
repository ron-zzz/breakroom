from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
import os

app = Flask(__name__)
CORS(app, methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"])

def get_db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        port=int(os.getenv("DB_PORT", "3306")),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "breakroomdb")
    )


# ════════════════════════════════════════════════════════════
#  POST /orders
#  Payload: { user_id, order_id, items, total, payment }
# ════════════════════════════════════════════════════════════
@app.route("/orders", methods=["POST"])
def create_order():
    data     = request.json or {}
    user_id  = data.get("user_id")
    order_id = data.get("order_id")
    items    = data.get("items", [])
    total    = data.get("total", 0)
    payment  = data.get("payment", "cod")

    if not user_id or not order_id or not items:
        return jsonify({"success": False, "message": "Missing required fields"}), 400

    db     = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO shop_orders (order_id, user_id, total_amount, payment_method)
            VALUES (%s, %s, %s, %s)
            """,
            (order_id, user_id, total, payment)
        )
        for item in items:
            cursor.execute(
                """
                INSERT INTO shop_order_items (order_id, item_name, quantity, unit_price)
                VALUES (%s, %s, %s, %s)
                """,
                (order_id, item["name"], item["qty"], item["price"])
            )
        db.commit()
        return jsonify({"success": True, "order_id": order_id})
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  GET /orders/<user_id>
#  Returns the 10 most recent orders for a user with items.
# ════════════════════════════════════════════════════════════
@app.route("/orders/<int:user_id>", methods=["GET"])
def get_orders(user_id):
    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT order_id,
                   total_amount   AS total,
                   payment_method AS payment,
                   created_at
            FROM   shop_orders
            WHERE  user_id = %s
            ORDER  BY created_at DESC
            LIMIT  10
            """,
            (user_id,)
        )
        orders = cursor.fetchall()

        for order in orders:
            if order.get('created_at'):
                order['date'] = order['created_at'].strftime('%b %d, %Y')
            else:
                order['date'] = ''
            del order['created_at']
            cursor.execute(
                """
                SELECT item_name AS name, quantity AS qty, unit_price AS price
                FROM   shop_order_items
                WHERE  order_id = %s
                """,
                (order["order_id"],)
            )
            order["items"] = cursor.fetchall()

        return jsonify({"success": True, "orders": orders})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


@app.route("/orders/<int:user_id>", methods=["DELETE"])
def delete_orders(user_id):
    db     = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("SELECT order_id FROM shop_orders WHERE user_id = %s", (user_id,))
        order_ids = [r[0] for r in cursor.fetchall()]
        if order_ids:
            fmt = ','.join(['%s'] * len(order_ids))
            cursor.execute(f"DELETE FROM shop_order_items WHERE order_id IN ({fmt})", order_ids)
            cursor.execute("DELETE FROM shop_orders WHERE user_id = %s", (user_id,))
        db.commit()
        return jsonify({"success": True})
    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  GET /cart/<user_id>
#  Returns the user's cart items. Creates a cart row if none exists.
# ════════════════════════════════════════════════════════════
@app.route('/cart/<int:user_id>', methods=['GET'])
def get_cart(user_id):
    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT cart_id FROM cart WHERE customer_id = %s", (user_id,))
        row = cursor.fetchone()
        if not row:
            c2 = db.cursor()
            c2.execute("INSERT INTO cart (customer_id) VALUES (%s)", (user_id,))
            db.commit()
            cart_id = c2.lastrowid
            c2.close()
        else:
            cart_id = row['cart_id']
        cursor.execute("""
            SELECT cart_item_id, item_name, item_price, item_img, item_cat,
                   quantity, stock_limit
            FROM   cart_item
            WHERE  cart_id = %s
        """, (cart_id,))
        items = cursor.fetchall()
        for it in items:
            it['item_price'] = float(it['item_price']) if it['item_price'] else 0
        return jsonify({"success": True, "cart_id": cart_id, "items": items})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  POST /cart/<user_id>/items
#  Adds an item or increments its quantity if already present (upsert by name).
# ════════════════════════════════════════════════════════════
@app.route('/cart/<int:user_id>/items', methods=['POST'])
def add_cart_item(user_id):
    data  = request.get_json() or {}
    name  = data.get('name')
    price = data.get('price', 0)
    img   = data.get('img', '')
    cat   = data.get('cat', '')
    stock = data.get('stock_limit')
    if not name:
        return jsonify({"success": False, "message": "name required"}), 400
    db     = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT cart_id FROM cart WHERE customer_id = %s", (user_id,))
        row = cursor.fetchone()
        if not row:
            c2 = db.cursor()
            c2.execute("INSERT INTO cart (customer_id) VALUES (%s)", (user_id,))
            db.commit()
            cart_id = c2.lastrowid
            c2.close()
        else:
            cart_id = row['cart_id']
        cursor.execute(
            "SELECT cart_item_id, quantity FROM cart_item WHERE cart_id = %s AND item_name = %s",
            (cart_id, name)
        )
        existing = cursor.fetchone()
        c2 = db.cursor()
        if existing:
            new_qty = existing['quantity'] + 1
            c2.execute(
                "UPDATE cart_item SET quantity = %s WHERE cart_item_id = %s",
                (new_qty, existing['cart_item_id'])
            )
            db.commit()
            item_id = existing['cart_item_id']
        else:
            c2.execute(
                """
                INSERT INTO cart_item
                    (cart_id, item_name, item_price, item_img, item_cat, quantity, stock_limit)
                VALUES (%s, %s, %s, %s, %s, 1, %s)
                """,
                (cart_id, name, price, img, cat, stock)
            )
            db.commit()
            item_id = c2.lastrowid
        c2.close()
        return jsonify({"success": True, "cart_item_id": item_id})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  PATCH /cart/items/<cart_item_id>
#  Updates the quantity of a specific cart item.
# ════════════════════════════════════════════════════════════
@app.route('/cart/items/<int:cart_item_id>', methods=['PATCH'])
def update_cart_item(cart_item_id):
    qty    = (request.get_json() or {}).get('quantity', 1)
    db     = get_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            "UPDATE cart_item SET quantity = %s WHERE cart_item_id = %s",
            (qty, cart_item_id)
        )
        db.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  DELETE /cart/items/<cart_item_id>
#  Removes a single item from the cart.
# ════════════════════════════════════════════════════════════
@app.route('/cart/items/<int:cart_item_id>', methods=['DELETE'])
def delete_cart_item(cart_item_id):
    db     = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("DELETE FROM cart_item WHERE cart_item_id = %s", (cart_item_id,))
        db.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


# ════════════════════════════════════════════════════════════
#  DELETE /cart/<user_id>
#  Clears all items from the user's cart (e.g. after order placed).
# ════════════════════════════════════════════════════════════
@app.route('/cart/<int:user_id>', methods=['DELETE'])
def clear_cart(user_id):
    db     = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("SELECT cart_id FROM cart WHERE customer_id = %s", (user_id,))
        row = cursor.fetchone()
        if row:
            cursor.execute("DELETE FROM cart_item WHERE cart_id = %s", (row[0],))
            db.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        cursor.close()
        db.close()


if __name__ == "__main__":
    app.run(debug=True, port=5004)
