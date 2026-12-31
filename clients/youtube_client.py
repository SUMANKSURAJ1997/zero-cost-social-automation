"""YouTube Data API v3 client for uploading videos."""

from pathlib import Path
from typing import Any, Dict, List, Optional

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from clients.google_auth import YOUTUBE_SCOPES, load_credentials


class YouTubeClient:
    """Wrapper around YouTube Data API v3."""

    def __init__(self, token_file_env: str, token_json_env: str) -> None:
        creds = load_credentials(
            scopes=YOUTUBE_SCOPES,
            token_file_env=token_file_env,
            token_json_env=token_json_env,
        )
        self.service = build("youtube", "v3", credentials=creds)

    def upload_video(
        self,
        file_path: Path,
        title: str,
        description: str,
        tags: Optional[List[str]] = None,
        privacy_status: str = "private",
        default_language: str = "en",
        category_id: str = "27",
        publish_at_utc: Optional[str] = None,
        contains_synthetic_media: bool = False,
        notify_subscribers: bool = True,
        expected_channel_id: Optional[str] = None,
        approve_public: bool = False,
    ) -> Dict[str, Any]:
        """Upload a local video file to YouTube as Private first unless explicitly approved."""
        snippet: Dict[str, Any] = {
            "title": title[:100],
            "description": description[:5000],
            "defaultLanguage": default_language,
            "defaultAudioLanguage": default_language,
            "categoryId": str(category_id),
        }
        if tags:
            snippet["tags"] = tags[:15]

        # Safety gate: never schedule or publish publicly unless approve_public=True.
        effective_publish_at = publish_at_utc if approve_public else None
        effective_privacy = (
            "private"
            if (not approve_public or effective_publish_at)
            else privacy_status
        )
        status: Dict[str, Any] = {
            "privacyStatus": effective_privacy,
            "selfDeclaredMadeForKids": False,
        }
        if effective_publish_at:
            status["publishAt"] = effective_publish_at
        if contains_synthetic_media:
            status["containsSyntheticMedia"] = True

        body = {"snippet": snippet, "status": status}
        media = MediaFileUpload(
            str(file_path), chunksize=8 * 1024 * 1024, resumable=True
        )
        request = self.service.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
            notifySubscribers=notify_subscribers,
        )

        response = None
        while response is None:
            _, response = request.next_chunk()

        actual_cid = str((response.get("snippet") or {}).get("channelId") or "").strip()
        if expected_channel_id and actual_cid and actual_cid != expected_channel_id:
            raise RuntimeError(
                f"Account Mix-up Guard: uploaded to '{actual_cid}', expected '{expected_channel_id}'!"
            )
        return response

    def set_thumbnail(self, video_id: str, thumbnail_path: Path) -> Dict[str, Any]:
        """Upload a custom thumbnail (< 2 MB) for a YouTube video."""
        media = MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg")
        return self.service.thumbnails().set(videoId=video_id, media_body=media).execute()
