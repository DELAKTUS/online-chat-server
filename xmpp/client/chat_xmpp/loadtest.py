import argparse
import asyncio
import math
import os
import time

from slixmpp.stanza import Message

from chat_xmpp.client import (
    XMPP_DOMAIN,
    XMPP_PEER_CA_FILE,
    XMPP_PEER_DOMAIN,
    AuthRefused,
    Session,
    connect_session,
    register_peer_account,
)

LOST_AFTER_SECONDS = 30.0
PASSWORD = os.environ.get("LOADTEST_PASSWORD", "loadtest-pass-1")
SEND_PAUSE_SECONDS = 0.1

Block = dict[str, str | int | float | None]


def summarize(latencies: list[float], sent: int) -> dict[str, int | float | None]:
    delivered = sorted(x for x in latencies if x <= LOST_AFTER_SECONDS)

    def nearest_rank(percent: int) -> int | None:
        if not delivered:
            return None
        return round(delivered[math.ceil(percent * len(delivered) / 100) - 1] * 1000)

    return {
        "delivered": len(delivered),
        "lost": sent - len(delivered),
        "p50": nearest_rank(50),
        "p95": nearest_rank(95),
        "p99": nearest_rank(99),
        "max": nearest_rank(100),
    }


def report(blocks: list[Block]) -> int:
    for block in blocks:
        latency = ", ".join(
            f"{name} {'n/a' if block[name] is None else block[name]}"
            for name in ("p50", "p95", "p99", "max")
        )
        print(
            f"{block['direction']}\n"
            f"  clients {block['clients']}, expected {block['expected']} messages\n"
            f"  sender logins ok {block['logins_ok']}, failed {block['logins_failed']}\n"
            f"  sent {block['sent']}, delivered {block['delivered']}, lost {block['lost']}\n"
            f"  latency ms: {latency}"
        )
    failed = any(
        block["logins_failed"] > 0 or block["lost"] > 0 or block["sent"] != block["expected"]
        for block in blocks
    )
    print("RESULT: FAIL" if failed else "RESULT: PASS")
    return int(failed)


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--clients", type=int, default=int(os.environ.get("LOADTEST_CLIENTS", "50"))
    )
    parser.add_argument("--messages", type=int, default=10)
    parser.add_argument("--ramp", type=float, default=10.0)
    args = parser.parse_args()
    print(
        f"Load test: {args.clients} clients per server, {args.messages} messages per pair "
        f"each way, {args.ramp:g} logins per second, lost after {LOST_AFTER_SECONDS:g} s"
    )

    for number in range(1, args.clients + 1):
        register_peer_account(f"loadtest-b-{number:03d}", PASSWORD)

    pending: dict[str, float] = {}
    latencies: dict[str, list[float]] = {"ab": [], "ba": []}

    def received(message: Message) -> None:
        sent_at = pending.pop(message["body"], None)
        if sent_at is not None:
            latencies[message["body"][:2]].append(time.monotonic() - sent_at)

    async def login(jid: str, **site: str) -> Session | None:
        try:
            session = await connect_session(jid, PASSWORD, **site)
        except (AuthRefused, TimeoutError, OSError):
            return None
        session.client.add_event_handler("message", received)
        return session

    tasks = []
    for number in range(1, args.clients + 1):
        tasks.append(asyncio.create_task(login(f"loadtest-a-{number:03d}@{XMPP_DOMAIN}")))
        tasks.append(
            asyncio.create_task(
                login(
                    f"loadtest-b-{number:03d}@{XMPP_PEER_DOMAIN}",
                    host=XMPP_PEER_DOMAIN,
                    cafile=XMPP_PEER_CA_FILE,
                )
            )
        )
        await asyncio.sleep(2 / args.ramp)
    logins = await asyncio.gather(*tasks)
    sides = {"ab": logins[0::2], "ba": logins[1::2]}

    sent = {"ab": 0, "ba": 0}
    for round_number in range(args.messages):
        for pair, (a, b) in enumerate(zip(*sides.values(), strict=True), 1):
            if a is None or b is None:
                continue
            for direction, source, target in (("ab", a, b), ("ba", b, a)):
                body = f"{direction}|{pair}|{round_number}"
                pending[body] = time.monotonic()
                source.client.send_message(
                    mto=target.client.boundjid.bare, mbody=body, mtype="chat"
                )
                sent[direction] += 1
        await asyncio.sleep(SEND_PAUSE_SECONDS)

    deadline = time.monotonic() + LOST_AFTER_SECONDS
    while pending and time.monotonic() < deadline:
        await asyncio.sleep(SEND_PAUSE_SECONDS)
    await asyncio.gather(*(s.close() for side in sides.values() for s in side if s))

    blocks: list[Block] = []
    for direction, name in (("ab", "A to B"), ("ba", "B to A")):
        logged_in = sum(s is not None for s in sides[direction])
        blocks.append(
            {
                "direction": name,
                "clients": args.clients,
                "expected": args.clients * args.messages,
                "logins_ok": logged_in,
                "logins_failed": args.clients - logged_in,
                "sent": sent[direction],
                **summarize(latencies[direction], sent[direction]),
            }
        )
    raise SystemExit(report(blocks))


if __name__ == "__main__":
    asyncio.run(main())
