"""1.204: a small WebSocket client of our own, standard library only, for
listening to a service that sends text. Tried against a server on this
PC's own loopback address; nothing here leaves the machine.

    python tests/test_1204_wsclient.py
"""
import base64
import hashlib
import os
import time
import json
import socket
import struct
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

import wsclient as WS   # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else f"   <-- {extra}"))
    if not cond:
        fails.append(label)


def raises(kind, fn):
    try:
        fn()
    except kind as exc:
        return exc
    except Exception as exc:     # noqa: BLE001 - reported by the check
        return None if not isinstance(exc, kind) else exc
    return None


def sframe(opcode, payload=b"", final=True):
    """A frame as a server sends it: not masked."""
    head = bytearray([(0x80 if final else 0) | opcode])
    size = len(payload)
    if size < 126:
        head.append(size)
    elif size < 65536:
        head.append(126)
        head += struct.pack("!H", size)
    else:
        head.append(127)
        head += struct.pack("!Q", size)
    return bytes(head) + payload


class Server:
    """A WebSocket server on 127.0.0.1 that plays one script per caller."""

    def __init__(self, script, accept=None, status=101):
        self.script, self.accept, self.status = script, accept, status
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        self.request = ""
        self.got = []           # (opcode, masked, payload) from the client
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def read_frame(self, conn):
        def take(n):
            out = b""
            while len(out) < n:
                chunk = conn.recv(n - len(out))
                if not chunk:
                    raise OSError("gone")
                out += chunk
            return out
        first, second = take(2)
        size = second & 0x7F
        if size == 126:
            size = struct.unpack("!H", take(2))[0]
        masked = bool(second & 0x80)
        mask = take(4) if masked else b"\0\0\0\0"
        data = bytes(b ^ mask[i % 4] for i, b in enumerate(take(size)))
        self.got.append((first & 0x0F, masked, data))

    def run(self):
        try:
            conn, _addr = self.sock.accept()
            conn.settimeout(5)
            raw = b""
            while b"\r\n\r\n" not in raw:
                raw += conn.recv(4096)
            self.request = raw.decode("latin-1")
            key = [line.split(":", 1)[1].strip() for line in self.request.split("\r\n")
                   if line.lower().startswith("sec-websocket-key:")][0]
            accept = self.accept or base64.b64encode(
                hashlib.sha1((key + WS.GUID).encode()).digest()).decode()
            if self.status != 101:
                conn.sendall(b"HTTP/1.1 %d No\r\nContent-Length: 0\r\n\r\n" % self.status)
                conn.close()
                return
            conn.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n"
                          "Connection: Upgrade\r\nSec-WebSocket-Accept: %s\r\n\r\n" % accept).encode())
            for step in self.script:
                if step == "read":
                    self.read_frame(conn)
                elif step == "wait":
                    time.sleep(0.4)
                elif step == "hang":
                    conn.close()
                    return
                else:
                    conn.sendall(step)
            try:
                self.read_frame(conn)      # the client's goodbye, if any
            except OSError:
                pass
            conn.close()
        except Exception as exc:     # noqa: BLE001 - a test server; shown below
            self.error = exc
        finally:
            self.sock.close()

    def url(self, path="/ws"):
        return "ws://127.0.0.1:%d%s" % (self.port, path)


print("== addresses ==")
check("a secure address", WS.split_url("wss://example.test/ws?a=1") == (True, "example.test", 443, "/ws?a=1"))
check("a plain one with a port", WS.split_url("ws://127.0.0.1:8081") == (False, "127.0.0.1", 8081, "/"))
for bad in ("https://example.test/ws", "", None, "wss://"):
    check("%r is refused" % (bad,), raises(WS.WsError, lambda b=bad: WS.split_url(b)) is not None)

print("== frames we send ==")
one = WS.frame(WS.PONG, b"abc", mask=b"\x01\x02\x03\x04")
check("always masked, as a client must", one[1] & 0x80 == 0x80 and one[2:6] == b"\x01\x02\x03\x04")
check("and the words are hidden by the mask",
      bytes(b ^ (1, 2, 3, 4)[i % 4] for i, b in enumerate(one[6:])) == b"abc")
check("a new mask each time", WS.frame(WS.PONG, b"abc")[2:6] != WS.frame(WS.PONG, b"abc")[2:6])
check("the answer to a known key is the published one",
      WS.accept_for("dGhlIHNhbXBsZSBub25jZQ==") == "s3pPLMBiTxaQ9kYGzzhZRbK+xOo=")

print("== a conversation ==")
long_text = ("x" * 70000).encode()
server = Server([
    sframe(WS.TEXT, b'{"hello": 1}'),
    sframe(WS.PING, b"are-you-there"), "read",
    sframe(WS.TEXT, b'{"part', final=False), sframe(WS.CONT, b'": 2}'),
    sframe(WS.BINARY, b"\x00\x01"),
    sframe(WS.TEXT, "caf\u00e9".encode("utf-8")),
    sframe(WS.TEXT, long_text),
    sframe(WS.CLOSE, struct.pack("!H", 4003) + b"unused"),
])
client = WS.WsClient(server.url("/ws?keepalive_timeout_seconds=30"), timeout=5).connect()
check("it connects", client.connected)
check("a text message is read whole", client.read() == '{"hello": 1}')
check("one sent in pieces is joined", client.read() == '{"part": 2}')
check("a ping was answered on the way", client.pongs == 1)
check("what is not text is passed over, and accents survive", client.read() == "caf\u00e9")
check("a long one too", client.read() == long_text.decode())
closed = raises(WS.WsClosed, client.read)
check("the server's close is told with its reason", closed is not None and closed.code == 4003
      and closed.reason == "unused", closed)
