"""A small WebSocket client: enough to listen to a server that sends text.

Standard library only. It opens the connection, checks the server's
answer, reads text messages (joined when they come in pieces), answers a
ping with a pong, and closes politely. It sends nothing else: the service
EDSMT listens to closes a connection that talks to it.

Nothing here knows what the messages mean; that is the caller's.
"""
import base64
import hashlib
import os
import socket
import ssl
import struct
import urllib.parse

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
CONT, TEXT, BINARY, CLOSE, PING, PONG = 0x0, 0x1, 0x2, 0x8, 0x9, 0xA
MAX_MESSAGE = 1 << 20      # a message bigger than this is refused
MAX_HEADER = 16384
GOING_AWAY = 1000          # the code a polite close carries


class WsError(Exception):
    """The connection could not be made, or broke a rule."""


class WsClosed(WsError):
    """The other end closed. `code` is its reason, 0 when it gave none."""

    def __init__(self, code=0, reason=""):
        WsError.__init__(self, "closed %s %s" % (code, reason))
        self.code, self.reason = int(code or 0), str(reason or "")


def split_url(url):
    """(secure, host, port, path) of a ws:// or wss:// address."""
    parts = urllib.parse.urlsplit(str(url or ""))
    if parts.scheme not in ("ws", "wss") or not parts.hostname:
        raise WsError("not a WebSocket address")
    secure = parts.scheme == "wss"
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    return secure, parts.hostname, parts.port or (443 if secure else 80), path


def accept_for(key):
    """What the server must answer for the key we sent."""
    digest = hashlib.sha1((key + GUID).encode("ascii")).digest()
    return base64.b64encode(digest).decode("ascii")


def frame(opcode, payload=b"", mask=None):
    """One complete frame from a client: always masked, as the rules ask."""
    payload = bytes(payload)
    mask = os.urandom(4) if mask is None else bytes(mask)
    head = bytearray([0x80 | (opcode & 0x0F)])
    size = len(payload)
    if size < 126:
        head.append(0x80 | size)
    elif size < 65536:
        head.append(0x80 | 126)
        head += struct.pack("!H", size)
    else:
        head.append(0x80 | 127)
        head += struct.pack("!Q", size)
    head += mask
    return bytes(head) + bytes(b ^ mask[i % 4] for i, b in enumerate(payload))


def _plain_socket(host, port, timeout):
    return socket.create_connection((host, port), timeout=timeout)


