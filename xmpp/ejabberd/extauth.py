import json
import os
import struct
import sys
import urllib.error
import urllib.request

URL = os.environ["XMPP_AUTH_URL"]
SECRET = os.environ["XMPP_AUTH_SECRET"]
TIMEOUT = float(os.environ.get("XMPP_AUTH_TIMEOUT_SECONDS", "20"))
ASKED = {"auth": 2, "isuser": 0, "removeuser": 0}


def ask(op: str, user: str, password: str) -> bool:
    body = json.dumps({"op": op, "username": user, "password": password}).encode()
    request = urllib.request.Request(
        URL, data=body, headers={"Content-Type": "application/json", "X-Xmpp-Auth-Secret": SECRET}
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return json.load(response)["result"] is True
    except (urllib.error.URLError, OSError, ValueError, KeyError) as error:
        print(f"extauth: {op} failed: {error}", file=sys.stderr, flush=True)
        return False


def main() -> None:
    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    while True:
        head = stdin.read(2)
        if len(head) < 2:
            return
        (length,) = struct.unpack(">H", head)
        op, user, _server, *rest = stdin.read(length).decode().split(":", 3)
        ok = op in ASKED and ask(op, user, rest[0] if rest else "")
        stdout.write(struct.pack(">HH", 2, int(ok)))
        stdout.flush()


main()