check("and the connection is down", not client.connected)
check("reading again says so rather than hang", raises(WS.WsClosed, client.read) is not None)
client.close()
server.thread.join(5)
check("it asked for the path and the question after it",
      server.request.startswith("GET /ws?keepalive_timeout_seconds=30 HTTP/1.1"), server.request[:60])
check("as an upgrade to version 13", "Upgrade: websocket" in server.request
      and "Sec-WebSocket-Version: 13" in server.request)
check("with the port in Host", "Host: 127.0.0.1:%d" % server.port in server.request)
pong = [g for g in server.got if g[0] == WS.PONG]
check("the pong carried the ping's words, masked", pong and pong[0][1] and pong[0][2] == b"are-you-there",
      server.got)
check("the only things it ever sent were the pong and a goodbye",
      {g[0] for g in server.got} <= {WS.PONG, WS.CLOSE}, server.got)
check("the goodbye was masked too", all(g[1] for g in server.got))

print("== a quiet line ==")
server = Server(["read"])
client = WS.WsClient(server.url(), timeout=0.3).connect()
check("nothing to read gives None, so the caller can look at its clock", client.read() is None)
check("and it is still connected", client.connected)
client.close()
client.close()
slow = json.dumps({"slow": "x" * 300}).encode()
whole_frame = sframe(WS.TEXT, slow)
pauses = [whole_frame[:1], "wait", whole_frame[1:3], "wait", whole_frame[3:90], "wait", whole_frame[90:],
          sframe(WS.TEXT, b"one ", final=False), "wait", sframe(WS.CONT, b"two")]
slow_client = WS.WsClient(Server(pauses).url(), timeout=0.15).connect()
came, empties, longest = [], 0, 0.0
until = time.time() + 10
while len(came) < 2 and time.time() < until:
    began = time.time()
    text = slow_client.read()
    longest = max(longest, time.time() - began)
    if text is None:
        empties += 1
    else:
        came.append(text)
check("a frame that comes a bit at a time is read whole, nothing lost", came[:1] == [slow.decode()], came)
check("and so is a message in pieces with a wait between", came[1:] == ["one two"], came)
check("and each wait gives the caller its turn back", empties >= 3 and longest < 1.0, (empties, longest))
slow_client.close()
check("closing twice is safe", not client.connected)
server.thread.join(5)
check("the server got a polite close", server.got and server.got[0][0] == WS.CLOSE
      and struct.unpack("!H", server.got[0][2][:2])[0] == WS.GOING_AWAY, server.got)

print("== things that go wrong ==")
server = Server(["hang"])
client = WS.WsClient(server.url(), timeout=2).connect()
dropped = raises(WS.WsClosed, client.read)
check("a dropped line is a close with no code", dropped is not None and dropped.code == 0, dropped)
server = Server([], accept="bm90IHRoZSByaWdodCBhbnN3ZXI=")
check("a wrong answer to the key is refused",
      raises(WS.WsError, WS.WsClient(server.url(), timeout=2).connect) is not None)
server = Server([], status=403)
refused = raises(WS.WsError, WS.WsClient(server.url(), timeout=2).connect)
check("a server that says no is told plainly", refused is not None and "403" in str(refused), refused)
dead = socket.socket()
dead.bind(("127.0.0.1", 0))
port = dead.getsockname()[1]
dead.close()
check("nobody listening is an error, not a hang",
      raises(OSError, WS.WsClient("ws://127.0.0.1:%d/" % port, timeout=2).connect) is not None)
server = Server([sframe(WS.CONT, b"orphan")])
client = WS.WsClient(server.url(), timeout=2).connect()
check("a piece with no message begun is refused", raises(WS.WsError, client.read) is not None)
client.close()
server = Server([bytes([0x81, 127]) + struct.pack("!Q", WS.MAX_MESSAGE + 1)])
client = WS.WsClient(server.url(), timeout=2).connect()
check("a message bigger than the limit is refused before it is read",
      raises(WS.WsError, client.read) is not None)
client.close()

print("== the rules ==")
with open(os.path.join(REPO, "wsclient.py"), encoding="utf-8") as handle:
    source = handle.read()
imports = sorted(set(line.split()[1].split(".")[0] for line in source.splitlines()
                     if line.startswith(("import ", "from "))))
check("standard library only", set(imports) <= {"base64", "hashlib", "os", "socket", "ssl",
                                                "struct", "urllib"}, imports)
check("a secure address checks the server's certificate",
      "ssl.create_default_context()" in source and "CERT_NONE" not in source
      and "check_hostname = False" not in source)
check("it has no way to send text", "def send" not in source.replace("def _send", ""))

print("\nFAILURES: %d" % len(fails))
raise SystemExit(1 if fails else 0)
