import threading
from login import app as login_app
from tables import app as tables_app
from tournaments import app as tournaments_app
from UserInfo import app as userinfo_app  # 👈 NEW

def run_login():
    login_app.run(debug=False, port=5000, use_reloader=False)

def run_tables():
    tables_app.run(debug=False, port=5001, use_reloader=False)

def run_tournaments():
    tournaments_app.run(debug=False, port=5002, use_reloader=False)

def run_userinfo():
    userinfo_app.run(debug=False, port=5003, use_reloader=False)  # 👈 NEW PORT

if __name__ == "__main__":
    t1 = threading.Thread(target=run_login)
    t2 = threading.Thread(target=run_tables)
    t3 = threading.Thread(target=run_tournaments)
    t4 = threading.Thread(target=run_userinfo)  # 👈 NEW THREAD

    t1.start()
    t2.start()
    t3.start()
    t4.start()

    t1.join()
    t2.join()
    t3.join()
    t4.join()