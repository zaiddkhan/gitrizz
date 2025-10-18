# oauth_service.py
from typing_extensions import Any, Dict
import httpx
from config.settings import settings

GITHUB_API_URL = "https://api.github.com/user"

class OAuthService:
    def __init__(self):
        self.client_id = settings.github_client_id
        self.client_secret = settings.github_client_secret
        self.redirect_uri = settings.github_api_url

    async def get_access_token(self, code: str) -> str:
        """
        Exchange the authorization code for an access token from GitHub.
        """
        token_url = "https://github.com/login/oauth/access_token"
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "redirect_uri": self.redirect_uri,
        }
        headers = {"Accept": "application/json"}

        async with httpx.AsyncClient() as client:
            response = await client.post(token_url, data=payload, headers=headers)

        if response.status_code != 200:
            raise ValueError("GitHub authentication failed")

        return response.json().get("access_token")

    async def get_user_data(self, access_token: str) -> Dict[str,Any]:
        """
        Use the access token to fetch the user data from GitHub.
        """
        async with httpx.AsyncClient() as client:
            response = await client.get(
                GITHUB_API_URL, headers={"Authorization": f"Bearer {access_token}"}
            )

        if response.status_code != 200:
            raise ValueError("Failed to fetch GitHub user data")

        return response.json()
