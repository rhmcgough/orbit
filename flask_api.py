# References:
# https://www.geeksforgeeks.org/python/how-to-add-authentication-to-your-app-with-flask-login/
# https://www.youtube.com/watch?v=3NEzo3CfbPg
# https://werkzeug.palletsprojects.com/en/stable/utils/#module-werkzeug.security



import os
import sqlite3
import random
from flask import Flask, render_template, request, url_for, session, redirect, jsonify
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash


LOGIN_PAGE = '/login'
LOGOUT_PAGE = '/logout'
REGISTER_PAGE = '/register'


# Failed password lockouts
MAX_FAILED_ATTEMPTS = 10
LOCK_MINUTES = 15


SERVER_IP = 'localhost'
SERVER_PORT = 5150
app = Flask(__name__)

# The secret key signs login sessions. 
# Set ORBIT_SECRET_KEY in .env on any shared or deployed server
app.secret_key = os.environ.get("ORBIT_SECRET_KEY", "development-key-change-this")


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

    password_hash = generate_password_hash(password)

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


  with db() as conn:
    cur = conn.cursor()

    # Query the databse to find if the user exists
    cur.execute(
        """
        SELECT uid, email_address, password, failed_attempts,
               locked_until > datetime('now') AS locked, display_name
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
      uid, email_address, queried_password, failed_attempts, locked, display_name = queried_user


    # Locked accounts unlock by themselves once locked_until has passed.
    if locked:
      return render_template("login.html", error=f"Too many failed attempts. Try again in {LOCK_MINUTES} minutes.")


    # Check validity of the password
    if check_password_hash(queried_password, password):
      login_user(User(queried_user))
      conn.execute(
          """
          UPDATE users
          SET failed_attempts = 0, locked_until = NULL
          WHERE uid = ?
          """,
          (uid, )
      )
      conn.commit()
      return redirect(url_for("index"))

    # Failed passwords, lock the account once the limit is reached.
    elif failed_attempts + 1 >= MAX_FAILED_ATTEMPTS:
      conn.execute(
          """
          UPDATE users
          SET failed_attempts = 0, locked_until = datetime('now', ?)
          WHERE uid = ?
          """,
          (f"+{LOCK_MINUTES} minutes", uid)
          )
      conn.commit()
      return render_template("login.html", error=f"Too many failed login attempts. Try again in {LOCK_MINUTES} minutes.")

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
# static/script.js calls these to show "Hello, <name>" and the log out button.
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


# Adds the JSON API in backend/api.py (locations, reviews, bookmarks, events, RSVPs) under /api.
from backend.api import api
from backend.components.db import init_db
app.register_blueprint(api)


if __name__ == '__main__':
    init_db()
    app.run(host=SERVER_IP, port=SERVER_PORT, debug=True)