import subprocess
import os
protocol= "https" if os.getenv("USE_HTTPS", "false").lower() == "true" else "http"
subprocess.run([
    "locust",
    "-f", "ekycapp/locustfile.py",
    "--host", f"{protocol}://0.0.0.0:7000"
])