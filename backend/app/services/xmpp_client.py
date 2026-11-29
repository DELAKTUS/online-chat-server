from typing import Any

import httpx

from app.core.config import settings


class XmppUnavailable(Exception):
    pass


class XmppClient:
    def __init__(self) -> None:
        self.base_url = settings.XMPP_API_URL
        self.timeout = settings.XMPP_API_TIMEOUT_SECONDS
        self.domain = settings.XMPP_DOMAIN
        self.muc_domain = settings.XMPP_MUC_DOMAIN
        self.enabled = settings.XMPP_API_ENABLED

    async def call(self, command: str, args: dict[str, object]) -> Any:
        if not self.enabled:
            return None
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as http:
                response = await http.post(f"{self.base_url}/{command}", json=args)
        except httpx.HTTPError as error:
            raise XmppUnavailable(f"{command}: {error!r}") from error
        if response.status_code != 200:
            raise XmppUnavailable(f"{command}: {response.status_code} {response.text}")
        return response.json()

    def room_target(self, chat_id: int) -> dict[str, object]:
        return {"room": f"room-{chat_id}", "service": self.muc_domain}

    async def add_roster_item(self, user: str, contact: str) -> None:
        await self.call(
            "add_rosteritem",
            {
                "localuser": user,
                "localhost": self.domain,
                "user": contact,
                "host": self.domain,
                "nick": contact,
                "groups": ["Friends"],
                "subs": "both",
            },
        )

    async def delete_roster_item(self, user: str, contact: str) -> None:
        await self.call(
            "delete_rosteritem",
            {"localuser": user, "localhost": self.domain, "user": contact, "host": self.domain},
        )

    async def list_roster_items(self, subs: str, contacts: str = "any") -> list[tuple[str, str]]:
        items = await self.call(
            "process_rosteritems",
            {"action": "list", "subs": subs, "asks": "any", "users": "any", "contacts": contacts},
        )
        return [(item["user"], item["contact"]) for item in items or []]

    async def kick(self, username: str) -> None:
        await self.call("kick_user", {"user": username, "host": self.domain})

    async def unregister(self, username: str) -> None:
        await self.call("unregister", {"user": username, "host": self.domain})

    async def remove_mam_for_user(self, username: str) -> None:
        await self.call("remove_mam_for_user", {"user": username, "host": self.domain})

    async def connected_users_info(self) -> list[dict[str, Any]]:
        return await self.call("connected_users_info", {}) or []

    async def incoming_s2s_number(self) -> int:
        return await self.call("incoming_s2s_number", {}) or 0

    async def outgoing_s2s_number(self) -> int:
        return await self.call("outgoing_s2s_number", {}) or 0

    async def create_room(self, chat_id: int, *, title: str, description: str) -> None:
        try:
            await self.call(
                "create_room_with_opts",
                {
                    **self.room_target(chat_id),
                    "host": self.domain,
                    "options": [
                        {"name": "title", "value": title},
                        {"name": "description", "value": description},
                    ],
                },
            )
        except XmppUnavailable as error:
            if "Room already exists" not in str(error):
                raise

    async def destroy_room(self, chat_id: int) -> None:
        await self.call("destroy_room", self.room_target(chat_id))

    async def set_room_option(self, chat_id: int, option: str, value: str) -> None:
        await self.call(
            "change_room_option", {**self.room_target(chat_id), "option": option, "value": value}
        )

    async def set_affiliation(self, chat_id: int, username: str, affiliation: str) -> None:
        await self.call(
            "set_room_affiliation",
            {
                **self.room_target(chat_id),
                "user": username,
                "host": self.domain,
                "affiliation": affiliation,
            },
        )

    async def room_affiliations(self, chat_id: int) -> Any:
        return await self.call("get_room_affiliations", self.room_target(chat_id))

    async def room_options(self, chat_id: int) -> Any:
        return await self.call("get_room_options", self.room_target(chat_id))

    async def online_rooms(self) -> list[str]:
        return await self.call("muc_online_rooms", {"service": self.muc_domain})


xmpp_client = XmppClient()
