
import sys
from pathlib import Path
import os
from ekycapp import app

ROOT = Path(__file__).resolve().parent

# Chạy server
use_https = os.getenv('USE_HTTPS', 'false').lower() == 'true'

if use_https:
    cert = ROOT / "127.0.0.1.crt"
    key = ROOT / "127.0.0.1.key"

    if not cert.exists() or not key.exists():
        print("Chưa có chứng chỉ SSL để chạy HTTPS.")
        sys.exit(1)

    ssl = (str(cert), str(key))
else:
    ssl = None

app.run(
    host="0.0.0.0",
    port=9000,
    debug=False,
    ssl_context=ssl
)
