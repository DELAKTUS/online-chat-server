from sqlalchemy import event, select

from app.models.user_session import UserSession


async def test_resolving_a_session_writes_nothing(signed_in_client, db):
    expires_before = await db.scalar(select(UserSession.expires_at))
    statements: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement.lstrip().upper())

    connection = db.bind.sync_connection
    event.listen(connection, "before_cursor_execute", record)
    try:
        response = await signed_in_client.get("/api/v1/users/me")
    finally:
        event.remove(connection, "before_cursor_execute", record)

    assert response.status_code == 200
    assert any(statement.startswith("SELECT") for statement in statements)
    assert not any(statement.startswith(("INSERT", "UPDATE", "DELETE")) for statement in statements)
    assert await db.scalar(select(UserSession.expires_at)) == expires_before
