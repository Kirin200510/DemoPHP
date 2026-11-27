from ekycapp import app, db,models

with app.app_context():
    db.create_all()
    print("Created all database tables successfully!")
