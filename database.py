
import sqlite3
from datetime import datetime
import hashlib

def connect_db():
    conn = sqlite3.connect("hospital.db")
    return conn

def create_tables():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS patients (
        patient_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        contact TEXT,
        diagnosis TEXT,
        anonymized_name TEXT,
        anonymized_contact TEXT,
        date_added TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS logs (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        role TEXT,
        action TEXT,
        timestamp TEXT,
        details TEXT
    )
    """)

    users = [
        ("admin", "admin123", "admin"),
        ("Dr. Bob", "doc123", "doctor"),
        ("Alice_recep", "rec123", "receptionist")
    ]

    for username, password, role in users:
        hashed_password = hashlib.sha256(
            password.encode()
        ).hexdigest()

        cursor.execute("""
        INSERT OR IGNORE INTO users
        (username, password, role)
        VALUES (?, ?, ?)
        """, (username, hashed_password, role))

    conn.commit()
    conn.close()

if __name__ == "__main__":
    create_tables()
    print("Database created successfully!")
