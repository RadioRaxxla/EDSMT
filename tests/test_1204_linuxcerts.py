"""1.204: the Linux build finds the system's certificates wherever the
system keeps them.

The packaged Linux build carries a TLS library that looks for certificates
where Debian and Ubuntu keep them. On Fedora, Arch, openSUSE and the gaming
systems built on them that place is empty, every site was refused, and
nothing online worked. Now, when the library's own place holds nothing,
the places those systems use are tried in turn.

    python tests/test_1204_linuxcerts.py
"""
import os
import ssl
import sys
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import certstore as CS  # noqa: E402

fails = []


def check(label, cond, extra=""):
    print(("  PASS  " if cond else "  FAIL  ") + label + ("" if cond else "   <-- %s" % (extra,)))
    if not cond:
        fails.append(label)


class FakeContext:
    def __init__(self):
        self.loaded = []

    def load_verify_locations(self, cafile=None, capath=None, cadata=None):
        self.loaded.append(cafile or capath)


def fs(files=(), dirs=None):
    """A pretend file system: these files exist; these folders hold these names."""
    dirs = dirs or {}
    return dict(isfile=lambda p: p in files, isdir=lambda p: p in dirs,
                listdir=lambda p: list(dirs.get(p, [])))


UBUNTU_BUILD = SimpleNamespace(cafile=None, capath=None,
                               openssl_cafile="/usr/lib/ssl/cert.pem",
                               openssl_capath="/usr/lib/ssl/certs")


def run(files=(), dirs=None, paths=UBUNTU_BUILD):
    made = FakeContext()
    out = CS.system_default(paths=paths, make=lambda: made, **fs(files, dirs))
    return out, made.loaded


# Fedora / Bazzite / Nobara: the Ubuntu place is missing, the Fedora bundle is there.
out, loaded = run(files={"/etc/pki/tls/certs/ca-bundle.crt"})
check("Fedora: the Fedora bundle is loaded", loaded == ["/etc/pki/tls/certs/ca-bundle.crt"], loaded)
# Arch / SteamOS: the Debian-named file exists there too (ca-certificates).
out, loaded = run(files={"/etc/ssl/certs/ca-certificates.crt", "/etc/ssl/cert.pem"})
check("Arch: the first file found is loaded, once", loaded == ["/etc/ssl/certs/ca-certificates.crt"], loaded)
# openSUSE
out, loaded = run(files={"/etc/ssl/ca-bundle.pem"})
check("openSUSE: its bundle is loaded", loaded == ["/etc/ssl/ca-bundle.pem"], loaded)
# Only a folder of certificates
out, loaded = run(dirs={"/etc/ssl/certs": ["a.pem", "b.pem"]})
check("a folder alone is loaded as a folder", loaded == ["/etc/ssl/certs"], loaded)
# Ubuntu / Mint: the library's own place has them; nothing extra.
out, loaded = run(files={"/etc/ssl/certs/ca-certificates.crt"},
                  dirs={"/usr/lib/ssl/certs": ["ca.pem"]})
check("Ubuntu: the library's own place is enough; nothing added", loaded == [], loaded)
# SSL_CERT_FILE named by the person wins.
own = SimpleNamespace(cafile="/home/me/proxy.pem", capath=None,
                      openssl_cafile="/usr/lib/ssl/cert.pem", openssl_capath="/usr/lib/ssl/certs")
out, loaded = run(files={"/home/me/proxy.pem", "/etc/pki/tls/certs/ca-bundle.crt"}, paths=own)
check("a file named by SSL_CERT_FILE is left as Python uses it", loaded == [], loaded)
# Nothing anywhere: Python's default is still returned, never less.
out, loaded = run()
check("nothing anywhere: Python's own default is returned", isinstance(out, FakeContext) and loaded == [], loaded)


# A file that will not load is passed over for the next.
class Picky(FakeContext):
    def load_verify_locations(self, cafile=None, capath=None, cadata=None):
        if cafile == "/etc/ssl/certs/ca-certificates.crt":
            raise ssl.SSLError("bad file")
        super().load_verify_locations(cafile, capath, cadata)


made = Picky()
CS.system_default(paths=UBUNTU_BUILD, make=lambda: made,
                  **fs(files={"/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt"}))
check("a file that will not load is passed over", made.loaded == ["/etc/pki/tls/certs/ca-bundle.crt"], made.loaded)

# The real thing on this machine: a working context with the usual checks.
real = CS.system_default()
check("on this machine: a client context that checks names and certificates",
      isinstance(real, ssl.SSLContext) and real.check_hostname and real.verify_mode == ssl.CERT_REQUIRED)
# With no Windows store to read, context() goes through system_default.
seen = []
keep = CS.system_default
CS.system_default = lambda: seen.append(1) or keep()
try:
    ctx = CS.context(read=lambda store: [])
finally:
    CS.system_default = keep
check("with no Windows store, the system default is used", seen == [1] and isinstance(ctx, ssl.SSLContext), seen)
check("both specs still carry certstore", all("certstore" in open(os.path.join(os.path.dirname(HERE), "build", s),
      encoding="utf-8").read() for s in ("EDSMT.spec", "EDSMT-onefile.spec")))

print("Everything passed." if not fails else "%d FAILED" % len(fails))
raise SystemExit(1 if fails else 0)
