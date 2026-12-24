"""Public-address-only forward proxy shared by HTTP clients and extractors."""

import ipaddress
import select
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, urlunsplit

import requests


def domain(url):
    return (urlsplit(url).hostname or "").lower().rstrip(".")


def belongs(host, site):
    return host == site or host.endswith("." + site)


def resolve(host, port):
    if (
        not host
        or host.endswith((".local", ".localhost"))
        or host == "localhost"
        or "%" in host
    ):
        raise ValueError("Blocked local address")
    ips = [
        ipaddress.ip_address(a[4][0])
        for a in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    ]
    for ip in ips:
        if (
            not ip.is_global
            or ip.is_multicast
            or ip.is_reserved
            or (
                ip.version == 6
                and (
                    ip.ipv4_mapped
                    or ip.sixtofour
                    or ip.teredo
                    or ip in ipaddress.ip_network("64:ff9b::/96")
                )
            )
        ):
            raise ValueError("Blocked private address")
    return str(min(ips, key=lambda i: i.version))


def check(url, lookup=True, *, browser_script=False):
    from .safety import safe_url

    if re_bad(url):
        raise ValueError("Invalid URL")
    u = urlsplit(url)
    host = domain(url)
    if (
        u.scheme not in ("https", "http")
        or not host
        or u.username is not None
        or u.port not in (None, 80, 443)
    ):
        raise ValueError("Invalid URL")
    if any(
        belongs(host, x)
        for x in (
            "netflix.com",
            "primevideo.com",
            "spotify.com",
            "disneyplus.com",
            "hulu.com",
            "max.com",
            "music.apple.com",
            "tv.apple.com",
            "peacocktv.com",
        )
    ) or ("amazon." in host and "/video" in u.path):
        raise ValueError("DRM protected, not supported")
    if not browser_script:
        safe_url(url)
    if lookup:
        resolve(host, u.port or 443)
    return url


def re_bad(url):
    return "\\" in url or any(ord(c) < 33 or ord(c) == 127 for c in url)


class Relay(BaseHTTPRequestHandler):
    rbufsize = 0
    timeout = 30

    def log_message(self, *args):
        pass

    def forward(self):
        tunnel = self.command == "CONNECT"
        try:
            url = check("https://" + self.path if tunnel else self.path, False)
            parsed = urlsplit(url)
            port = parsed.port or (443 if tunnel else 80)
            ip = resolve(domain(url), port)
            upstream = socket.create_connection((ip, port), timeout=15)
        except (ValueError, OSError) as exc:
            self.send_error(
                403 if isinstance(exc, ValueError) else 502, "Destination unavailable"
            )
            return
        with upstream:
            try:
                if tunnel:
                    self.send_response_only(200, "Connection established")
                    self.end_headers()
                else:
                    path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
                    headers = "".join(
                        f"{k}: {v}\r\n"
                        for k, v in self.headers.items()
                        if k.lower()
                        not in (
                            "proxy-connection",
                            "proxy-authorization",
                            "connection",
                            "host",
                        )
                    )
                    upstream.sendall(
                        f"{self.command} {path} HTTP/1.1\r\nHost: {parsed.netloc}\r\n{headers}Connection: close\r\n\r\n".encode(
                            "latin1"
                        )
                    )
                while True:
                    ready = select.select([self.connection, upstream], [], [], 90)[0]
                    if not ready:
                        break
                    for sock in ready:
                        chunk = sock.recv(256 * 1024)
                        if not chunk:
                            return
                        (
                            upstream if sock == self.connection else self.connection
                        ).sendall(chunk)
            except OSError:
                pass

    do_CONNECT = do_GET = do_HEAD = do_POST = do_OPTIONS = forward


_proxy = None
_lock = threading.Lock()


def proxy():
    global _proxy
    with _lock:
        if not _proxy:
            server = ThreadingHTTPServer(("127.0.0.1", 0), Relay)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            _proxy = f"http://127.0.0.1:{server.server_port}"
        return _proxy


class PublicSession(requests.Session):
    def send(self, request, **options):
        # Session.send is called again for each redirect. The relay independently
        # resolves and pins the IP at connect time, even if DNS changes here.
        check(request.url)
        options["proxies"] = {"http": proxy(), "https": proxy()}
        return super().send(request, **options)


def session():
    s = PublicSession()
    s.trust_env = False
    s.max_redirects = 8
    s.proxies = {"http": proxy(), "https": proxy()}
    s.headers.update(
        {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/136.0.0.0 Safari/537.36",
            "Accept-Encoding": "identity",
        }
    )
    return s
