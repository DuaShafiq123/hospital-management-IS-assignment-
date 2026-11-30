
import streamlit as st
import sqlite3
import hashlib
import pandas as pd
import time
from datetime import datetime


st.set_page_config(
    page_title="Hospital Management System",
    page_icon="🏥",
    layout="wide"
)


if "start_time" not in st.session_state:
    st.session_state.start_time = time.time()

if "user" not in st.session_state:
    st.session_state.user = None


DB_NAME = "hospital.db"


# DATABASE CONNECTION

def connect_db():
    return sqlite3.connect(DB_NAME)


def check_database():
    try:
        conn = connect_db()
        conn.execute("SELECT 1")
        conn.close()
        return True
    except sqlite3.Error:
        return False


# DATABASE SETUP

def prepare_database():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            role TEXT,
            password TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS patients (
            patient_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            contact TEXT,
            diagnosis TEXT,
            date_added TEXT,
            anonymized_name TEXT,
            anonymized_contact TEXT,
            anonymized_diagnosis TEXT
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

    # Add missing columns in an existing database

    cursor.execute("PRAGMA table_info(patients)")
    existing_columns = [
        column[1] for column in cursor.fetchall()
    ]

    required_columns = {
        "name": "TEXT",
        "contact": "TEXT",
        "diagnosis": "TEXT",
        "date_added": "TEXT",
        "anonymized_name": "TEXT",
        "anonymized_contact": "TEXT",
        "anonymized_diagnosis": "TEXT"
    }

    for column, data_type in required_columns.items():

        if column not in existing_columns:

            cursor.execute(
                f"ALTER TABLE patients ADD COLUMN {column} {data_type}"
            )

    cursor.execute("""
        UPDATE patients
        SET date_added = ?
        WHERE date_added IS NULL
    """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),))

    # Create default users only if the users table is empty

    cursor.execute("SELECT COUNT(*) FROM users")
    user_count = cursor.fetchone()[0]

    if user_count == 0:

        default_users = [
            ("admin", "Admin", "admin123"),
            ("Alice_recep", "Receptionist", "rec123"),
            ("Dr. Bob", "Doctor", "doc123")
        ]

        for username, role, password in default_users:

            hashed_password = hashlib.sha256(
                password.encode()
            ).hexdigest()

            cursor.execute("""
                INSERT INTO users (username, role, password)
                VALUES (?, ?, ?)
            """, (username, role, hashed_password))

    conn.commit()
    conn.close()


# AUTHENTICATION

def authenticate_user(username, password):

    conn = connect_db()
    cursor = conn.cursor()

    hashed_password = hashlib.sha256(
        password.encode()
    ).hexdigest()

    cursor.execute("""
        SELECT user_id, username, role
        FROM users
        WHERE username = ? AND password = ?
    """, (username, hashed_password))

    user = cursor.fetchone()
    conn.close()

    return user


# AUDIT LOGGING

def log_action(action, details=""):

    user = st.session_state.user

    if user is None:
        return

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO logs
        (user_id, role, action, timestamp, details)
        VALUES (?, ?, ?, ?, ?)
    """, (
        user[0],
        user[2],
        action,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        details
    ))

    conn.commit()
    conn.close()


# ADD PATIENT

def add_patient(name, contact, diagnosis):

    conn = connect_db()
    cursor = conn.cursor()

    date_added = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    cursor.execute("""
        INSERT INTO patients
        (name, contact, diagnosis, date_added)
        VALUES (?, ?, ?, ?)
    """, (name, contact, diagnosis, date_added))

    patient_id = cursor.lastrowid

    conn.commit()
    conn.close()

    log_action(
        "Patient Added",
        f"Patient ID: {patient_id}"
    )


# UPDATE PATIENT

def update_patient(patient_id, name, contact, diagnosis):

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE patients
        SET name = ?, contact = ?, diagnosis = ?
        WHERE patient_id = ?
    """, (name, contact, diagnosis, patient_id))

    updated = cursor.rowcount

    conn.commit()
    conn.close()

    if updated > 0:

        log_action(
            "Patient Updated",
            f"Patient ID: {patient_id}"
        )

        return True

    return False


