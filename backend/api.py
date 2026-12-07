# api.py
#
# References:
# Flask JSON Formatting: https://flask.palletsprojects.com/en/2.3.x/api/#flask.json.jsonify
# SQLite3 Python Integration: https://docs.python.org/3/library/sqlite3.html
# Flask-CORS documentation: https://flask-cors.readthedocs.io/en/latest/
# Flask Blueprints: https://www.geeksforgeeks.org/python/flask-blueprints/

import json
import sqlite3
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from functools import wraps
from flask import Blueprint, jsonify, request
from flask_login import current_user
from backend.components.db import get_connection as db


# Flask uses "blueprints" which is a way to make modular and reusable components. 
# this helps with code organization and portability. See more above. 
api = Blueprint("api", __name__, url_prefix="/api")


# =====================================
# Helper Functions
# =====================================
def error(message, status):
    return jsonify({"error": message}), status


# @login_required redirects to the login page
# This returns a JSON 401 instead
def login_required_json(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return error("Login required", 401)
        return view(*args, **kwargs)
    return wrapper


# The request body as a dict, or {} if it is missing or is not a JSON object.
def get_json_object():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def location_exists(conn, location_id):
    row = conn.execute("SELECT 1 FROM locations WHERE id = ? AND status = 'active'",
                       (location_id,)).fetchone()
    return row is not None


# Looks up a row by id and checks it belongs to the current user.
# `table` and `owner_column` always come from the code below
# Returns (row, None) on success, or (None, error response) if it is missing or doesn't belong to the user
def get_owned(conn, table, owner_column, row_id):
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
    if row is None:
        return None, error("Not found", 404)
    if row[owner_column] != current_user.id:
        return None, error("Not allowed", 403)
    return row, None


# Accepts an ISO 8601 date-time format without a time zone, ex. 2026-6-20T18:30
# Returns it as "YYYY-MM-DD HH:MM" or None if it isn't valid.
def parse_time(value):
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is not None:
        return None
    return parsed.isoformat(sep=" ", timespec="minutes")


def valid_rating(value):
    return type(value) is int and 1 <= value <= 5


# =====================================
# Locations
# =====================================
LOCATION_SELECT = """
    SELECT locations.*,
           (SELECT AVG(rating) FROM reviews WHERE location_id = locations.id) AS average_rating,
           (SELECT COUNT(*) FROM reviews WHERE location_id = locations.id) AS review_count
    FROM locations
"""

# Optional fields a user can set when creating a location.
OPTIONAL_FIELDS = ("address", "description", "hours", "price_level", "accessibility", "tips")

# 200m currently (0.002)
DUPLICATE_RADIUS_DEGREES = 0.002


# Converts a locations row to a dict, turning the JSON tag columns into lists.
def location_to_dict(row):
    location = dict(row)
    location["hobby_tags"] = json.loads(location["hobby_tags"] or "[]")
    location["atmosphere_tags"] = json.loads(location["atmosphere_tags"] or "[]")
    return location


# Optional query parameters.
# category, hobby, and south/west/north/east (all four together).
@api.route("/locations", methods=["GET"])
def get_locations():
    where = ["locations.status = 'active'"]
    params = []

    category = request.args.get("category")
    if category:
        where.append("locations.category = ?")
        params.append(category)

    hobby = request.args.get("hobby")
    if hobby:
        where.append("EXISTS (SELECT 1 FROM json_each(locations.hobby_tags) WHERE value = ?)")
        params.append(hobby)

    bounds = [request.args.get(k) for k in ("south", "west", "north", "east")]
    if any(bounds):
        try:
            south, west, north, east = (float(b) for b in bounds)
        except (TypeError, ValueError):
            return error("south, west, north and east must all be numbers", 400)
        where.append("locations.latitude BETWEEN ? AND ? AND locations.longitude BETWEEN ? AND ?")
        params += [south, north, west, east]

    with db() as conn:
        rows = conn.execute(LOCATION_SELECT + " WHERE " + " AND ".join(where), params).fetchall()
    return jsonify([location_to_dict(row) for row in rows])


@api.route("/locations/<location_id>", methods=["GET"])
def get_location(location_id):
    with db() as conn:
        row = conn.execute(LOCATION_SELECT + " WHERE locations.id = ? AND locations.status = 'active'",
                           (location_id,)).fetchone()
    if row is None:
        return error("Location not found", 404)
    return jsonify(location_to_dict(row))


# Turns an address into (latitude, longitude) using OpenStreetMap
# Returns None if the address can't be found or the service is unreachable
def geocode_address(address):
    query = urllib.parse.urlencode({"q": address, "format": "json", "limit": 1})
    req = urllib.request.Request(f"https://nominatim.openstreetmap.org/search?{query}",
                                 headers={"User-Agent": "OrbitCPSC491App/1.0 (student-project)"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            results = json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    if not results:
        return None
    return float(results[0]["lat"]), float(results[0]["lon"])


# Send latitude and longitude or an address to look them up from.
@api.route("/locations", methods=["POST"])
@login_required_json
def add_location():
    data = get_json_object()
    name = data.get("name").strip() if isinstance(data.get("name"), str) else ""
    category = data.get("category")
    if not name or not category:
        return error("Name and category are required", 400)

    if data.get("latitude") not in (None, "") and data.get("longitude") not in (None, ""):
        try:
            latitude = float(data["latitude"])
            longitude = float(data["longitude"])
        except (TypeError, ValueError):
            return error("latitude and longitude must be numbers", 400)
    elif data.get("address"):
        coordinates = geocode_address(data["address"])
        if coordinates is None:
            return error("We couldn't find that address. Check it and try again.", 400)
        latitude, longitude = coordinates
    else:
        return error("Send an address, or latitude and longitude", 400)

    # Same name within about 200 m counts will be considered the same place.
    with db() as conn:
        existing = conn.execute(
            """
            SELECT id FROM locations
            WHERE status = 'active' AND lower(name) = lower(?)
              AND abs(latitude - ?) < ? AND abs(longitude - ?) < ?
            """,
            (name, latitude, DUPLICATE_RADIUS_DEGREES, longitude, DUPLICATE_RADIUS_DEGREES)).fetchone()
    if existing:
        return jsonify({"error": "This place is already on Orbit", "existing_id": existing["id"]}), 409

    location_id = str(uuid.uuid4())
    columns = ["id", "submitted_by", "name", "category", "latitude", "longitude",
               "hobby_tags", "atmosphere_tags"]
    values = [location_id, current_user.id, name, category, latitude, longitude,
              json.dumps(data.get("hobby_tags", [])), json.dumps(data.get("atmosphere_tags", []))]
    for field in OPTIONAL_FIELDS:
        if field in data:
            columns.append(field)
            values.append(data[field])

    try:
        with db() as conn:
            conn.execute(
                f"INSERT INTO locations ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
                values)
    except sqlite3.IntegrityError:
        return error("Invalid field value", 400)
    return jsonify({"id": location_id}), 201


# =====================================
# Reviews (one per user per location)
# =====================================
@api.route("/locations/<location_id>/reviews", methods=["GET"])
def get_reviews(location_id):
    with db() as conn:
        if not location_exists(conn, location_id):
            return error("Location not found", 404)
        rows = conn.execute(
            """
            SELECT reviews.id, reviews.location_id, reviews.user_id, users.display_name,
                   reviews.rating, reviews.body, reviews.created_at
            FROM reviews JOIN users ON users.uid = reviews.user_id
            WHERE reviews.location_id = ?
            ORDER BY reviews.created_at DESC
            """,
            (location_id,)).fetchall()
    return jsonify([dict(row) for row in rows])


@api.route("/locations/<location_id>/reviews", methods=["POST"])
@login_required_json
def add_review(location_id):
    data = get_json_object()
    rating = data.get("rating")
    body = data.get("body")
    if not valid_rating(rating):
        return error("rating must be a whole number from 1 to 5", 400)
    if body is not None and not isinstance(body, str):
        return error("body must be text", 400)

    review_id = str(uuid.uuid4())
    with db() as conn:
        if not location_exists(conn, location_id):
            return error("Location not found", 404)
        try:
            conn.execute(
                "INSERT INTO reviews (id, location_id, user_id, rating, body) VALUES (?, ?, ?, ?, ?)",
                (review_id, location_id, current_user.id, rating, body))
        except sqlite3.IntegrityError:
            return error("You have already reviewed this location", 409)
    return jsonify({"id": review_id}), 201


# update_review
# Send rating, body, or both.
@api.route("/reviews/<review_id>", methods=["PATCH"])
@login_required_json
def update_review(review_id):
    data = get_json_object()
    updates = {}

    if "rating" in data:
        if not valid_rating(data["rating"]):
            return error("rating must be a whole number from 1 to 5", 400)
        updates["rating"] = data["rating"]
    
    if "body" in data:
        if data["body"] is not None and not isinstance(data["body"], str):
            return error("body must be text", 400)
        updates["body"] = data["body"]
    
    if not updates:
        return error("Send rating and/or body", 400)

    with db() as conn:
        _, problem = get_owned(conn, "reviews", "user_id", review_id)
        if problem:
            return problem
        conn.execute("UPDATE reviews SET " + ", ".join(f"{column} = ?" for column in updates) + " WHERE id = ?",
                     [*updates.values(), review_id])
    
    return jsonify({"id": review_id})


@api.route("/reviews/<review_id>", methods=["DELETE"])
@login_required_json
def delete_review(review_id):
    with db() as conn:
        _, problem = get_owned(conn, "reviews", "user_id", review_id)
        if problem:
            return problem
        
        conn.execute("DELETE FROM reviews WHERE id = ?", (review_id,))
    
    return "", 204


# =====================================
# Bookmarks
# =====================================

# The logged in user's bookmarked locations, stored newest first.
@api.route("/bookmarks", methods=["GET"])
@login_required_json
def get_bookmarks():
    with db() as conn:
        rows = conn.execute(
            LOCATION_SELECT + """
            JOIN bookmarks ON bookmarks.location_id = locations.id
            WHERE bookmarks.user_id = ? AND locations.status = 'active'
            ORDER BY bookmarks.created_at DESC
            """,
            (current_user.id,)).fetchall()
    
    return jsonify([location_to_dict(row) for row in rows])


# Repeatable, bookmarking multiple times doesn't do anything harmful. 
@api.route("/locations/<location_id>/bookmark", methods=["PUT"])
@login_required_json
def add_bookmark(location_id):
    with db() as conn:
        if not location_exists(conn, location_id):
            return error("Location not found", 404)
        
        conn.execute("INSERT OR IGNORE INTO bookmarks (user_id, location_id) VALUES (?, ?)",
                     (current_user.id, location_id))
    
    return "", 204


@api.route("/locations/<location_id>/bookmark", methods=["DELETE"])
@login_required_json
def remove_bookmark(location_id):
    with db() as conn:
        conn.execute("DELETE FROM bookmarks WHERE user_id = ? AND location_id = ?",
                     (current_user.id, location_id))
    return "", 204


# =====================================
# Events and RSVPs
# =====================================

# The first ? is the viewer's user id, 
EVENT_SELECT = """
    SELECT events.*, users.display_name AS host_name,
           (SELECT COUNT(*) FROM rsvps WHERE event_id = events.id) AS going_count,
           EXISTS (SELECT 1 FROM rsvps WHERE event_id = events.id AND user_id = ?) AS going
    FROM events JOIN users ON users.uid = events.host_id
"""


def event_to_dict(row):
    event = dict(row)
    event["going"] = bool(event["going"])
    return event


# Optional query parameters: location_id, and after (only events starting at or after that time).
@api.route("/events", methods=["GET"])
def get_events():
    where = []
    params = [current_user.get_id()]

    location_id = request.args.get("location_id")
    if location_id:
        where.append("events.location_id = ?")
        params.append(location_id)

    after = request.args.get("after")
    if after:
        after = parse_time(after)
        if after is None:
            return error("after must use an ISO 8601 date-time format without a time zone, ex. 2026-6-20T18:30", 400)
        
        where.append("events.start_time >= ?")
        params.append(after)

    sql = EVENT_SELECT + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY events.start_time"
    with db() as conn:
        rows = conn.execute(sql, params).fetchall()
    return jsonify([event_to_dict(row) for row in rows])


@api.route("/events/<event_id>", methods=["GET"])
def get_event(event_id):
    with db() as conn:
        row = conn.execute(EVENT_SELECT + " WHERE events.id = ?",
                           (current_user.get_id(), event_id)).fetchone()
   
    if row is None:
        return error("Event not found", 404)
    
    return jsonify(event_to_dict(row))


@api.route("/events", methods=["POST"])
@login_required_json
def add_event():
    data = get_json_object()
    location_id = data.get("location_id")
    title = data.get("title")
    description = data.get("description")

    if not isinstance(location_id, str):
        return error("location_id is required", 400)
    
    if not isinstance(title, str) or not title.strip():
        return error("title is required", 400)
    
    if description is not None and not isinstance(description, str):
        return error("description must be text", 400)

    start_time = parse_time(data.get("start_time"))
    if start_time is None:
        return error("start_time must use an ISO 8601 date-time format without a time zone, ex. 2026-6-20T18:30", 400)

    if start_time < datetime.now().isoformat(sep=" ", timespec="minutes"):
        return error("start_time can't be in the past", 400)
    
    end_time = None
    if data.get("end_time") is not None:
        end_time = parse_time(data["end_time"])
        if end_time is None or end_time <= start_time:
            return error("end_time must be a date-time after start_time", 400)

    event_id = str(uuid.uuid4())
    with db() as conn:
        if not location_exists(conn, location_id):
            return error("Location not found", 404)
        conn.execute(
            """
            INSERT INTO events (id, location_id, host_id, title, description, start_time, end_time)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (event_id, location_id, current_user.id, title.strip(), description, start_time, end_time))
    
    return jsonify({"id": event_id}), 201


# Only host should be able to delete an event. 
@api.route("/events/<event_id>", methods=["DELETE"])
@login_required_json
def delete_event(event_id):
    with db() as conn:
        _, problem = get_owned(conn, "events", "host_id", event_id)

        # If not owner
        if problem:
            return problem
        
        conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
    
    return "", 204


@api.route("/events/<event_id>/rsvp", methods=["PUT"])
@login_required_json
def add_rsvp(event_id):
    with db() as conn:
        if conn.execute("SELECT 1 FROM events WHERE id = ?", (event_id,)).fetchone() is None:
            return error("Event not found", 404)
        conn.execute("INSERT OR IGNORE INTO rsvps (event_id, user_id) VALUES (?, ?)",
                     (event_id, current_user.id))
   
    return "", 204


@api.route("/events/<event_id>/rsvp", methods=["DELETE"])
@login_required_json
def remove_rsvp(event_id):
    with db() as conn:
        conn.execute("DELETE FROM rsvps WHERE event_id = ? AND user_id = ?",
                     (event_id, current_user.id))
  
    return "", 204


# =====================================
# Reports (one per user per item)
# =====================================
REPORT_TABLES = {"location": "locations", "review": "reviews", "event": "events"}

# Flags a location, review or event
@api.route("/reports", methods=["POST"])
@login_required_json
def add_report():
    data = get_json_object()
    target_type = data.get("target_type")
    target_id = data.get("target_id")
    reason = data.get("reason")

    if target_type not in REPORT_TABLES:
        return error("target_type must be location, review or event", 400)

    if not isinstance(target_id, str):
        return error("target_id is required", 400)

    if not isinstance(reason, str) or not reason.strip():
        return error("reason is required", 400)

    with db() as conn:
        if conn.execute(f"SELECT 1 FROM {REPORT_TABLES[target_type]} WHERE id = ?",
                        (target_id,)).fetchone() is None:
            return error("Not found", 404)
        try:
            conn.execute(
                "INSERT INTO reports (id, reporter_id, target_type, target_id, reason) VALUES (?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), current_user.id, target_type, target_id, reason.strip()))
        except sqlite3.IntegrityError:
            return error("You have already reported this", 409)

    return "", 201


# =====================================
# Profile
# =====================================
@api.route("/users/me", methods=["GET"])
@login_required_json
def get_profile():
    with db() as conn:
        row = conn.execute(
            "SELECT uid, display_name, email_address, bio, interests, created_at FROM users WHERE uid = ?",
            (current_user.id,)).fetchone()

    profile = dict(row)
    profile["interests"] = json.loads(profile["interests"] or "[]")
    return jsonify(profile)


# Send bio or interests (a list of strings)
@api.route("/users/me", methods=["PATCH"])
@login_required_json
def update_profile():
    data = get_json_object()
    updates = {}

    if "bio" in data:
        if data["bio"] is not None and not isinstance(data["bio"], str):
            return error("bio must be text", 400)
        updates["bio"] = data["bio"]

    if "interests" in data:
        interests = data["interests"]
        if not isinstance(interests, list) or not all(isinstance(i, str) for i in interests):
            return error("interests must be a list of text", 400)
        updates["interests"] = json.dumps(interests)

    if not updates:
        return error("Send bio and/or interests", 400)

    with db() as conn:
        conn.execute("UPDATE users SET " + ", ".join(f"{column} = ?" for column in updates) + " WHERE uid = ?",
                     [*updates.values(), current_user.id])

    return get_profile()