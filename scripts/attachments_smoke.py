import hashlib
import http.cookiejar
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from email.message import Message

BASE = "http://web"
RUN = int(time.time())
PASSWORD = "smoke-pass-1"
MIB = 1024 * 1024
PNG_HEAD = b"\x89PNG\r\n\x1a\n"
IMAGE_LIMIT, FILE_LIMIT = 3 * MIB, 20 * MIB

Reply = tuple[int, str]


class Browser:
    def __init__(self) -> None:
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def fetch(
        self, method: str, path: str, data: bytes | None = None, content_type: str | None = None
    ) -> tuple[int, Message, bytes]:
        request = urllib.request.Request(
            BASE + path,
            data=data,
            method=method,
            headers={"Content-Type": content_type} if content_type else {},
        )
        try:
            with self.opener.open(request) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.headers, error.read()

    def call(self, method: str, path: str, body: object = None) -> Reply:
        data = None if body is None else json.dumps(body).encode()
        status, _, payload = self.fetch(method, path, data, "application/json")
        return status, payload.decode()

    def upload(self, chat_id: int, name: str, content: bytes, mime: str) -> Reply:
        boundary = uuid.uuid4().hex
        head = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat_id}\r\n'
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            f"Content-Type: {mime}\r\n\r\n"
        )
        body = head.encode() + content + f"\r\n--{boundary}--\r\n".encode()
        status, _, payload = self.fetch(
            "POST", "/api/v1/attachments", body, f"multipart/form-data; boundary={boundary}"
        )
        return status, payload.decode()

    def download(self, attachment_id: int) -> tuple[int, Message, bytes]:
        return self.fetch("GET", f"/api/v1/attachments/{attachment_id}/file")


def expect(step: str, reply: Reply, status: int) -> dict:
    code, body = reply
    if code != status:
        sys.exit(f"FAIL {step}: expected {status}, got {code} {body[:200]}")
    print(f"ok   {step}")
    return json.loads(body) if body else {}


def require(step: str, condition: bool, detail: object) -> None:
    if not condition:
        sys.exit(f"FAIL {step}: {detail}")
    print(f"ok   {step}")


def sign_in(email: str) -> Browser:
    browser = Browser()
    expect(
        f"sign in {email}",
        browser.call("POST", "/api/v1/auth/login", {"email": email, "password": PASSWORD}),
        200,
    )
    return browser


def register(name: str) -> str:
    email = f"{name}@chat.local"
    expect(
        f"register {name}",
        Browser().call(
            "POST",
            "/api/v1/auth/register",
            {"email": email, "username": name, "password": PASSWORD},
        ),
        201,
    )
    return email


def png(size: int) -> bytes:
    return PNG_HEAD + os.urandom(size - len(PNG_HEAD))


def binary(size: int) -> bytes:
    return b"smoke-file\n" + os.urandom(size - 11)


