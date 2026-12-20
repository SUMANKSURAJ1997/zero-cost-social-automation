"""Google Drive API v3 client for listing, sharing, downloading, and deleting videos."""

import io
from pathlib import Path
from typing import Any, Dict, List, Optional

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

from clients.google_auth import DRIVE_SCOPES, load_credentials


class DriveClient:
    """Wrapper around Google Drive v3 API."""

    def __init__(self) -> None:
        creds = load_credentials(
            scopes=DRIVE_SCOPES,
            token_file_env="GOOGLE_DRIVE_TOKEN_FILE",
            token_json_env="GOOGLE_DRIVE_TOKEN_JSON",
        )
        self.service = build("drive", "v3", credentials=creds)

    def list_videos(
        self, folder_id: str, page_size: int = 20
    ) -> List[Dict[str, Any]]:
        """List non-trashed video files in a Drive folder, oldest first."""
        query = (
            f"'{folder_id}' in parents and trashed = false "
            "and mimeType contains 'video/'"
        )
        response = (
            self.service.files()
            .list(
                q=query,
                fields="files(id, name, mimeType, size)",
                orderBy="createdTime asc",
                pageSize=page_size,
            )
            .execute()
        )
        return response.get("files", [])

    def share_public_read(self, file_id: str) -> str:
        """Grant public anyone-with-link read access and return direct download URL."""
        self.service.permissions().create(
            fileId=file_id,
            body={"type": "anyone", "role": "reader"},
            fields="id",
        ).execute()
        return f"https://drive.google.com/uc?export=download&id={file_id}"

    def download_file(self, file_id: str, dest_path: Path) -> Path:
        """Download a Drive file to a local path for direct upload."""
        request = self.service.files().get_media(fileId=file_id)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        with io.FileIO(dest_path, "wb") as fh:
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                _, done = downloader.next_chunk()
        return dest_path

    def delete_file(self, file_id: str) -> None:
        """Permanently delete a file from Google Drive."""
        self.service.files().delete(fileId=file_id).execute()

    def upsert_file(self, local_path: Path, mime_type: str) -> Dict[str, Any]:
        """Create or update a file by name in Google Drive root and return its metadata."""
        safe_name = local_path.name.replace("'", "\\'")
        query = f"name = '{safe_name}' and trashed = false"
        existing = (
            self.service.files()
            .list(q=query, fields="files(id, name)", pageSize=1)
            .execute()
            .get("files", [])
        )
        media = MediaFileUpload(str(local_path), mimetype=mime_type, resumable=False)
        if existing:
            file_id = existing[0]["id"]
            return (
                self.service.files()
                .update(
                    fileId=file_id,
                    media_body=media,
                    fields="id, name, webViewLink",
                )
                .execute()
            )
        return (
            self.service.files()
            .create(
                body={"name": local_path.name},
                media_body=media,
                fields="id, name, webViewLink",
            )
            .execute()
        )


def pick_video_under_limit(
    files: List[Dict[str, Any]], max_bytes: Optional[int] = None
) -> Optional[Dict[str, Any]]:
    """Return the first video under max_bytes, or the first file if none match."""
    if not files:
        return None
    if max_bytes is None:
        return files[0]
    for item in files:
        if int(item.get("size", 0)) < max_bytes:
            return item
    return files[0]
