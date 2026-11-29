from app.main import app


def union_names(union):
    return {ref["$ref"].rsplit("/", 1)[1] for ref in union["oneOf"]}


def test_server_event_union_published():
    schemas = app.openapi()["components"]["schemas"]
    union = schemas["ServerEvent"]
    names = {
        "MessageCreated",
        "MessageUpdated",
        "MessageDeleted",
        "MemberJoined",
        "MemberUpdated",
        "MemberLeft",
        "MembershipRevoked",
        "TypingStarted",
        "PresenceChanged",
        "ReadStateUpdated",
        "InvitationCreated",
        "InvitationDeleted",
        "FriendRequestCreated",
        "FriendRequestDeleted",
        "FriendshipCreated",
        "FriendshipDeleted",
        "UserBanCreated",
        "UserBanDeleted",
        "RoomUpdated",
        "UserDeleted",
    }

    assert union["discriminator"]["propertyName"] == "type"
    assert union_names(union) == names
    for tag, ref in union["discriminator"]["mapping"].items():
        assert schemas[ref.rsplit("/", 1)[1]]["properties"]["type"]["const"] == tag


def test_client_message_union_published():
    schemas = app.openapi()["components"]["schemas"]
    union = schemas["ClientMessage"]

    assert union["discriminator"]["propertyName"] == "type"
    assert union_names(union) == {"Typing", "Activity", "Read"}
    for tag, ref in union["discriminator"]["mapping"].items():
        assert schemas[ref.rsplit("/", 1)[1]]["properties"]["type"]["const"] == tag