class WsClient:
    """One connection. connect(), then read() in a loop, then close()."""

    def __init__(self, url, timeout=10.0, opener=_plain_socket, context=None):
        self.url = url
        self.timeout = float(timeout)
        self.opener = opener
        self.context = context
        self.sock = None
        self.buffer = b""
        self._taken = b""               # what has been taken of the frame being read
        self._part = ([], None, 0)      # what has come of a message in pieces
        self.pongs = 0          # pings answered

    # -- opening -----------------------------------------------------------

    def connect(self):
        secure, host, port, path = split_url(self.url)
        sock = self.opener(host, port, self.timeout)
        try:
            if secure:
                context = self.context or ssl.create_default_context()
                sock = context.wrap_socket(sock, server_hostname=host)
            sock.settimeout(self.timeout)
            key = base64.b64encode(os.urandom(16)).decode("ascii")
            default = 443 if secure else 80
            lines = ["GET %s HTTP/1.1" % path,
                     "Host: %s" % (host if port == default else "%s:%d" % (host, port)),
                     "Upgrade: websocket", "Connection: Upgrade",
                     "Sec-WebSocket-Key: %s" % key, "Sec-WebSocket-Version: 13", "", ""]
            sock.sendall("\r\n".join(lines).encode("ascii"))
            self.sock = sock
            head = self._head()
            status, headers = _parse_head(head)
            if status != 101:
                raise WsError("the server answered %s, not a WebSocket" % status)
            if headers.get("upgrade", "").lower() != "websocket" or \
                    headers.get("sec-websocket-accept", "") != accept_for(key):
                raise WsError("the server's answer does not match what was asked")
        except Exception:
            self.sock = None
            try:
                sock.close()
            except OSError:
                pass
            raise
        return self

    def _head(self):
        while b"\r\n\r\n" not in self.buffer:
            if len(self.buffer) > MAX_HEADER:
                raise WsError("the server's answer is too long")
            chunk = self.sock.recv(4096)
            if not chunk:
                raise WsError("the server hung up before answering")
            self.buffer += chunk
        head, _sep, self.buffer = self.buffer.partition(b"\r\n\r\n")
        return head.decode("latin-1")

    # -- reading -----------------------------------------------------------

    def _take(self, count):
        while len(self.buffer) < count:
            chunk = self.sock.recv(max(4096, count - len(self.buffer)))
            if not chunk:
                raise WsClosed(0, "the connection dropped")
            self.buffer += chunk
        out, self.buffer = self.buffer[:count], self.buffer[count:]
        self._taken += out
        return out

    def _frame(self):
        """One frame, whole. A wait that runs out part way through puts back
        what was taken, so the frame is read from its start next time."""
        self._taken = b""
        try:
            return self._one_frame()
        except socket.timeout:
            self.buffer, self._taken = self._taken + self.buffer, b""
            raise

    def _one_frame(self):
        first, second = self._take(2)
        final, opcode = bool(first & 0x80), first & 0x0F
        if first & 0x70:
            raise WsError("a frame used an extension nobody agreed")
        size = second & 0x7F
        if size == 126:
            size = struct.unpack("!H", self._take(2))[0]
        elif size == 127:
            size = struct.unpack("!Q", self._take(8))[0]
        if size > MAX_MESSAGE:
            raise WsError("a frame is too big")
        mask = self._take(4) if second & 0x80 else None
        data = self._take(size)
        if mask:
            data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        return final, opcode, data

    def read(self):
        """The next text message, whole. None when the wait ran out with
        nothing to read, so a caller can look at its clock. Raises WsClosed
        when the other end closes or the connection drops."""
        if self.sock is None:
            raise WsClosed(0, "not connected")
        pieces, kind, total = self._part
        self._part = ([], None, 0)
        while True:
            try:
                final, opcode, data = self._frame()
            except socket.timeout:
                # What has come of a message is kept for the next read, so
                # one that arrives slowly never holds the caller up.
                self._part = (pieces, kind, total)
                return None
            if opcode == PING:
                self._send(frame(PONG, data))
                self.pongs += 1
                continue
            if opcode == PONG:
                continue
            if opcode == CLOSE:
                code = struct.unpack("!H", data[:2])[0] if len(data) >= 2 else 0
                reason = data[2:].decode("utf-8", "replace")
                try:
                    self._send(frame(CLOSE, data[:2]))
                except OSError:
                    pass
                self._drop()
                raise WsClosed(code, reason)
            if opcode in (TEXT, BINARY):
                if kind is not None:
                    raise WsError("a new message began inside another")
                kind = opcode
            elif opcode == CONT:
                if kind is None:
                    raise WsError("a piece arrived with no message begun")
            else:
                raise WsError("a frame of a kind nobody knows")
            pieces.append(data)
            total += len(data)
            if total > MAX_MESSAGE:
                raise WsError("a message is too big")
            if final:
                whole = b"".join(pieces)
                if kind == TEXT:
                    return whole.decode("utf-8", "replace")
                pieces, kind, total = [], None, 0   # not text: not for us

    # -- closing -----------------------------------------------------------

    def _send(self, data):
        self.sock.sendall(data)

    def _drop(self):
        sock, self.sock = self.sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    def close(self, code=GOING_AWAY):
        """Say goodbye and hang up. Safe to call twice."""
        if self.sock is None:
            return
        try:
            self._send(frame(CLOSE, struct.pack("!H", int(code))))
        except OSError:
            pass
        self._drop()

    @property
    def connected(self):
        return self.sock is not None


def _parse_head(head):
    lines = head.split("\r\n")
    words = lines[0].split(" ", 2)
    try:
        status = int(words[1])
    except (IndexError, ValueError):
        raise WsError("the server's answer makes no sense") from None
    headers = {}
    for line in lines[1:]:
        name, sep, value = line.partition(":")
        if sep:
            headers[name.strip().lower()] = value.strip()
    return status, headers
