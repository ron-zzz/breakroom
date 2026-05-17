import threading
from login       import app as login_app
from tables      import app as tables_app
from tournaments import app as tournaments_app
from UserInfo    import app as userinfo_app
from shop        import app as shop_app

def run_login():
    login_app.run(debug=False, port=5000, use_reloader=False)

def run_tables():
    tables_app.run(debug=False, port=5001, use_reloader=False)

def run_tournaments():
    tournaments_app.run(debug=False, port=5002, use_reloader=False)

def run_userinfo():
    userinfo_app.run(debug=False, port=5003, use_reloader=False)

def run_shop():
    shop_app.run(debug=False, port=5004, use_reloader=False)

if __name__ == "__main__":
    threads = [
        threading.Thread(target=run_login,       name="login"),
        threading.Thread(target=run_tables,      name="tables"),
        threading.Thread(target=run_tournaments, name="tournaments"),
        threading.Thread(target=run_userinfo,    name="userinfo"),
        threading.Thread(target=run_shop,        name="shop"),
    ]

    for t in threads:
        t.daemon = True   # threads die automatically if the main process is killed
        t.start()
        print(f"[run_all] Started {t.name}")

    for t in threads:
        t.join()
