"""
Zoom API Client

Handles OAuth authentication and transcript retrieval from Zoom's API.
Uses Server-to-Server OAuth for automated/unattended access.

Security:
- Tokens refreshed automatically (no long-lived tokens stored)
- Credentials loaded from environment
- Minimal scope: recording:read

Author: Generated for Gallup AI Governance
"""

import base64
import logging
import time
from typing import Optional
from urllib.parse import quote

import requests

logger = logging.getLogger("zoom_client")


class ZoomAuthError(Exception):
    """Raised when Zoom authentication fails."""
    pass


class ZoomAPIError(Exception):
    """Raised when Zoom API call fails."""
    pass


class ZoomClient:
    """
    Zoom API client with Server-to-Server OAuth.
    
    Server-to-Server OAuth is preferred for automated systems:
    - No user interaction required
    - Tokens are short-lived (1 hour)
    - Scoped to specific account
    
    Required Zoom Marketplace app settings:
    - App Type: Server-to-Server OAuth
    - Scopes: recording:read, user:read (for host info)
    """
    
    OAUTH_TOKEN_URL = "https://zoom.us/oauth/token"
    API_BASE_URL = "https://api.zoom.us/v2"
    
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        account_id: str
    ):
        """
        Initialize Zoom client.
        
        Args:
            client_id: OAuth client ID from Zoom Marketplace app
            client_secret: OAuth client secret from Zoom Marketplace app
            account_id: Zoom account ID for Server-to-Server OAuth
        """
        self.client_id = client_id
        self.client_secret = client_secret
        self.account_id = account_id
        
        # Token cache
        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0
    
    def _get_access_token(self) -> str:
        """
        Get valid access token, refreshing if needed.
        
        Server-to-Server OAuth uses account_credentials grant type.
        
        Returns:
            Valid access token
            
        Raises:
            ZoomAuthError: If authentication fails
        """
        # Check if cached token is still valid (with 60s buffer)
        if self._access_token and time.time() < (self._token_expires_at - 60):
            return self._access_token
        
        logger.info("Refreshing Zoom access token")
        
        # Build authorization header
        credentials = f"{self.client_id}:{self.client_secret}"
        auth_header = base64.b64encode(credentials.encode()).decode()
        
        try:
            response = requests.post(
                self.OAUTH_TOKEN_URL,
                headers={
                    "Authorization": f"Basic {auth_header}",
                    "Content-Type": "application/x-www-form-urlencoded"
                },
                data={
                    "grant_type": "account_credentials",
                    "account_id": self.account_id
                },
                timeout=30
            )
            
            if response.status_code != 200:
                logger.error(f"OAuth token request failed: {response.status_code}")
                logger.error(f"Response: {response.text}")
                raise ZoomAuthError(f"Token request failed: {response.status_code}")
            
            token_data = response.json()
            self._access_token = token_data["access_token"]
            self._token_expires_at = time.time() + token_data.get("expires_in", 3600)
            
            logger.info("Zoom access token refreshed successfully")
            return self._access_token
            
        except requests.RequestException as e:
            logger.error(f"OAuth request error: {e}")
            raise ZoomAuthError(f"Token request error: {e}")
    
    def _api_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[dict] = None,
        **kwargs
    ) -> requests.Response:
        """
        Make authenticated API request.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint (e.g., /meetings/{id}/recordings)
            params: Query parameters
            **kwargs: Additional arguments passed to requests
            
        Returns:
            Response object
            
        Raises:
            ZoomAPIError: If API call fails
        """
        token = self._get_access_token()
        
        url = f"{self.API_BASE_URL}{endpoint}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        try:
            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                timeout=60,
                **kwargs
            )
            
            if response.status_code >= 400:
                logger.error(f"API request failed: {method} {endpoint}")
                logger.error(f"Status: {response.status_code}, Response: {response.text}")
                raise ZoomAPIError(f"API error {response.status_code}: {response.text}")
            
            return response
            
        except requests.RequestException as e:
            logger.error(f"API request error: {e}")
            raise ZoomAPIError(f"Request error: {e}")
    
    def get_recording_files(self, meeting_uuid: str) -> dict:
        """
        Get recording files for a meeting.
        
        Args:
            meeting_uuid: Meeting UUID (double-encoded if contains / or //)
            
        Returns:
            Recording metadata including file list
        """
        # Double-encode UUID if it contains / or //
        if "/" in meeting_uuid:
            meeting_uuid = quote(quote(meeting_uuid, safe=''), safe='')
        
        response = self._api_request("GET", f"/meetings/{meeting_uuid}/recordings")
        return response.json()
    
    def fetch_transcript(
        self,
        meeting_uuid: str,
        download_url: Optional[str] = None
    ) -> Optional[str]:
        """
        Fetch transcript text for a meeting.
        
        Args:
            meeting_uuid: Meeting UUID
            download_url: Direct download URL (from webhook payload)
            
        Returns:
            Transcript text, or None if not available
        """
        try:
            # If we have a direct download URL, use it
            if download_url:
                return self._download_transcript(download_url)
            
            # Otherwise, fetch recording info and find transcript
            recordings = self.get_recording_files(meeting_uuid)
            
            for rf in recordings.get("recording_files", []):
                if rf.get("file_type") == "TRANSCRIPT":
                    return self._download_transcript(rf["download_url"])
            
            logger.warning(f"No transcript found for meeting {meeting_uuid}")
            return None
            
        except Exception as e:
            logger.error(f"Error fetching transcript: {e}")
            return None
    
    def _download_transcript(self, download_url: str) -> Optional[str]:
        """
        Download transcript file from Zoom.
        
        The download URL requires authentication via access token.
        
        Args:
            download_url: Zoom download URL
            
        Returns:
            Transcript text content
        """
        token = self._get_access_token()
        
        # Add access token to URL
        separator = "&" if "?" in download_url else "?"
        auth_url = f"{download_url}{separator}access_token={token}"
        
        try:
            response = requests.get(auth_url, timeout=120)
            
            if response.status_code != 200:
                logger.error(f"Transcript download failed: {response.status_code}")
                return None
            
            content = response.text
            
            # Zoom transcripts are in VTT format - convert to plain text
            if content.startswith("WEBVTT"):
                content = self._vtt_to_text(content)
            
            return content
            
        except requests.RequestException as e:
            logger.error(f"Transcript download error: {e}")
            return None
    
    def _vtt_to_text(self, vtt_content: str) -> str:
        """
        Convert VTT (WebVTT) transcript to plain text.
        
        VTT format:
        WEBVTT
        
        00:00:00.000 --> 00:00:03.000
        Speaker Name: Hello everyone
        
        Args:
            vtt_content: Raw VTT file content
            
        Returns:
            Plain text transcript with speaker names
        """
        lines = vtt_content.strip().split('\n')
        text_lines = []
        current_speaker = None
        
        for line in lines:
            line = line.strip()
            
            # Skip VTT header and timing lines
            if not line or line == "WEBVTT" or "-->" in line:
                continue
            
            # Skip NOTE lines
            if line.startswith("NOTE"):
                continue
            
            # Skip numeric cue identifiers
            if line.isdigit():
                continue
            
            # Extract speaker and text
            if ":" in line and not line.startswith("http"):
                # Has speaker prefix
                parts = line.split(":", 1)
                speaker = parts[0].strip()
                text = parts[1].strip() if len(parts) > 1 else ""
                
                if speaker != current_speaker:
                    current_speaker = speaker
                    text_lines.append(f"\n{speaker}: {text}")
                else:
                    text_lines.append(text)
            else:
                # Continuation of previous line
                text_lines.append(line)
        
        return " ".join(text_lines).strip()
    
    def get_meeting_details(self, meeting_id: str) -> dict:
        """
        Get meeting details including participants.
        
        Args:
            meeting_id: Meeting ID
            
        Returns:
            Meeting details
        """
        response = self._api_request("GET", f"/meetings/{meeting_id}")
        return response.json()
    
    def get_meeting_participants(self, meeting_uuid: str) -> list[dict]:
        """
        Get list of participants from a past meeting.
        
        Args:
            meeting_uuid: Meeting UUID (past meeting)
            
        Returns:
            List of participant records
        """
        # Double-encode UUID if needed
        if "/" in meeting_uuid:
            meeting_uuid = quote(quote(meeting_uuid, safe=''), safe='')
        
        response = self._api_request(
            "GET",
            f"/past_meetings/{meeting_uuid}/participants"
        )
        return response.json().get("participants", [])


# =============================================================================
# Test / Demo
# =============================================================================

def test_client():
    """Test the Zoom client with environment credentials."""
    import os
    
    client_id = os.environ.get("ZOOM_CLIENT_ID")
    client_secret = os.environ.get("ZOOM_CLIENT_SECRET")
    account_id = os.environ.get("ZOOM_ACCOUNT_ID")
    
    if not all([client_id, client_secret, account_id]):
        print("Set ZOOM_CLIENT_ID, ZOOM_CLIENT_SECRET, ZOOM_ACCOUNT_ID to test")
        return
    
    client = ZoomClient(client_id, client_secret, account_id)
    
    # Test token retrieval
    token = client._get_access_token()
    print(f"Got access token: {token[:20]}...")
    
    print("\nZoom client working correctly!")


if __name__ == "__main__":
    test_client()
