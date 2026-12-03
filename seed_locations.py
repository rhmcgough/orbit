import sqlite3
import uuid
from backend.components.db import init_db

SAMPLE_PLACES = [
    (str(uuid.uuid4()), "Hillcrest Park", "A local park for walking, photography, and community meetups.", "Outdoors", "1200 N Harbor Blvd, Fullerton, CA 92832", 33.8845, -117.9261, "6:00 AM - 10:00 PM", 1, "active"),
    (str(uuid.uuid4()), "Half Off Books", "Independent bookstore with book clubs, readings, and quiet study corners.", "Books", "141 W Wilshire Ave, Fullerton, CA 92832", 33.8712, -117.9268, "10:00 AM - 7:00 PM", 2, "active"),
    (str(uuid.uuid4()), "Fullerton Community Center", "Community hub offering hobby workshops, clubs, and local events.", "Community", "340 W Commonwealth Ave, Fullerton, CA 92832", 33.8701, -117.9304, "8:00 AM - 9:00 PM", 1, "active"),
    (str(uuid.uuid4()), "Night Owl Coffee", "Late-night coffeehouse with live acoustic sets and board game tables.", "Coffee", "200 N Harbor Blvd, Fullerton, CA 92832", 33.8719, -117.9244, "7:00 AM - 12:00 AM", 2, "active"),
    (str(uuid.uuid4()), "Laguna Lake Park", "Scenic lakeside trails ideal for running groups, sketching, and birdwatching.", "Outdoors", "3120 Lakeview Dr, Fullerton, CA 92835", 33.9022, -117.9298, "6:00 AM - 8:00 PM", 1, "active"),
    (str(uuid.uuid4()), "Fullerton Public Library", "Quiet study rooms, free community classes, and local maker workshops.", "Community", "353 W Commonwealth Ave, Fullerton, CA 92832", 33.8708, -117.9312, "10:00 AM - 8:00 PM", 1, "active"),
]

def seed():
    init_db()
    conn = sqlite3.connect("orbit.db")
    try:
        count = conn.execute("SELECT COUNT(*) FROM locations").fetchone()[0]
        if count > 0:
            print(f"[seed_locations.py] Skipping seed: {count} locations already exist.")
            return
        conn.executemany("INSERT INTO locations (id, name, description, category, address, latitude, longitude, hours, price_level, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", SAMPLE_PLACES)
        conn.commit()
        print(f"[seed_locations.py] Inserted {len(SAMPLE_PLACES)} locations into orbit.db.")
    finally:
        conn.close()

if __name__ == "__main__":
    seed()
