
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Cài thư viện
subprocess.run(
    [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
    cwd=ROOT, check=True
)

from ekycapp import app, db

# Chỉ seed khi chưa có database
with app.app_context():
    db_file = Path(db.engine.url.database)
    if not db_file.exists():
        subprocess.run(
            [sys.executable, "seed_db.py"],
            cwd=ROOT, check=True
        )

# Chạy server
cert = ROOT / "127.0.0.1.crt"
key = ROOT / "127.0.0.1.key"
ssl = (str(cert), str(key)) if cert.exists() and key.exists() else None

app.run(host="127.0.0.1", port=9000, debug=False, ssl_context=ssl)
