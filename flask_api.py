# References:
# https://www.geeksforgeeks.org/python/how-to-add-authentication-to-your-app-with-flask-login/
# https://www.youtube.com/watch?v=3NEzo3CfbPg



import sqlite3
import hashlib
import random
from flask import Flask, render_template, request, url_for, session, redirect, jsonify
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user


LOGIN_PAGE = '/login'
LOGOUT_PAGE = '/logout'
REGISTER_PAGE = '/register'


# TODO: These are placeholders, we can make something more secure later using environment files. 
SERVER_IP = 'localhost'
SERVER_PORT = 5150
app = Flask(__name__)
app.secret_key = 'secret_key'


# Flask needs this stuff for individual user sessions. 
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


# User Class, flask needs this defined for each user.
class User(UserMixin):
  def __init__(self, row):
    self.id = str(row["uid"])
    self.display_name = row["display_name"]


# Talks to the database. 
def db():
  conn = sqlite3.connect("orbit.db")
  conn.row_factory = sqlite3.Row
  return conn


# Load the user for flask to handle the user session. 
@login_manager.user_loader
def load_user(uid, ):
  with db() as conn:
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE uid = ?",
                (uid, ))
    user_id = cur.fetchone()

  if user_id is None: 
    return None
  
  return User(user_id)




# =====================================
# Page Routing
#
# Flask renders and talks to each page 
# here. This can double as an auth system
# and an api. 
# =====================================
@app.route("/")
def index():
  return render_template("index.html")

@app.route("/about")
def about():
    return render_template("about.html")


@app.route(REGISTER_PAGE, methods=["GET", "POST"])
def register():
  email_address = ""
  password = ""
  display_name = ""


  if request.method == "POST":
    email_address = request.form["email"].strip().lower()
    display_name = request.form["username"].strip()
    password = request.form["password"]

    password_hash = hashlib.sha256(password.encode()).hexdigest()

    uid = random.randint(1000000000, 9999999999)

    conn = db()
    try:
      with conn:
        conn.execute(
          """
          INSERT INTO users (uid, display_name, password, email_address)
          VALUES (?, ?, ?, ?)
          """,
          (uid, display_name, password_hash, email_address)
        )
    except sqlite3.IntegrityError:
      return render_template("register.html", error="Email already registered")
    finally: 
      conn.close()


    return redirect(url_for("login"))

  else: 
    return render_template("register.html")
  

@app.route(LOGIN_PAGE, methods=["GET", "POST"])
def login():
  if request.method == "GET":
    return render_template("login.html")
  
  email_address = request.form.get("email", "").strip().lower()
  password = request.form.get("password", "")
  
  password_hash = hashlib.sha256(password.encode()).hexdigest()


  with db() as conn:
    cur = conn.cursor()

    # Query the databse to find if the user exists
    cur.execute(
        """
        SELECT uid, email_address, password, failed_attempts, locked_until, display_name
        FROM users
        WHERE email_address = ?
        """,
        (email_address, )
    )


    # Store the found user
    queried_user = cur.fetchone()
    

    if queried_user is None:
      return render_template("login.html", error="User not found")
    else:
      uid, email_address, queried_password, failed_attempts, locked_until, display_name = queried_user


    if failed_attempts >= 10:
      # TODO: This is temporary to ensure we don't lock outselves out. Remove this when there is a method of resetting an account. 
      cur.execute(
        """
        UPDATE users
        SET failed_attempts = 0
        WHERE uid = ?
        """,
        (uid, )
      )
      return render_template("login.html", error="Too many failed attempts. TEMPORARY: Failed attempts reset to 0.")


    # Check validity of the password
    if queried_password == password_hash:
      login_user(User(queried_user))
      conn.execute(
          """
          UPDATE users
          SET failed_attempts = 0
          WHERE uid = ?
          """,
          (uid, )
      )
      conn.commit()
      return redirect(url_for("index"))

    # Failed Password
    else: 
      conn.execute(
          """
          UPDATE users
          SET failed_attempts = failed_attempts + 1
          WHERE uid = ?
          """,
          (uid,)
          )
      conn.commit()
      return render_template("login.html", error="Invalid password")
    

@app.route("/logout")
@login_required
def logout():
  logout_user()
  return redirect("/login")


# =====================================
# Session API
#
# static/script.js calls these to show "Hello, <name of user>" and a log out button.
# =====================================
@app.route("/api/auth/me")
def auth_me():
  if not current_user.is_authenticated:
    return jsonify({"user": None})
  return jsonify({"user": {"id": current_user.id, "username": current_user.display_name}})


@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
  logout_user()
  return "", 204


# =====================================
# Location API
# =====================================

@app.route('/api/locations', methods=['GET'])
def get_locations():
    with db() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM locations")
        rows = cur.fetchall()
        return jsonify([dict(row) for row in rows])

import json
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone

def geocode_address(address):
    if not address or not address.strip():
        return 33.8704, -117.9242
    try:
        query = urllib.parse.urlencode({"q": address, "format": "json", "limit": 1})
        url = f"https://nominatim.openstreetmap.org/search?{query}"
        req = urllib.request.Request(url, headers={"User-Agent": "OrbitCPSC491App/1.0 (student-project)"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            results = json.loads(resp.read().decode("utf-8"))
            if results:
                return float(results[0]["lat"]), float(results[0]["lon"])
    except Exception as e:
        print(f"[Nominatim] Geocoding fallback triggered for {address}: {e}")
    return 33.8704, -117.9242

@app.route("/api/locations", methods=["POST"])
def add_location():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    category = (data.get("category") or "").strip()
    address = (data.get("address") or "").strip()
    description = (data.get("description") or "").strip()
    if not name or not category:
        return jsonify({"error": "Name and category are required."}), 400
    place_id = str(uuid.uuid4())
    lat, lon = geocode_address(address)
    created_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    submitted_by = None
    try:
        from flask_login import current_user
        if current_user.is_authenticated:
            submitted_by = current_user.get_id()
    except Exception:
        pass
    with db() as conn:
        cur = conn.cursor()
        cur.execute("INSERT INTO locations (id, submitted_by, name, category, address, description, latitude, longitude, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (place_id, submitted_by, name, category, address, description, lat, lon, "active", created_at))
        conn.commit()
    return jsonify({"message": "Location added successfully", "id": place_id, "name": name, "category": category, "address": address, "description": description, "latitude": lat, "longitude": lon}), 201

# Adds the JSON API in backend/api.py (reviews, bookmarks, events, RSVPs) under /api.
from backend.api import api
app.register_blueprint(api)


if __name__ == '__main__':
    app.run(host=SERVER_IP, port=SERVER_PORT, debug=True)