# ANONYMIZATION

def anonymize_data():

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("SELECT patient_id, contact FROM patients")

    patients = cursor.fetchall()

    for patient in patients:

        patient_id = patient[0]
        contact = patient[1] or ""

        last_four = "".join(
            character for character in contact
            if character.isdigit()
        )[-4:]

        if last_four:
            masked_contact = "XXX-XXX-" + last_four
        else:
            masked_contact = "XXX-XXX-XXXX"

        anonymized_name = f"ANON_{1000 + patient_id}"

        cursor.execute("""
            UPDATE patients
            SET anonymized_name = ?,
                anonymized_contact = ?,
                anonymized_diagnosis = ?
            WHERE patient_id = ?
        """, (
            anonymized_name,
            masked_contact,
            "HIDDEN",
            patient_id
        ))

    conn.commit()
    conn.close()

    log_action(
        "Data Anonymized",
        "Patient records anonymized"
    )


# GET PATIENT RECORDS

def get_patients():

    conn = connect_db()

    df = pd.read_sql_query(
        "SELECT * FROM patients",
        conn
    )

    conn.close()

    return df


# GET AUDIT LOGS

def get_logs():

    conn = connect_db()

    df = pd.read_sql_query(
        "SELECT * FROM logs ORDER BY log_id DESC",
        conn
    )

    conn.close()

    return df


# LIVE SYSTEM STATUS

@st.fragment(run_every=1)
def show_system_status():

    col1, col2 = st.columns(2)

    with col1:

        if check_database():
            st.success("Database: Connected")
        else:
            st.error("Database: Disconnected")

    with col2:

        uptime = int(
            time.time() - st.session_state.start_time
        )

        hours = uptime // 3600
        minutes = (uptime % 3600) // 60
        seconds = uptime % 60

        st.info(
            f"System Uptime: {hours:02d}h "
            f"{minutes:02d}m {seconds:02d}s"
        )


# START APPLICATION

prepare_database()

st.title("🏥 Hospital Management System")

show_system_status()

st.divider()


# LOGIN PAGE

if st.session_state.user is None:

    st.subheader("User Login")

    with st.form("login_form"):

        username = st.text_input("Username")

        password = st.text_input(
            "Password",
            type="password"
        )

        login_button = st.form_submit_button("Login")

    if login_button:

        user = authenticate_user(username, password)

        if user:

            st.session_state.user = user

            log_action("Login", "User logged in")

            st.success("Login Successful!")

            st.rerun()

        else:

            st.error("Invalid Username or Password")


# DASHBOARD

