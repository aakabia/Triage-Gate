import hashlib
import sqlite3
import subprocess

import yaml
from flask import Flask, request

app = Flask(__name__)

# ISSUE 1: hardcoded secret
app.config["SECRET_KEY"] = "super-secret-key-12345"


def get_db():
    return sqlite3.connect("users.db")


@app.route("/user")
def get_user():
    username = request.args.get("name", "")
    db = get_db()
    # ISSUE 2: SQL injection (query built from user input)
    query = "SELECT * FROM users WHERE name = '" + username + "'"
    rows = db.execute(query).fetchall()
    return {"users": rows}


@app.route("/ping")
def ping():
    host = request.args.get("host", "localhost")
    # ISSUE 3: command injection (shell=True with user input)
    import re, ipaddress
    try:
        ipaddress.ip_address(host)
        valid = True
    except ValueError:
        valid = bool(re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?", host))
    if not valid:
        return {"error": "invalid host"}, 400
    result = subprocess.run(["ping", "-c", "1", "--", host], shell=False, capture_output=True, timeout=10)
    return result.stdout.decode()


@app.route("/config", methods=["POST"])
def load_config():
    # ISSUE 4: unsafe YAML loading
    data = yaml.safe_load(request.data)
    return {"loaded": str(data)}


@app.route("/register", methods=["POST"])
def register():
    password = request.form.get("password", "")
    # ISSUE 5: weak hashing for passwords
    salt = __import__("os").urandom(16)
    hashed = salt.hex() + "$" + hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()
    return {"hash": hashed}


if __name__ == "__main__":
    import os
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1", host="127.0.0.1")
