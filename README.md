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
docker compose -p chat-capacity run --rm --no-deps backend python -m app.capacity
docker compose -p chat-capacity down -v
```

The recorded run delivered 141,295 of 141,295 expected messages, with a median latency of 16 ms, a 99th percentile of 47 ms and a maximum of 115 ms. No socket was closed for being too slow, and all 300 stayed open. It ran on an Apple M4 with 16 GiB of memory, with the Docker VM given 10 CPUs and about 4 GiB of memory (aarch64).

## Interpretations and known limits

- Message queues on the server (Stage 1 list) are read as one bounded outbound queue of 256 frames per WebSocket; a socket whose queue fills is closed with code 1013 and the client reconnects and resyncs.
- A deleted account's messages stay in the rooms that still exist and show their author as "deleted user" (section 2.1.5).
- A deleted username can never be registered again. The email address is free again at once (sections 2.1.2 and 2.1.5).
- Password-reset mail goes to the bundled Mailpit inbox, reachable on the published port at `/mailpit/`, unless the `SMTP_*` variables point at a real server (section 2.1.4).
- Behind Docker Desktop the Sessions screen shows the Docker gateway address instead of the address of the browser (section 2.2.4).
- "20 MB" means 20,971,520 bytes per file and "3 MB" means 3,145,728 bytes per image, both inclusive, with 1 MB = 1,048,576 bytes (section 3.4).
