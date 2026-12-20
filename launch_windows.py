import subprocess
import sys
import time
import webbrowser
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent

api = None
dashboard = None


def wait_for_server(url, process, timeout=90):
    for _ in range(timeout):
        if process.poll() is not None:
            raise RuntimeError("Server stopped unexpectedly")

        try:
            with urllib.request.urlopen(url, timeout=1):
                return
        except Exception:
            time.sleep(1)

    raise RuntimeError("Server startup timed out")


try:
    api = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn",
            "api.main:app",
            "--host", "127.0.0.1",
            "--port", "8001"
        ],
        cwd=ROOT
    )

    wait_for_server(
        "http://127.0.0.1:8001/health", api
    )

    dashboard = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit",
            "run", "dashboard/app.py",
            "--server.port", "8501",
            "--server.address", "127.0.0.1",
            "--server.headless", "true"
        ],
        cwd=ROOT
    )

    wait_for_server(
        "http://127.0.0.1:8501/_stcore/health",
        dashboard
    )

    webbrowser.open("http://127.0.0.1:8501")

    print("Application is running.")
    print("Press Ctrl+C to stop.")

    dashboard.wait()

except KeyboardInterrupt:
    pass

finally:
    for process in (dashboard, api):
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
