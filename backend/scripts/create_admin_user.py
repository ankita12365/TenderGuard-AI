"""
Create default admin user for TenderGuard AI.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.models.user import User
from app.core.security import hash_password

def main():
    db = SessionLocal()
    try:
        # Check if user already exists
        existing_user = db.query(User).filter(User.email == "admin@tenderguard.gov").first()
        
        if existing_user:
            print(f"✓ User already exists: {existing_user.email}")
            print(f"  Name: {existing_user.name}")
            print(f"  Role: {existing_user.role}")
            print(f"  Active: {existing_user.is_active}")
            return
        
        # Create new admin user
        user = User(
            email="admin@tenderguard.gov",
            name="System Administrator",
            role="admin",
            password_hash=hash_password("demo123"),
            is_active=True,
        )
        
        db.add(user)
        db.commit()
        db.refresh(user)
        
        print(f"✅ Admin user created successfully!")
        print(f"   Email: admin@tenderguard.gov")
        print(f"   Password: demo123")
        print(f"   Role: admin")
        print(f"\n📝 Use these credentials to login at http://localhost:3000")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    main()
