import httpx
from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel
from models.agent import ProfileUpdateRequest
from models.user import TokenResponse, UserResponse
from services.google import verify_google_token
from services.jwt import create_access_token, get_current_user
from database import get_supabase
from config import settings
from datetime import datetime, timezone

# Every endpoint in this file begins with `/auth`.
router = APIRouter(prefix="/auth", tags=["auth"])


class GoogleLoginRequest(BaseModel):
    """Body of the sign-in request; sending the token in the body keeps it out of server logs and URLs."""
    token: str


@router.post("/google", response_model=TokenResponse)
async def google_login(body: GoogleLoginRequest | None = None, token: str | None = None):
    """Sign in with Google, creating a database user the first time they visit."""
    # The query-string form is still accepted so older clients keep working.
    google_token = body.token if body else token
    if not google_token:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="A Google credential is required.")
    try:
        google_user = await verify_google_token(google_token)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
        )

    # Refuse accounts outside the allowlist before anything is stored about them.
    if not settings.email_allowed(google_user["email"]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is not allowed to use this app.")

    # Use the shared database connection to look up or create the user.
    supabase = get_supabase()

    try:
        existing = supabase.table("users").select("*").eq("google_id", google_user["google_id"]).execute()

        if existing.data:
            user_data = existing.data[0]
        else:
            new_user = {
                "email": google_user["email"],
                "name": google_user["name"],
                "avatar": google_user["avatar"],
                "google_id": google_user["google_id"],
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            result = supabase.table("users").insert(new_user).execute()
            user_data = result.data[0]
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="User database is unavailable. Check SUPABASE_URL and SUPABASE_KEY.",
        ) from error

    # Give the browser a short-lived token it can use for later protected requests.
    access_token = create_access_token({"user_id": user_data["id"]})

    return TokenResponse(
        access_token=access_token,
        user=UserResponse(
            id=user_data["id"],
            email=user_data["email"],
            name=user_data["name"],
            avatar=user_data.get("avatar"),
            created_at=user_data["created_at"],
        ),
    )


def _to_response(user: dict) -> UserResponse:
    return UserResponse(
        id=user["id"],
        email=user["email"],
        name=user["name"],
        avatar=user.get("avatar"),
        created_at=user["created_at"],
    )


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_user)):
    """Return the profile of the user whose token FastAPI has already checked."""
    return _to_response(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(payload: ProfileUpdateRequest, current_user: dict = Depends(get_current_user)):
    """Change the signed-in user's display name (email and avatar come from Google and cannot be edited)."""
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Name cannot be empty.")
    try:
        updated = get_supabase().table("users").update({"name": name}).eq("id", current_user["id"]).execute().data
    except httpx.HTTPError as error:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="User database is unavailable.") from error
    return _to_response(updated[0] if updated else {**current_user, "name": name})
