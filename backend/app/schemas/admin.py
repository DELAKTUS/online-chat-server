from enum import StrEnum

from pydantic import BaseModel


class ConnectedClient(BaseModel):
    jid: str
    resource: str
    ip: str
    tls: bool
    connected_seconds: int


class S2SDirection(StrEnum):
    incoming = "incoming"
    outgoing = "outgoing"


class S2SLink(BaseModel):
    remote_domain: str
    direction: S2SDirection
    connections: int


class XmppConnections(BaseModel):
    clients: list[ConnectedClient]
    links: list[S2SLink]
