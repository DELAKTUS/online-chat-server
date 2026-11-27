import email.message
import http.cookiejar
import json
import re
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080").rstrip("/")
RUN = int(time.time())
EMAIL = f"smoke{RUN}@chat.local"
USERNAME = f"smoke{RUN}"
PASSWORD, CHANGED, RESET = "smoke-pass-1", "smoke-pass-2", "smoke-pass-3"

Reply = tuple[int, email.message.Message, str]


class Browser:
    def __init__(self) -> None:
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def call(
        self, method: str, path: str, body: object = None, headers: dict[str, str] | None = None
    ) -> Reply:
        request = urllib.request.Request(
            BASE + path,
            data=None if body is None else json.dumps(body).encode(),
            method=method,
            headers={"Content-Type": "application/json", **(headers or {})},
        )
        try:
            with self.opener.open(request) as response:
                return response.status, response.headers, response.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.headers, error.read().decode()


def expect(step: str, reply: Reply, status: int, contains: str = "") -> Reply:
    code, _, body = reply
    if code != status or contains not in body:
        sys.exit(f"FAIL {step}: expected {status} {contains!r}, got {code} {body}")
    print(f"ok   {step}")
    return reply


def require(step: str, condition: bool, detail: object) -> None:
    if not condition:
        sys.exit(f"FAIL {step}: {detail}")
    print(f"ok   {step}")


def cookies(reply: Reply) -> str:
    return "; ".join(reply[1].get_all("Set-Cookie") or []).lower()


def main() -> None:
    a, b, anonymous = Browser(), Browser(), Browser()
    register = {"email": EMAIL, "username": USERNAME, "password": PASSWORD}

    page = expect("sign-in page", anonymous.call("GET", "/login"), 200)
    require("sign-in page is html", "text/html" in page[1]["Content-Type"], page[1]["Content-Type"])

    expect("register", anonymous.call("POST", "/api/v1/auth/register", register), 201)
    expect(
        "duplicate email, other case",
        anonymous.call(
            "POST",
            "/api/v1/auth/register",
            {**register, "email": EMAIL.upper(), "username": f"other{RUN}"},
        ),
        409,
        "Email already registered",
    )
    expect(
        "duplicate username, other case",
        anonymous.call(
            "POST",
            "/api/v1/auth/register",
            {**register, "email": f"other{RUN}@chat.local", "username": USERNAME.upper()},
        ),
        409,
        "Username already taken",
    )

    kept = expect(
        "sign in, keep me signed in",
        a.call(
            "POST",
            "/api/v1/auth/login",
            {"email": EMAIL, "password": PASSWORD, "keep_signed_in": True},
        ),
        200,
    )
    require(
        "persistent cookie is 30 days, HttpOnly, SameSite=lax",
        all(part in cookies(kept) for part in ("max-age=2592000", "httponly", "samesite=lax")),
        cookies(kept),
    )
    short = expect(
        "sign in from a second browser, forged X-Forwarded-For",
        b.call(
            "POST",
            "/api/v1/auth/login",
            {"email": EMAIL, "password": PASSWORD, "keep_signed_in": False},
            {"X-Forwarded-For": "6.6.6.6"},
        ),
        200,
    )
    require(
        "session cookie has no lifetime",
        "max-age" not in cookies(short) and "expires" not in cookies(short),
        cookies(short),
    )

    items = json.loads(expect("sessions list", a.call("GET", "/api/v1/sessions/"), 200)[2])["items"]
    require(
        "two sessions, one current",
        len(items) == 2 and sum(i["is_current"] for i in items) == 1,
        items,
    )
    require("forged X-Forwarded-For ignored", all(i["ip"] != "6.6.6.6" for i in items), items)

    expect(
        "change password, wrong current",
        b.call(
            "POST",
            "/api/v1/users/me/password",
            {"current_password": "wrong-password", "new_password": CHANGED},
        ),
        403,
    )
    expect(
        "change password",
        b.call(
            "POST",
            "/api/v1/users/me/password",
            {"current_password": PASSWORD, "new_password": CHANGED},
        ),
        204,
    )
    expect("other session stays signed in", a.call("GET", "/api/v1/users/me"), 200)

    expect(
        "reset request names the inbox",
        anonymous.call("POST", "/api/v1/auth/password-reset/request", {"email": EMAIL}),
        202,
        '{"inbox_url":"/mailpit/"}',
    )
    token = ""
    deadline = time.time() + 10
    while not token and time.time() < deadline:
        listing = json.loads(anonymous.call("GET", "/mailpit/api/v1/messages")[2])["messages"]
        for message in listing:
            if any(to["Address"] == EMAIL for to in message["To"]):
                text = json.loads(
                    anonymous.call("GET", f"/mailpit/api/v1/message/{message['ID']}")[2]
                )["Text"]
                found = re.search(r"reset-password#token=([A-Za-z0-9_-]+)", text)
                token = found.group(1) if found else ""
        time.sleep(0.5)
    require("reset mail arrived in Mailpit with a fragment link", bool(token), "no mail in 10 s")

    confirm = {"token": token, "new_password": RESET}
    expect(
        "reset confirm", anonymous.call("POST", "/api/v1/auth/password-reset/confirm", confirm), 204
    )
    expect(
        "reset token is single use",
        anonymous.call("POST", "/api/v1/auth/password-reset/confirm", confirm),
        404,
        "Reset link is invalid or has expired",
    )
    expect("first browser signed out", a.call("GET", "/api/v1/users/me"), 401)
    expect("second browser signed out", b.call("GET", "/api/v1/users/me"), 401)

    expect(
        "old password refused",
        anonymous.call("POST", "/api/v1/auth/login", {"email": EMAIL, "password": CHANGED}),
        401,
    )
    expect(
        "new password accepted",
        anonymous.call("POST", "/api/v1/auth/login", {"email": EMAIL, "password": RESET}),
        200,
    )

    wrong = {"email": EMAIL, "password": "wrong-password"}
    for attempt in range(1, 6):
        expect(
            f"wrong password {attempt}", anonymous.call("POST", "/api/v1/auth/login", wrong), 401
        )
    blocked = expect(
        "sixth attempt is rate limited", anonymous.call("POST", "/api/v1/auth/login", wrong), 429
    )
    require(
        "Retry-After is an integer", blocked[1]["Retry-After"].isdigit(), blocked[1]["Retry-After"]
    )

    unknown = {"email": f"nobody{RUN}@chat.local"}
    for attempt in range(1, 4):
        expect(
            f"reset request {attempt} for an unknown email",
            anonymous.call("POST", "/api/v1/auth/password-reset/request", unknown),
            202,
        )
    expect(
        "fourth reset request is rate limited",
        anonymous.call("POST", "/api/v1/auth/password-reset/request", unknown),
        429,
    )

    print("SMOKE OK")


main()
