# Online Chat Server

A classic web chat application: registration and sign-in, public and private rooms, one-to-one dialogs, friends, file and image sharing, moderation, persistent message history, notifications and online presence. The backend is FastAPI with PostgreSQL and WebSockets, the frontend is a React and TypeScript single-page app, and everything runs from one Docker Compose file.

## Quick start

1. Clone this repository.
2. In the repository root, run `docker compose up`.
3. Open `http://localhost:8080` and register an account.

No `.env` file is needed. The first start builds the images and applies the database migrations on its own.

## Ports

| Service | Host port | Variable | What is there |
|---------|-----------|----------|---------------|
| web | 8080 | `WEB_PORT` | the app at `/`, the Mailpit inbox at `/mailpit/` |
| ejabberd | 5222 | `XMPP_PORT` | Jabber client connections (XMPP, STARTTLS) |

Every other service is reachable only inside the compose network.

## Credentials

| Login | Password | Variable | Available |
|-------|----------|----------|-----------|
| `alice@chat.test` | `demo-pass` | | after the demo data command |
| `bob@chat.test` | `demo-pass` | | after the demo data command |
| `carol@chat.test` | `demo-pass` | | after the demo data command |
| `dave@chat.test` | `demo-pass` | | after the demo data command |
| `eve@chat.test` | `demo-pass` | | after the demo data command |
| Mailpit | no login | | always |

These five accounts exist only after the demo data command below has been run. A plain start has no accounts, so register your own.

## Demo data

With the stack running, run this in the repository root:

```
docker compose exec backend python -m app.seed
```

It creates the five users above, the public room #general owned by carol with all five as members and 10,500 messages spread over the last 12 months, and a pending friend request from bob to alice. A plain `docker compose up` creates none of this. Running the command a second time writes nothing and prints "Demo data already present".

`docker compose down -v` resets the stack and deletes all data, including accounts, messages and uploaded files. After that the demo data command can run again.

## Capacity check

The capacity check opens 300 WebSocket connections through nginx against a 1,000-member room, with about 20 rooms and 50 friends per user, and fails if a message takes 3 seconds or longer to arrive. It runs in a separate compose project on port 18080, so it never touches the main database. From the repository root:

```
export WEB_PORT=18080
docker compose -p chat-capacity up -d --build --wait web
docker compose -p chat-capacity run --rm --no-deps -e XMPP_API_ENABLED=false backend python -m app.capacity
docker compose -p chat-capacity down -v
```

The recorded run delivered 141,295 of 141,295 expected messages, with a median latency of 16 ms, a 99th percentile of 47 ms and a maximum of 115 ms. No socket was closed for being too slow, and all 300 stayed open. It ran on an Apple M4 with 16 GiB of memory, with the Docker VM given 10 CPUs and about 4 GiB of memory (aarch64).

## Jabber

Any Jabber client can log in with the same account as the web app. Four settings are all it needs:

- JID: `<username>@a.chat.test`, for example `alice@a.chat.test`
- Password: the web password
- Connect host and port: `localhost` and `5222` (or `XMPP_PORT` if you changed it)
- Certificate: accept the self-signed certificate once. It is generated on the first start and kept until `docker compose down -v`.

Gajim (Windows, Linux): add an account with the JID and password, open its advanced settings, set the custom connection host to `localhost` and the port to `5222`, and accept the certificate when asked.

Profanity (macOS, Linux):

```
/connect alice@a.chat.test server localhost port 5222
```

Enter the password, then answer the certificate prompt with `/tls always` or `/tls allow`.

A client with no host override, such as Dino, cannot connect to `localhost` for `a.chat.test`. Add this line to the hosts file of your machine and connect normally:

```
127.0.0.1 a.chat.test conference.a.chat.test
```

Rooms: browse `conference.a.chat.test` to see every public web room under its name, and join one. Joining from Jabber does not make you a member of the web room.

Contacts: your Jabber contacts are your web friends. Add and remove friends in the web app. Add contact in a Jabber client is refused, and accounts cannot be registered from Jabber.

Demo users log in as `alice@a.chat.test`, `bob@a.chat.test` and so on with `demo-pass`, after the demo data command above has run.

`docker compose ps` shows whether ejabberd is healthy. `docker compose run --rm xmpp-smoke` checks login, friend messages and presence, joining a public room and the ban rules against the running stack, and exits non-zero if any check fails.

## Interpretations and known limits

- Message queues on the server (Stage 1 list) are read as one bounded outbound queue of 256 frames per WebSocket; a socket whose queue fills is closed with code 1013 and the client reconnects and resyncs.
- A deleted account's messages stay in the rooms that still exist and show their author as "deleted user" (section 2.1.5).
- A deleted username can never be registered again. The email address is free again at once (sections 2.1.2 and 2.1.5).
- Password-reset mail goes to the bundled Mailpit inbox, reachable on the published port at `/mailpit/`, unless the `SMTP_*` variables point at a real server (section 2.1.4).
- Behind Docker Desktop the Sessions screen shows the Docker gateway address instead of the address of the browser (section 2.2.4).
- "20 MB" means 20,971,520 bytes per file and "3 MB" means 3,145,728 bytes per image, both inclusive, with 1 MB = 1,048,576 bytes (section 3.4).
- Web and Jabber room histories are separate: a Jabber room shows only its own recent messages, and web messages never appear in it (reading of XMPP-03).
- Web presence comes from browser tabs and Jabber presence from Jabber clients, and neither shows the other.
- The Sessions screen lists web sessions only.
- A password reset and an account deletion end Jabber connections. A password change and Sign out do not.
- Five wrong Jabber passwords for a username block its Jabber login for 5 minutes. Web sign-in is not affected.
- Jabber clients get messages sent while they were offline, but no message archive.
