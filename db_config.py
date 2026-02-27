import mysql.connector

def get_db_connection():
    try:
        conn = mysql.connector.connect(
            host="localhost",
            user="root",
            password="root",  # Change this to your MySQL password
            database="billing_db"
        )
        return conn
    except Exception as e:
        print(f"Database error: {e}")
        return None