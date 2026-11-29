from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.security import password_hash
from app.main import app
from app.repositories.user import user_repository
from app.repositories.xmpp_archive import xmpp_archive_repository
from app.services.xmpp_client import XmppUnavailable

CONNECTIONS_URL = "/api/v1/admin/xmpp/connections"
FEDERATION_URL = "/api/v1/admin/xmpp/federation"


@pytest_asyncio.fixture(loop_scope="session")
async def admin_client(db):
    admin = await user_repository.create(
        db,
        obj_in={
            "email": "siteadmin@example.com",
            "username": "siteadmin",
            "password_hash": password_hash.hash("correct-horse-battery"),
            "is_admin": True,
        },
    )
    await db.commit()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.post(
            "/api/v1/auth/login",
            json={"email": admin.email, "password": "correct-horse-battery"},
        )
        assert response.status_code == 200
        yield http


def answer(xmpp_calls, *, users=None, incoming=0, outgoing=0):
    replies = {
        "connected_users_info": users or [],
        "incoming_s2s_number": incoming,
        "outgoing_s2s_number": outgoing,
    }

    async def respond(command, args):
        return replies[command]

    xmpp_calls.side_effect = respond


def session(jid, resource, *, ip="::ffff:172.22.0.6", connection="c2s_tls", uptime=12):
    return {
        "jid": f"{jid}/{resource}",
        "resource": resource,
        "ip": ip,
        "connection": connection,
        "uptime": uptime,
    }


async def test_anonymous_is_refused(client):
    assert (await client.get(CONNECTIONS_URL)).status_code == 401


async def test_signed_in_user_who_is_not_the_site_admin_is_refused_without_a_server_call(
    signed_in_client, xmpp_calls
):
    response = await signed_in_client.get(CONNECTIONS_URL)

    assert response.status_code == 403
    assert response.json()["detail"] == "Only the site admin can open this page"
    xmpp_calls.assert_not_called()


async def test_admin_reads_clients_built_from_the_server_answer(admin_client, xmpp_calls):
    answer(
        xmpp_calls,
        users=[
            session("bob@a.chat.test", "phone"),
            session("eve@a.chat.test", "desk", ip="10.0.0.9", connection="c2s", uptime=90),
        ],
    )

    response = await admin_client.get(CONNECTIONS_URL)

    assert response.status_code == 200
    assert response.json()["clients"] == [
        {
            "jid": "bob@a.chat.test",
            "resource": "phone",
            "ip": "172.22.0.6",
            "tls": True,
            "connected_seconds": 12,
        },
        {
            "jid": "eve@a.chat.test",
            "resource": "desk",
            "ip": "10.0.0.9",
            "tls": False,
            "connected_seconds": 90,
        },
    ]


async def test_two_sessions_of_one_user_are_two_rows_ordered_by_jid_then_resource(
    admin_client, xmpp_calls
):
    answer(
        xmpp_calls,
        users=[
            session("zed@a.chat.test", "a"),
            session("bob@a.chat.test", "web"),
            session("bob@a.chat.test", "phone"),
        ],
    )

    clients = (await admin_client.get(CONNECTIONS_URL)).json()["clients"]

    assert [(item["jid"], item["resource"]) for item in clients] == [
        ("bob@a.chat.test", "phone"),
        ("bob@a.chat.test", "web"),
        ("zed@a.chat.test", "a"),
    ]


async def test_links_are_one_row_per_direction_labelled_with_the_peer_domain(
    admin_client, xmpp_calls
):
    answer(xmpp_calls, incoming=3, outgoing=1)

    response = await admin_client.get(CONNECTIONS_URL)

    assert response.json()["links"] == [
        {"remote_domain": settings.XMPP_PEER_DOMAIN, "direction": "incoming", "connections": 3},
        {"remote_domain": settings.XMPP_PEER_DOMAIN, "direction": "outgoing", "connections": 1},
    ]


async def test_no_connected_client_is_an_empty_list(admin_client, xmpp_calls):
    answer(xmpp_calls)

    response = await admin_client.get(CONNECTIONS_URL)

    assert response.status_code == 200
    assert response.json()["clients"] == []


async def test_unreachable_jabber_server_is_503(admin_client, xmpp_calls):
    xmpp_calls.side_effect = XmppUnavailable("connected_users_info: down")

    response = await admin_client.get(CONNECTIONS_URL)

    assert response.status_code == 503
    assert response.json()["detail"] == "Jabber server unavailable"


def traffic_row(domain, *counts):
    names = (
        "in_all_time",
        "out_all_time",
        "in_last_hour",
        "out_last_hour",
        "in_last_5_minutes",
        "out_last_5_minutes",
    )
    return SimpleNamespace(domain=domain, **dict(zip(names, counts, strict=True)))


async def test_federation_anonymous_is_refused(client):
    assert (await client.get(FEDERATION_URL)).status_code == 401


async def test_federation_refuses_a_user_who_is_not_the_site_admin_before_any_call(
    signed_in_client, xmpp_calls, monkeypatch
):
    traffic = AsyncMock()
    monkeypatch.setattr(xmpp_archive_repository, "traffic_by_domain", traffic)

    response = await signed_in_client.get(FEDERATION_URL)

    assert response.status_code == 403
    xmpp_calls.assert_not_called()
    traffic.assert_not_called()


async def test_federation_answers_domains_and_server_wide_connection_counts(
    admin_client, xmpp_calls, monkeypatch
):
    answer(xmpp_calls, incoming=2, outgoing=4)
    traffic = AsyncMock(return_value=[traffic_row("b.chat.test", 9, 8, 7, 6, 5, 4)])
    monkeypatch.setattr(xmpp_archive_repository, "traffic_by_domain", traffic)

    response = await admin_client.get(FEDERATION_URL)

    assert response.status_code == 200
    assert response.json() == {
        "domains": [
            {
                "domain": "b.chat.test",
                "in_all_time": 9,
                "out_all_time": 8,
                "in_last_hour": 7,
                "out_last_hour": 6,
                "in_last_5_minutes": 5,
                "out_last_5_minutes": 4,
            }
        ],
        "incoming_connections": 2,
        "outgoing_connections": 4,
    }
    assert traffic.await_args.kwargs == {"vhost": settings.XMPP_DOMAIN}


async def test_federation_is_503_without_reading_the_archive_when_the_server_is_down(
    admin_client, xmpp_calls, monkeypatch
):
    xmpp_calls.side_effect = XmppUnavailable("incoming_s2s_number: down")
    traffic = AsyncMock()
    monkeypatch.setattr(xmpp_archive_repository, "traffic_by_domain", traffic)

    response = await admin_client.get(FEDERATION_URL)

    assert response.status_code == 503
    assert response.json()["detail"] == "Jabber server unavailable"
    traffic.assert_not_called()
