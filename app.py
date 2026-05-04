# WildHorse Application
# Updated: Prometheus-compatible metrics using prometheus_client

import os
import sqlite3
import logging
import time
from datetime import datetime, UTC

from flask import Flask, render_template, request, jsonify, Response
from prometheus_client import Counter, Gauge, generate_latest, CONTENT_TYPE_LATEST

APP_NAME = "wildhorse"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "wildhorse.db")
LOG_DIR = "/var/lib/wildhorse"
LOG_FILE = os.path.join(LOG_DIR, "app.log")
START_TIME = time.time()

# Ensure log directory exists
os.makedirs(LOG_DIR, exist_ok=True)

# Configure logging
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

app = Flask(__name__, template_folder="templates", static_folder="static")

# ----------------------
# Prometheus Metrics
# ----------------------
REQUEST_COUNT = Counter(
    'wildhorse_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint']
)

SUBMISSIONS = Counter(
    'wildhorse_submissions_total',
    'Total submissions received'
)

UPTIME = Gauge(
    'wildhorse_uptime_seconds',
    'Application uptime in seconds'
)

# ----------------------
# Database setup
# ----------------------

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            message TEXT,
            created_at TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ----------------------
# Middleware-like hook
# ----------------------
@app.before_request
def before_request():
    REQUEST_COUNT.labels(method=request.method, endpoint=request.path).inc()

# ----------------------
# Routes
# ----------------------

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/submit", methods=["POST"])
def submit():
    data = request.form
    name = data.get("name")
    message = data.get("message")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO submissions (name, message, created_at) VALUES (?, ?, ?)",
        (name, message, datetime.now(UTC).isoformat())
    )
    conn.commit()
    conn.close()

    SUBMISSIONS.inc()
    logging.info(f"New submission from {name}")

    return render_template("submit.html")

@app.route("/enquiry", methods=["GET", "POST"])
def enquiry():
    if request.method == "POST":
        name = request.form.get("name")

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM submissions WHERE name=?",
            (name,)
        )
        results = cursor.fetchall()   # <-- multiple possible matches

        conn.close()

        if results:
            return render_template("enquiry.html", found=True, users=results)
        else:
            return render_template("enquiry.html", found=False)

    return render_template("enquiry.html", found=None)

@app.route("/metrics")
def metrics():
    # Update uptime dynamically
    UPTIME.set(time.time() - START_TIME)

    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

# ----------------------
# Run server
# ----------------------

if __name__ == "__main__":
    logging.info("Starting WildHorse application")
    app.run(host="0.0.0.0", port=5000)

# ----------------------
# Project Structure (for reference)
# ----------------------
# wildhorse/
# ├── app.py
# ├── wildhorse.db
# ├── templates/
# │   └── index.html
# ├── static/
# │   ├── css/
# │   ├── js/
# │   └── images/

# Notes:
# - Install dependencies: pip install flask prometheus-client
# - /metrics now exposes Prometheus-compatible format
# - Ready to integrate with Prometheus + Grafana
