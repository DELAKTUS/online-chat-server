from app.main import app


def test_server_event_union_published():
    schemas = app.openapi()["components"]["schemas"]
    union = schemas["ServerEvent"]
    names = {"MessageCreated", "MemberJoined", "MemberLeft", "MembershipRevoked"}

    assert union["discriminator"]["propertyName"] == "type"
    assert {ref["$ref"].rsplit("/", 1)[1] for ref in union["oneOf"]} == names
    for tag, ref in union["discriminator"]["mapping"].items():
        assert schemas[ref.rsplit("/", 1)[1]]["properties"]["type"]["const"] == tag
