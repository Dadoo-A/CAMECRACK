"""Moves the two cameras for the /cams page: https://<your-frigate-domain>/ptz

A browser cannot do it alone: the YY motor speaks plain TCP, and the LSC page needs a password that must
not end up in a web page. Every request must carry a Frigate admin session, checked with Frigate itself,
and a camera in private mode (turned off in Frigate) does not move. Python standard library only.

  GET  /ptz                                   -> {"cameras": ["lsc", "yy"]}
  POST /ptz {"camera": "lsc", "move": "left"} -> answers once the motor has stopped
"""
import base64
import http.client
import json
import os
import socket
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FRIGATE = os.environ.get("FRIGATE", "frigate:8971")
LSC = os.environ["LSC_HOST"]
YY = os.environ["YY_HOST"]
PASSWORD = os.environ.get("LSC_WEB_PASSWORD", "")
PORT = int(os.environ.get("PORT", "8972"))

# One press, in degrees: right and up are positive.
MOVES = {"left": (-12, 0), "right": (12, 0), "up": (0, 7), "down": (0, -7)}


class Refused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Lsc:
    """Through the camera's own web page. Calibration measured on the picture."""
    PAN_UNIT, TILT_UNIT = 53, 21   # degrees per unit of the "rel" command
    BACKLASH = 0.5                 # tilt units lost in the gears at each up/down reversal
    HOME_SECONDS = 17              # it goes and touches its end stops first
    last_tilt = 0

    def move(self, pan, tilt):
        pan, tilt = pan / self.PAN_UNIT, tilt / self.TILT_UNIT
        sign = (tilt > 0) - (tilt < 0)
        if sign and self.last_tilt and sign != self.last_tilt:
            tilt += sign * self.BACKLASH
        self.order(f"/ptz?rel={pan:.4f},{tilt:.4f}")
        self.last_tilt = sign or self.last_tilt
        # An order sent before the end of the previous one starts from the same point: wait.
        time.sleep(0.15 + 3.8 * abs(pan) + 2.1 * abs(tilt))

    def home(self):
        self.order("/ptz?dir=home")
        self.last_tilt = 0
        time.sleep(self.HOME_SECONDS)

    def order(self, path):
        auth = base64.b64encode(f"admin:{PASSWORD}".encode()).decode()
        for attempt in range(10):
            page = http.client.HTTPConnection(LSC, timeout=6)
            try:
                page.request("GET", path, headers={"Authorization": f"Basic {auth}", "Connection": "close"})
                reply = page.getresponse()
                body = reply.read()
                break
            except ConnectionRefusedError:   # it serves one request at a time; this one never left
                if attempt == 9:
                    raise
                time.sleep(0.05)
            finally:
                page.close()
        if reply.status == 401:
            raise Refused(502, "LSC password refused: check LSC_WEB_PASSWORD")
        if reply.status != 200 or b'"ok":true' not in body:
            raise Refused(502, "The LSC refused to move")


class Yy:
    """Through yymotord, one line per order. It answers when the move is over."""
    PAN_STEPS, TILT_STEPS = -7, 9   # motor steps per degree
    HOME = "M 2000 1080"

    def move(self, pan, tilt):
        self.order(f"R {round(pan * self.PAN_STEPS)} {round(tilt * self.TILT_STEPS)}")

    def home(self):
        self.order(self.HOME)

    def order(self, line):
        with socket.create_connection((YY, 7777), 3) as link:
            link.settimeout(10)
            link.sendall(line.encode() + b"\n")
            answer = link.makefile("rb").readline(64).strip()
        if answer in (b"", b"ERR"):
            raise Refused(502, "The YY refused to move")


CAMERAS = {"lsc": Lsc(), "yy": Yy()}
LOCKS = {name: threading.Lock() for name in CAMERAS}


def ask_frigate(path, token):
    link = http.client.HTTPConnection(FRIGATE, timeout=5)
    try:
        # Frigate caches its answers for 5 s: too long for private mode.
        link.request("GET", path, headers={"Cookie": f"frigate_token={token}", "X-Cache-Bypass": "1"})
        reply = link.getresponse()
        body = reply.read()
    except OSError as e:
        raise Refused(502, "Frigate does not answer") from e
    finally:
        link.close()
    if reply.status != 200:
        raise Refused(401 if reply.status == 401 else 502, "Sign in to Frigate first")
    return json.loads(body)


def check_admin(cookies):
    try:
        token = SimpleCookie(cookies or "")["frigate_token"].value
    except (KeyError, CookieError) as e:
        raise Refused(401, "Sign in to Frigate first") from e
    if "admin" not in str(ask_frigate("/api/profile", token).get("role")).split(","):
        raise Refused(403, "Frigate admins only")
    return token


def move(name, direction, token):
    if name not in CAMERAS or (direction != "home" and direction not in MOVES):
        raise Refused(400, "Unknown camera or move")
    if not LOCKS[name].acquire(blocking=False):
        raise Refused(409, "Already moving")
    try:
        if not ask_frigate("/api/config", token)["cameras"][name]["enabled"]:
            raise Refused(423, "Private mode")
        if direction == "home":
            CAMERAS[name].home()
        else:
            CAMERAS[name].move(*MOVES[direction])
    except OSError as e:
        raise Refused(504, "The camera does not answer") from e
    finally:
        LOCKS[name].release()


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def do_GET(self):
        self.answer(lambda token: {"cameras": list(CAMERAS)})

    def do_POST(self):
        self.answer(self.move)

    def move(self, token):
        try:
            size = int(self.headers.get("Content-Length") or 0)
            order = json.loads(self.rfile.read(size)) if 0 < size <= 200 else None
            name, direction = str(order["camera"]), str(order["move"])
        except (ValueError, KeyError, TypeError) as e:
            raise Refused(400, "Bad request") from e
        move(name, direction, token)
        return {"ok": True}

    def answer(self, action):
        try:
            if self.path.split("?")[0] != "/ptz":
                raise Refused(404, "Not found")
            # Another site cannot send this header, so it cannot move the cameras with your session.
            if self.command == "POST" and "X-CSRF-TOKEN" not in self.headers:
                raise Refused(403, "Missing CSRF header")
            code, reply = 200, action(check_admin(self.headers.get("Cookie")))
        except Refused as e:
            code, reply = e.code, {"error": str(e)}
        except Exception as e:
            print("Unexpected error:", repr(e), flush=True)
            code, reply = 500, {"error": "Unexpected error"}
        body = json.dumps(reply).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"Moving LSC ({LSC}) and YY ({YY}) on port {PORT}", flush=True)
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()