else:

    user = st.session_state.user

    user_id = user[0]
    username = user[1]
    role = user[2].lower()

    st.sidebar.title("User Dashboard")

    st.sidebar.write(f"Username: {username}")
    st.sidebar.write(f"Role: {role.capitalize()}")

    if st.sidebar.button("Logout"):

        log_action("Logout", "User logged out")

        st.session_state.user = None

        st.rerun()

    st.subheader(
        f"Welcome, {username}!"
    )


    # ADMIN DASHBOARD

    if role == "admin":

        st.header("Admin Dashboard")

        st.subheader("Patient Management")

        st.write("Original Patient Records")

        patients = get_patients()

        if not patients.empty:

            original_columns = [
                "patient_id",
                "name",
                "contact",
                "diagnosis",
                "date_added"
            ]

            st.dataframe(
                patients[original_columns],
                use_container_width=True
            )

        else:

            st.info("No patient records available.")

        st.divider()

        st.subheader("Anonymized Patient Records")

        if not patients.empty:

            anonymized_columns = [
                "patient_id",
                "anonymized_name",
                "anonymized_contact",
                "anonymized_diagnosis"
            ]

            st.dataframe(
                patients[anonymized_columns],
                use_container_width=True
            )

        else:

            st.info("No anonymized records available.")

        st.divider()

        if st.button("Anonymize Patient Data"):

            anonymize_data()

            st.success("Patient data anonymized successfully!")

            st.rerun()

        st.divider()

        # ADMIN ADD PATIENT

        st.subheader("Add New Patient")

        with st.form("admin_add_patient"):

            name = st.text_input("Patient Name")
            contact = st.text_input("Contact Number")
            diagnosis = st.text_input("Diagnosis")

            add_button = st.form_submit_button(
                "Add Patient"
            )

        if add_button:

            if name and contact and diagnosis:

                add_patient(name, contact, diagnosis)

                st.success("Patient added successfully!")

                st.rerun()

            else:

                st.error("Please fill all fields.")

        st.divider()

        # AUDIT LOG

        st.subheader("Integrity Audit Log")

        logs = get_logs()

        if not logs.empty:

            st.dataframe(
                logs,
                use_container_width=True
            )

        else:

            st.info("No activity logs available.")

        st.divider()

        # CSV BACKUP

        st.subheader("Patient Records Backup")

        if st.button("Prepare CSV Backup"):

            patients = get_patients()

            csv_data = patients.to_csv(
                index=False
            ).encode("utf-8")

            log_action(
                "CSV Backup",
                "Patient records backup prepared"
            )

            st.download_button(
                label="Download Patient Records CSV",
                data=csv_data,
                file_name="patient_records_backup.csv",
                mime="text/csv"
            )

        st.divider()

        # ADMIN UPDATE PATIENT

        st.subheader("Update Patient Record")

        with st.form("admin_update_patient"):

            patient_id = st.number_input(
                "Patient ID",
                min_value=1,
                step=1
            )

            new_name = st.text_input("Updated Patient Name")
            new_contact = st.text_input("Updated Contact")
            new_diagnosis = st.text_input("Updated Diagnosis")

            update_button = st.form_submit_button(
                "Update Patient"
            )

        if update_button:

            if new_name and new_contact and new_diagnosis:

                result = update_patient(
                    int(patient_id),
                    new_name,
                    new_contact,
                    new_diagnosis
                )

                if result:

                    st.success("Patient updated successfully!")

                    st.rerun()

                else:

                    st.error("Patient ID not found.")

            else:

                st.error("Please fill all fields.")


    # DOCTOR DASHBOARD

    elif role == "doctor":

        st.header("Doctor Dashboard")

        st.subheader("Anonymized Patient Records")

        patients = get_patients()

        if not patients.empty:

            doctor_columns = [
                "patient_id",
                "anonymized_name",
                "anonymized_contact",
                "anonymized_diagnosis",
                "date_added"
            ]

            st.dataframe(
                patients[doctor_columns],
                use_container_width=True
            )

            log_action(
                "Doctor Viewed Records",
                "Anonymized patient records accessed"
            )

        else:

            st.info("No patient records available.")


    # RECEPTIONIST DASHBOARD

    elif role == "receptionist":

        st.header("Receptionist Dashboard")

        st.write(
            "You can add and update patient records. "
            "You cannot view patient records."
        )

        st.divider()

        st.subheader("Add New Patient")

        with st.form("receptionist_add_patient"):

            name = st.text_input("Patient Name")
            contact = st.text_input("Contact Number")
            diagnosis = st.text_input("Diagnosis")

            add_button = st.form_submit_button(
                "Add Patient"
            )

        if add_button:

            if name and contact and diagnosis:

                add_patient(name, contact, diagnosis)

                st.success("Patient added successfully!")

                st.rerun()

            else:

                st.error("Please fill all fields.")

        st.divider()

        st.subheader("Update Patient Record")

        with st.form("receptionist_update_patient"):

            patient_id = st.number_input(
                "Patient ID",
                min_value=1,
                step=1
            )

            new_name = st.text_input("Updated Patient Name")
            new_contact = st.text_input("Updated Contact")
            new_diagnosis = st.text_input("Updated Diagnosis")

            update_button = st.form_submit_button(
                "Update Patient"
            )

        if update_button:

            if new_name and new_contact and new_diagnosis:

                result = update_patient(
                    int(patient_id),
                    new_name,
                    new_contact,
                    new_diagnosis
                )

                if result:

                    st.success("Patient updated successfully!")

                    st.rerun()

                else:

                    st.error("Patient ID not found.")

            else:

                st.error("Please fill all fields.")

    else:

        st.error("Unknown user role.")
