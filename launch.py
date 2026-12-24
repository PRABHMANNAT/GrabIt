import socket
import sys
import threading
import time
import webbrowser
from urllib.request import ProxyHandler, build_opener

import uvicorn

from backend.core import HOST

url = "http://" + HOST


def ready():
    try:
        with build_opener(ProxyHandler({})).open(
            url + "/api/settings", timeout=2
        ) as res:
            return res.headers.get("X-Local-App") == "link-fetcher"
    except OSError:
        return False


def show():
    for _ in range(90):
        if ready():
            webbrowser.open(url)
            return
        time.sleep(0.3)


if __name__ == "__main__":
    host, port = HOST.split(":")
    if ready():
        webbrowser.open(url)
        sys.exit(0)
    with socket.socket() as test:
        try:
            test.bind((host, int(port)))
        except OSError:
            sys.exit(
                f"{HOST} is already occupied. No other application has been changed."
            )
    threading.Thread(target=show, daemon=True).start()
    uvicorn.run(
        "backend.main:app",
        host=host,
        port=int(port),
        access_log=False,
        proxy_headers=False,
        timeout_graceful_shutdown=3,
    )
