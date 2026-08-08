import os
from app import app, db

def recreate_db():
    db_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'prodswarm.db')
    
    # Check if DB exists and remove it
    if os.path.exists(db_path):
        os.remove(db_path)
        print(f"Flushed old database: {db_path}")
        
    # Recreate the tables
    with app.app_context():
        db.create_all()
        print("Successfully created a fresh database with the latest schema!")

if __name__ == "__main__":
    recreate_db()
