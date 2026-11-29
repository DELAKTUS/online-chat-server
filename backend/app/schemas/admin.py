from enum import StrEnum

from pydantic import BaseModel, ConfigDict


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


class DomainTraffic(BaseModel):
    domain: str
    in_all_time: int
    out_all_time: int
    in_last_hour: int
    out_last_hour: int
    in_last_5_minutes: int
    out_last_5_minutes: int
    model_config = ConfigDict(from_attributes=True)


class FederationTraffic(BaseModel):
    domains: list[DomainTraffic]
    incoming_connections: int
    outgoing_connections: int
