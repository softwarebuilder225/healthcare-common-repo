import os
import httpx
import json
import logging
import time  # Added import for time.time()
from typing import Dict, Any, Optional, List
from urllib.parse import urlencode
from abc import ABC, abstractmethod

from fastapi import Request
from common.utils.config_settings   import get_settings

# Set up logging
logger = logging.getLogger(__name__)
settings = get_settings()


# List of supported OAuth providers
SUPPORTED_PROVIDERS = ["google", "github", "facebook"]

class OAuthConfig(ABC):
    """Base class for OAuth provider configurations"""
    
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str, scopes: List[str]):
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.scopes = scopes
    
    @abstractmethod
    def get_authorization_url(self, state: str) -> str:
        """Generate authorization URL for OAuth flow"""
        pass
    
    @abstractmethod
    async def exchange_code(self, code: str, request: Request) -> Dict[str, Any]:
        """Exchange authorization code for access token"""
        pass
    
    @abstractmethod
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """Get user information from OAuth provider"""
        pass


class GoogleOAuthConfig(OAuthConfig):
    """Google OAuth configuration"""
    
    def __init__(self):
        super().__init__(
            client_id       =   settings.GOOGLE_CLIENT_ID,
            client_secret   =   settings.GOOGLE_CLIENT_SECRET,
            redirect_uri    =   settings.GOOGLE_REDIRECT_URI,
            scopes          =   settings.GOOGLE_OAUTH2_SCOPE
        )
        self.auth_url       =   settings.GOOGLE_OAUTH2_URL
        self.token_url      =   settings.GOOGLE_OAUTH2_TOKEN_URL
        self.userinfo_url   =   settings.GOOGLE_OAUTH2_USERINFO_URL


    def get_authorization_url(self, state: str) -> str:
        """Generate Google authorization URL"""
        params = {
            "client_id"     : self.client_id,
            "redirect_uri"  : self.redirect_uri,
            "response_type" : "code",
            "scope"         : " ".join(self.scopes),
            "state"         : state,
            "access_type"   : "offline",  # For refresh token
            "prompt"        : "consent"  # Forces consent screen
        }
        return f"{self.auth_url}?{urlencode(params)}"
    
    async def exchange_code(self, code: str, request: Request) -> Dict[str, Any]:
        """Exchange authorization code for tokens"""
        data = {
            "client_id"     : self.client_id,
            "client_secret" : self.client_secret,
            "code"          : code,
            "redirect_uri"  : self.redirect_uri,
            "grant_type"    : "authorization_code"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(self.token_url, data=data)
            
        if response.status_code != 200:
            logger.error(f"Google OAuth token error: {response.text}")
            raise ValueError(f"Failed to exchange code: {response.text}")
            
        tokens = response.json()
        # Add expires_at if only expires_in is provided
        if "expires_in" in tokens and "expires_at" not in tokens:
            tokens["expires_at"] = int(time.time() + tokens["expires_in"])
            
        return tokens
    
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """Get Google user information"""
        headers = {"Authorization": f"Bearer {access_token}"}
        
        async with httpx.AsyncClient() as client:
            response = await client.get(self.userinfo_url, headers=headers)
            
        if response.status_code != 200:
            logger.error(f"Google user info error: {response.text}")
            raise ValueError(f"Failed to get user info: {response.text}")
            
        user_info = response.json()
        
        # Map to standard fields
        return {
            "provider_account_id"   : user_info["sub"],
            "email"                 : user_info.get("email"),
            "email_verified"        : user_info.get("email_verified", False),
            "name"                  : user_info.get("name"),
            "picture"               : user_info.get("picture")
        }


class GitHubOAuthConfig(OAuthConfig):
    """GitHub OAuth configuration"""
    
    def __init__(self):
        super().__init__(
            client_id=os.getenv("GITHUB_CLIENT_ID", ""),
            client_secret=os.getenv("GITHUB_CLIENT_SECRET", ""),
            redirect_uri=os.getenv("GITHUB_REDIRECT_URI", ""),
            scopes=["user:email"]
        )
        self.auth_url = "https://github.com/login/oauth/authorize"
        self.token_url = "https://github.com/login/oauth/access_token"
        self.userinfo_url = "https://api.github.com/user"
        
    def get_authorization_url(self, state: str) -> str:
        """Generate GitHub authorization URL"""
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(self.scopes),
            "state": state
        }
        return f"{self.auth_url}?{urlencode(params)}"
    
    async def exchange_code(self, code: str, request: Request) -> Dict[str, Any]:
        """Exchange authorization code for tokens"""
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "redirect_uri": self.redirect_uri
        }
        
        headers = {"Accept": "application/json"}
        
        async with httpx.AsyncClient() as client:
            response = await client.post(self.token_url, json=data, headers=headers)
            
        if response.status_code != 200:
            logger.error(f"GitHub OAuth token error: {response.text}")
            raise ValueError(f"Failed to exchange code: {response.text}")
            
        tokens = response.json()
        # GitHub doesn't include expires_at, we'll set a default
        if "access_token" in tokens and "expires_at" not in tokens:
            # Default to 8 hours expiration
            tokens["expires_at"] = int(time.time() + 28800)
            
        return tokens
    
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """Get GitHub user information"""
        headers = {
            "Authorization": f"token {access_token}",
            "Accept": "application/json"
        }
        
        async with httpx.AsyncClient() as client:
            # Get user profile
            response = await client.get(self.userinfo_url, headers=headers)
            
            if response.status_code != 200:
                logger.error(f"GitHub user info error: {response.text}")
                raise ValueError(f"Failed to get user info: {response.text}")
                
            user_info = response.json()
            
            # GitHub doesn't include email if it's private, get emails separately
            if not user_info.get("email"):
                emails_response = await client.get(f"{self.userinfo_url}/emails", headers=headers)
                
                if emails_response.status_code == 200:
                    emails = emails_response.json()
                    # Find primary email
                    primary_email = next((email for email in emails if email.get("primary")), None)
                    if primary_email:
                        user_info["email"] = primary_email["email"]
                        user_info["email_verified"] = primary_email["verified"]
        
        # Map to standard fields
        return {
            "provider_account_id": str(user_info["id"]),
            "email": user_info.get("email"),
            "email_verified": user_info.get("email_verified", False),
            "name": user_info.get("name") or user_info.get("login"),
            "picture": user_info.get("avatar_url")
        }


