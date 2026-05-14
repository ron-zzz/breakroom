import threading
from login import app as login_app
from tables import app as tables_app

def run_login():
    login_app.run(debug=False, port=5000, use_reloader=False)

def run_tables():
    tables_app.run(debug=False, port=5001, use_reloader=False)

if __name__ == "__main__":
    t1 = threading.Thread(target=run_login)
    t2 = threading.Thread(target=run_tables)

    t1.start()
    t2.start()

    t1.join()
    t2.join()