from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    attachments,
    auth,
    chats,
    friend_requests,
    friends,
    invitations,
    messages,
    presence,
    rooms,
    sessions,
    user_bans,
    users,
)

api_router = APIRouter()
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(attachments.router, prefix="/attachments", tags=["attachments"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(chats.router, prefix="/chats", tags=["chats"])
api_router.include_router(
    friend_requests.router, prefix="/friend-requests", tags=["friend-requests"]
)
api_router.include_router(friends.router, prefix="/friends", tags=["friends"])
api_router.include_router(invitations.router, prefix="/invitations", tags=["invitations"])
api_router.include_router(messages.router, prefix="/chats", tags=["messages"])
api_router.include_router(presence.router, prefix="/presence", tags=["presence"])
api_router.include_router(rooms.router, prefix="/rooms", tags=["rooms"])
api_router.include_router(sessions.router, prefix="/sessions", tags=["sessions"])
api_router.include_router(user_bans.router, prefix="/user-bans", tags=["user-bans"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