class FacebookOAuthConfig(OAuthConfig):
    """Facebook OAuth configuration"""
    
    def __init__(self):
        super().__init__(
            client_id=os.getenv("FACEBOOK_CLIENT_ID", ""),
            client_secret=os.getenv("FACEBOOK_CLIENT_SECRET", ""),
            redirect_uri=os.getenv("FACEBOOK_REDIRECT_URI", ""),
            scopes=["email", "public_profile"]
        )
        self.auth_url = "https://www.facebook.com/v19.0/dialog/oauth"
        self.token_url = "https://graph.facebook.com/v19.0/oauth/access_token"
        self.userinfo_url = "https://graph.facebook.com/v19.0/me"
        
    def get_authorization_url(self, state: str) -> str:
        """Generate Facebook authorization URL"""
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": ",".join(self.scopes),
            "state": state
        }
        return f"{self.auth_url}?{urlencode(params)}"
    
    async def exchange_code(self, code: str, request: Request) -> Dict[str, Any]:
        """Exchange authorization code for tokens"""
        params = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "redirect_uri": self.redirect_uri
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(self.token_url, params=params)
            
        if response.status_code != 200:
            logger.error(f"Facebook OAuth token error: {response.text}")
            raise ValueError(f"Failed to exchange code: {response.text}")
            
        tokens = response.json()
        # Facebook provides expires_in, convert to expires_at
        if "expires_in" in tokens and "expires_at" not in tokens:
            tokens["expires_at"] = int(time.time() + tokens["expires_in"])
            
        return tokens
    
    async def get_user_info(self, access_token: str) -> Dict[str, Any]:
        """Get Facebook user information"""
        # Request fields we want to retrieve
        params = {
            "fields": "id,name,email,picture.type(large)",
            "access_token": access_token
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(self.userinfo_url, params=params)
            
        if response.status_code != 200:
            logger.error(f"Facebook user info error: {response.text}")
            raise ValueError(f"Failed to get user info: {response.text}")
            
        user_info = response.json()
        
        # Extract picture URL from nested structure if available
        picture_url = None
        if user_info.get("picture", {}).get("data", {}).get("url"):
            picture_url = user_info["picture"]["data"]["url"]
        
        # Map to standard fields
        # Note: Facebook doesn't provide email_verified flag, assume true if email exists
        return {
            "provider_account_id": user_info["id"],
            "email": user_info.get("email"),
            "email_verified": bool(user_info.get("email")),  # Facebook doesn't provide this, assume true if email exists
            "name": user_info.get("name"),
            "picture": picture_url
        }


def get_oauth_config(provider: str) -> Optional[OAuthConfig]:
    """Get OAuth configuration for specified provider"""
    if provider == "google":
        return GoogleOAuthConfig()
    elif provider == "github":
        return GitHubOAuthConfig()
    elif provider == "facebook":
        return FacebookOAuthConfig()
    # Add more providers as needed
    return None