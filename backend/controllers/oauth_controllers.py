# controllers.py
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse
from services.oauth_service import OAuthService
from fastapi import status
import logging

# Initialize the OAuth service
oauth_service = OAuthService()

router = APIRouter()

@router.get("/auth/login")
async def login():
    """
    Redirect user to GitHub OAuth authorization page.
    """
    github_authorization_url = (
        f"https://github.com/login/oauth/authorize"
        f"?client_id={oauth_service.client_id}&redirect_uri={oauth_service.redirect_uri}&scope=read:user"
    )
    return RedirectResponse(github_authorization_url)


@router.get("/auth/callback")
async def auth_callback(code: str):
    """
    Handle GitHub OAuth callback. Exchange code for access token and fetch user info.
    """
    try:
        # Step 1: Get the access token
        access_token = await oauth_service.get_access_token(code)

        # Step 2: Get user data using the access token
        user_data = await oauth_service.get_user_data(access_token)

        return user_data
    except ValueError as e:
        logging.error(f"Error during GitHub OAuth process: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="GitHub authentication failed or user data fetch failed",
        )
