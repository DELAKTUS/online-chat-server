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
| ejabberd-b | 5223 | `XMPP_B_C2S_PORT` | second Jabber server b.chat.test (federation with a.chat.test) |

Every other service is reachable only inside the compose network.

## Credentials

| Login | Password | Variable | Available |
|-------|----------|----------|-----------|
| `alice@chat.test` | `demo-pass` | | after the demo data command |
| `bob@chat.test` | `demo-pass` | | after the demo data command |
| `carol@chat.test` | `demo-pass` | | after the demo data command |
| `dave@chat.test` | `demo-pass` | | after the demo data command |
| `eve@chat.test` | `demo-pass` | | after the demo data command |
| `admin@chat.test` | `admin12345` | `ADMIN_EMAIL`, `ADMIN_PASSWORD` | from the first start |
| `loadtest-a-001@chat.test` to `loadtest-a-050@chat.test` | `loadtest-pass-1` | `LOADTEST_PASSWORD` | after the load test |
| Mailpit | no login | | always |

These five accounts exist only after the demo data command below has been run. A plain start has no accounts, so register your own.

The site admin opens the Admin item in the top menu. The `ADMIN_EMAIL` and `ADMIN_PASSWORD` values apply only to a fresh volume: changing them later has no effect until `docker compose down -v`.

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

Web and Jabber bridge: in a Jabber client, web user alice appears as `alice@gw.a.chat.test`, while her own Jabber login stays `alice@a.chat.test`. Only personal dialogs between friends are bridged: a web message reaches the friend's Jabber client from `<username>@gw.a.chat.test`, and a Jabber message sent to `<username>@gw.a.chat.test` lands in that web dialog. Only text crosses, and a file arrives as its text plus `[attachment: <file name>]`. Edits, deletes and replies are not passed on, and rooms are not bridged.

Demo users log in as `alice@a.chat.test`, `bob@a.chat.test` and so on with `demo-pass`, after the demo data command above has run.

`docker compose ps` shows whether ejabberd is healthy. `docker compose run --rm xmpp-smoke` checks login, friend messages and presence, joining a public room and the ban rules against the running stack, and exits non-zero if any check fails.

### Second server

`b.chat.test` is the federation peer of `a.chat.test`. Connect to `localhost` port `5223` (or `XMPP_B_C2S_PORT`) as `<user>@b.chat.test` and accept the certificate of that server, which is its own self-signed one. Server B has no web app and no accounts by default. Create one with:

```
docker compose exec ejabberd-b ejabberdctl register <user> b.chat.test <password>
```

A `b.chat.test` user and an `a.chat.test` user can write to each other with no friendship.

### Load test

With the stack running and `docker compose ps` showing both ejabberd and ejabberd-b healthy, run in the repository root:

```
docker compose run --rm loadtest
```

It creates `loadtest-a-001` to `loadtest-a-050` as web users on `a.chat.test` and `loadtest-b-001` to `loadtest-b-050` on `b.chat.test`, logs them in at 10 per second, and sends 10 numbered messages per pair from A to B and from B to A. A message not delivered within 30 seconds is lost. The exit code is the result: 0 for `RESULT: PASS`, non-zero for a failed login, a lost message or a short send. The "sender logins" line counts the sending side of each block only.

Flags: `--clients` (default 50), `--messages` (default 10), `--ramp` (logins per second, default 10). A higher client count needs `LOADTEST_CLIENTS=<n>` set for the command so the accounts are created too:

```
LOADTEST_CLIENTS=100 docker compose run --rm loadtest --clients 100
```

Example output:

```
Load test: 50 clients per server, 10 messages per pair each way, 10 logins per second, lost after 30 s
A to B
  clients 50, expected 500 messages
  sender logins ok 50, failed 0
  sent 500, delivered 500, lost 0
  latency ms: p50 13, p95 50, p99 58, max 59
B to A
  clients 50, expected 500 messages
  sender logins ok 50, failed 0
  sent 500, delivered 500, lost 0
  latency ms: p50 17, p95 22, p99 23, max 23
RESULT: PASS
```

### Admin screens

Sign in to the web app as the site admin (`admin@chat.test`) and open **Admin** in the top menu. Two tabs: **Connection dashboard** (connected Jabber clients and server-to-server links) and **Federation traffic info/statistics** (messages in and out per remote domain). Both refresh every 5 seconds. Other users get "Not allowed".

### Supported Jabber level

| Jabber feature | Status |
|----------------|--------|
| Sign in with the web username and password | supported |
| One-to-one messages and presence between friends on a.chat.test | supported |
| Public web rooms joined as multi-user chats | supported |
| Messages kept for offline contacts | supported |
| Messages between a.chat.test and b.chat.test | supported |
| Web and Jabber messages are bridged | supported (personal dialogs only) |
| Adding a contact on another server from the web app | not supported |
| Rooms across servers | not supported |
| Message archive, carbons, stream resumption and typing states as supported features | not supported, see Interpretations |

## Interpretations and known limits

- Message queues on the server (Stage 1 list) are read as one bounded outbound queue of 256 frames per WebSocket; a socket whose queue fills is closed with code 1013 and the client reconnects and resyncs.
- A deleted account's messages stay in the rooms that still exist and show their author as "deleted user" (section 2.1.5).
- A deleted username can never be registered again. The email address is free again at once (sections 2.1.2 and 2.1.5).
- Password-reset mail goes to the bundled Mailpit inbox, reachable on the published port at `/mailpit/`, unless the `SMTP_*` variables point at a real server (section 2.1.4).
- Behind Docker Desktop the Sessions screen shows the Docker gateway address instead of the address of the browser (section 2.2.4).
- "20 MB" means 20,971,520 bytes per file and "3 MB" means 3,145,728 bytes per image, both inclusive, with 1 MB = 1,048,576 bytes (section 3.4).
- Web rooms are not bridged to Jabber rooms, and web and Jabber room histories are separate: a Jabber room shows only its own recent messages, and web messages never appear in it (reading of XMPP-03).
- Web presence comes from browser tabs and Jabber presence from Jabber clients, and neither shows the other.
- The Sessions screen lists web sessions only.
- A password reset and an account deletion end Jabber connections. A password change and Sign out do not.
- Five wrong Jabber passwords for a username block its Jabber login for 5 minutes. Web sign-in is not affected.
- Jabber clients get messages sent while they were offline. Clients on a.chat.test can also fetch their own message archive, a side effect of the traffic statistics and not a supported feature.
- Any user on b.chat.test may send a personal Jabber message to any a.chat.test user without being a friend. This narrows XMPP-04 to senders on a.chat.test. Block a sender or the whole domain in your Jabber client's block list.
- "Messages out" on the statistics screen counts messages a.chat.test users sent to that domain, including ones the other server did not accept. "Messages in" counts only messages a.chat.test accepted.
- The IP address column on the connection dashboard shows the address ejabberd sees, which is the Docker gateway for clients on the host.
- The connection dashboard and the statistics show server a.chat.test only. Clients of b.chat.test appear only in the load-test report.
- `ADMIN_EMAIL` and `ADMIN_PASSWORD` apply to a fresh volume. A deleted site admin is not recreated, because a deleted username is retired; `docker compose down -v` gives a fresh volume.
- Load-test accounts are ordinary users with a shared known password (`LOADTEST_PASSWORD`). A deleted one cannot be created again until `docker compose down -v`.
