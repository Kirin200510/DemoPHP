import sys
from pathlib import Path
import os
from gunicorn.app.base import BaseApplication

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)

from ekycapp import app

class GunicornApplication(BaseApplication):
    def __init__(self, application, options=None):
        self.application = application
        self.options = options or {}
        super().__init__()

    def load_config(self):
        for key, value in self.options.items():
            if key in self.cfg.settings and value is not None:
                self.cfg.set(key, value)

    def load(self):
        return self.application


if __name__ == "__main__":
    use_https = os.getenv("USE_HTTPS", "false").lower() == "true"

    options = {
        "bind": "0.0.0.0:7000",
        "workers": 1,
        "threads":8,
        "timeout": 60,
        "accesslog": "-",
        "errorlog": "-",
    }

    if use_https:
        cert = ROOT / "127.0.0.1.crt"
        key = ROOT / "127.0.0.1.key"

        if not cert.is_file() or not key.is_file():
            print("Thiếu chứng chỉ SSL để chạy HTTPS.")
            sys.exit(1)

        options["certfile"] = str(cert)
        options["keyfile"] = str(key)

    GunicornApplication(app, options).run()
import subprocess
from server_config import PORT, USE_HTTPS

protocol = "https" if USE_HTTPS else "http"

subprocess.run([
    "locust",
    "-f", "locustfile.py",
    "--host", f"{protocol}://0.0.0.0:7000"
])