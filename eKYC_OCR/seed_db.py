
from ekycapp import app, db
from ekycapp.models import User, UserRole

SAMPLE_USERS = [
    {"username": "admin", "full_name": "System Administrator",
     "role": UserRole.ADMIN.value, "can_use_ocr": True},

    {"username": "staff_ocr", "full_name": "OCR Test Staff",
     "role": UserRole.STAFF.value, "can_use_ocr": True},

    {"username": "staff_no_ocr", "full_name": "Staff Without OCR Permission",
     "role": UserRole.STAFF.value, "can_use_ocr": False},
]

with app.app_context():
    db.drop_all()
    db.create_all()

    for data in SAMPLE_USERS:
        existing = db.session.execute(
            db.select(User).filter_by(username=data["username"])
        ).scalar_one_or_none()

        if existing:
            print(f"Da ton tai: {data['username']}")
            continue

        user = User(**data, is_active=True)
        user.set_password("123")
        db.session.add(user)
        print(f"Da them: {user.username}")

    db.session.commit()
    print("Seed data thanh cong!")