def run() -> None:
    email_a, email_b, email_c = (register(f"att{letter}{RUN}") for letter in "abc")
    a, b, c = sign_in(email_a), sign_in(email_b), sign_in(email_c)
    room = expect(
        "A creates a public room",
        a.call("POST", "/api/v1/rooms/", {"name": f"att-smoke-{RUN}", "visibility": "public"}),
        201,
    )
    chat_id = room["chat_id"]
    expect("B joins", b.call("POST", f"/api/v1/rooms/{chat_id}/join"), 201)

    image, big_image = png(IMAGE_LIMIT), png(IMAGE_LIMIT + 1)
    file, big_file = binary(FILE_LIMIT), binary(FILE_LIMIT + 1)

    uploaded_image = expect(
        "A uploads a 3 MB image", a.upload(chat_id, "shot.png", image, "image/png"), 201
    )
    require("the image is image/png", uploaded_image["mime"] == "image/png", uploaded_image)
    refused = expect(
        "A is refused a 3 MB + 1 byte image",
        a.upload(chat_id, "big.png", big_image, "image/png"),
        413,
    )
    require(
        "the image refusal names the 3 MB limit",
        refused["detail"] == "big.png is an image larger than 3 MB",
        refused,
    )
    uploaded_file = expect(
        "A uploads a 20 MB file",
        a.upload(chat_id, "data.bin", file, "application/octet-stream"),
        201,
    )
    refused = expect(
        "A is refused a 20 MB + 1 byte file",
        a.upload(chat_id, "big.bin", big_file, "application/octet-stream"),
        413,
    )
    require(
        "the file refusal names the 20 MB limit",
        refused["detail"] == "big.bin is larger than 20 MB",
        refused,
    )
    status, _, body = a.fetch(
        "POST",
        "/api/v1/attachments",
        b"x" * (22 * MIB),
        "multipart/form-data; boundary=none",
    )
    require("nginx answers 413 to a 22 MiB body", status == 413, status)
    try:
        json.loads(body)
    except ValueError:
        print("ok   the 22 MiB refusal comes from nginx, not the app")
    else:
        sys.exit(f"FAIL the 22 MiB refusal came from the app: {body[:200]!r}")

    expect(
        "A sends the image with a comment",
        a.call(
            "POST",
            f"/api/v1/chats/{chat_id}/messages",
            {
                "text": "",
                "client_msg_id": str(uuid.uuid4()),
                "attachment_id": uploaded_image["id"],
                "comment": "smoke",
            },
        ),
        201,
    )
    expect(
        "A sends the file",
        a.call(
            "POST",
            f"/api/v1/chats/{chat_id}/messages",
            {
                "text": "file",
                "client_msg_id": str(uuid.uuid4()),
                "attachment_id": uploaded_file["id"],
            },
        ),
        201,
    )

    history = expect("B reads history", b.call("GET", f"/api/v1/chats/{chat_id}/messages"), 200)
    attached = {m["attachment"]["id"]: m["attachment"] for m in history["items"] if m["attachment"]}
    require(
        "B finds both attachments, the image with its comment",
        set(attached) == {uploaded_image["id"], uploaded_file["id"]}
        and attached[uploaded_image["id"]]["comment"] == "smoke",
        attached,
    )

    for step, sent, content, type_, disposition in (
        ("image", uploaded_image, image, "image/png", "inline; filename*=UTF-8''"),
        ("file", uploaded_file, file, "application/octet-stream", "attachment; filename*=UTF-8''"),
    ):
        status, headers, body = b.download(sent["id"])
        require(f"B downloads the {step}", status == 200, status)
        require(
            f"the {step} has the uploaded SHA-256",
            hashlib.sha256(body).digest() == hashlib.sha256(content).digest(),
            len(body),
        )
        require(f"the {step} content type is {type_}", headers["content-type"] == type_, headers)
        require(
            f"the {step} is served as {disposition.split(';')[0]}",
            headers["content-disposition"].startswith(disposition),
            headers["content-disposition"],
        )
        require("nosniff is set", headers["x-content-type-options"] == "nosniff", headers)
        require(
            "the cache is private, no-cache",
            headers["cache-control"] == "private, no-cache",
            headers,
        )

    status, _, _ = c.download(uploaded_file["id"])
    require("C, who never joined, gets 403", status == 403, status)
    expect("B leaves", b.call("POST", f"/api/v1/rooms/{chat_id}/leave"), 204)
    status, _, _ = b.download(uploaded_file["id"])
    require("B, who left, gets 403", status == 403, status)

    print(f"SURVIVE {email_a} {uploaded_file['id']} {hashlib.sha256(file).hexdigest()}")


def check(email: str, attachment_id: int, digest: str) -> None:
    status, _, body = sign_in(email).download(attachment_id)
    require("the file is served after down and up", status == 200, status)
    require("the SHA-256 is unchanged", hashlib.sha256(body).hexdigest() == digest, len(body))
    print("ok   file survives down and up")


if sys.argv[1] == "run":
    run()
else:
    check(sys.argv[2], int(sys.argv[3]), sys.argv[4])
