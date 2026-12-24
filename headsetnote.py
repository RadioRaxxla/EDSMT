"""A short note to a VR headset overlay on this PC.

With the switch on, what EDSMT flashes over the game is also handed to an
overlay program that takes notes on port 42069, so it can be read in the
headset. It goes to this PC only, as one small message; with nothing
listening it is simply lost.
"""

import json
import socket

PORT = 42069
HOST = "127.0.0.1"
SECONDS = 4


def send(title, detail="", make_socket=socket.socket):
    """True if the note was sent. Never raises."""
    title = str(title or "").strip()
    if not title:
        return False
    note = {"messageType": 1, "index": 0, "timeout": SECONDS, "height": 120,
            "opacity": 1, "volume": 0, "audioPath": "", "title": title,
            "content": str(detail or ""), "useBase64Icon": False, "icon": "default",
            "sourceApp": "EDSMT"}
    try:
        sock = make_socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.sendto(json.dumps(note).encode("utf-8"), (HOST, PORT))
        finally:
            sock.close()
    except Exception:
        return False
    return True
