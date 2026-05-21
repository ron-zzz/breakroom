import subprocess, sys
try:
    import groq
except ImportError:
    print("[run_all] Installing groq...")
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'groq', '-q'])

import threading
from login       import app as login_app
from tables      import app as tables_app
from tournaments import app as tournaments_app
from UserInfo    import app as userinfo_app
from shop        import app as shop_app

def run_login():
    login_app.run(host="0.0.0.0", debug=False, port=5000, use_reloader=False, threaded=True)

def run_tables():
    tables_app.run(host="0.0.0.0", debug=False, port=5001, use_reloader=False, threaded=True)

def run_tournaments():
    tournaments_app.run(host="0.0.0.0", debug=False, port=5002, use_reloader=False, threaded=True)

def run_userinfo():
    userinfo_app.run(host="0.0.0.0", debug=False, port=5003, use_reloader=False, threaded=True)

def run_shop():
    shop_app.run(host="0.0.0.0", debug=False, port=5004, use_reloader=False, threaded=True)

if __name__ == "__main__":
    targets = [
        ("login",       run_login),
        ("tables",      run_tables),
        ("tournaments", run_tournaments),
        ("userinfo",    run_userinfo),
        ("shop",        run_shop),
    ]

    threads = []
    for name, target in targets:
        t = threading.Thread(target=target, name=name, daemon=True)
        t.start()
        print(f"[run_all] Started {name} on port {5000 + len(threads)}")
        threads.append(t)

    for t in threads:
        t.join()