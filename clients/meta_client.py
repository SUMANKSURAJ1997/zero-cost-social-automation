"""Meta Graph API v21.0 client for Facebook Pages and Instagram Business."""

import os
import time
from typing import Any, Dict, Optional

import requests

GRAPH_BASE = "https://graph.facebook.com/v21.0"


class MetaClient:
    """Client for Facebook Pages and Instagram Business publishing."""

    def __init__(self, access_token: Optional[str] = None) -> None:
        token = (access_token or os.getenv("META_ACCESS_TOKEN", "")).strip()
        if not token:
            raise RuntimeError(
                "META_ACCESS_TOKEN is not set. Add it to .env or GitHub Secrets."
            )
        self.access_token = token
        self._page_tokens: Dict[str, str] = {}

    def _get_page_token(self, page_id: str) -> str:
        """Fetch and cache the Page Access Token for a Facebook Page."""
        if page_id in self._page_tokens:
            return self._page_tokens[page_id]
        resp = requests.get(
            f"{GRAPH_BASE}/{page_id}",
            params={"fields": "access_token", "access_token": self.access_token},
            timeout=30,
        )
        if resp.ok and resp.json().get("access_token"):
            self._page_tokens[page_id] = resp.json()["access_token"]
            return self._page_tokens[page_id]
        return self.access_token

    @staticmethod
    def _raise_for_graph_error(resp: requests.Response) -> Dict[str, Any]:
        data = resp.json() if resp.content else {}
        if not resp.ok or "error" in data:
            raise RuntimeError(f"Meta Graph API error ({resp.status_code}): {data}")
        return data

    def post_facebook_text(self, page_id: str, message: str) -> Dict[str, Any]:
        """Publish a text post to a Facebook Page."""
        token = self._get_page_token(page_id)
        resp = requests.post(
            f"{GRAPH_BASE}/{page_id}/feed",
            data={"message": message, "access_token": token},
            timeout=30,
        )
        return self._raise_for_graph_error(resp)

    def post_facebook_link(
        self, page_id: str, message: str, link_url: str
    ) -> Dict[str, Any]:
        """Publish a link post (e.g. YouTube video) to a Facebook Page."""
        token = self._get_page_token(page_id)
        resp = requests.post(
            f"{GRAPH_BASE}/{page_id}/feed",
            data={"message": message, "link": link_url, "access_token": token},
            timeout=30,
        )
        return self._raise_for_graph_error(resp)

    def post_facebook_photo(
        self, page_id: str, image_url: str, caption: str
    ) -> Dict[str, Any]:
        """Publish a photo post by URL to a Facebook Page."""
        token = self._get_page_token(page_id)
        resp = requests.post(
            f"{GRAPH_BASE}/{page_id}/photos",
            data={"url": image_url, "caption": caption, "access_token": token},
            timeout=60,
        )
        return self._raise_for_graph_error(resp)

    def post_facebook_video(
        self, page_id: str, video_url: str, title: str, description: str
    ) -> Dict[str, Any]:
        """Publish a video by public URL to a Facebook Page."""
        token = self._get_page_token(page_id)
        resp = requests.post(
            f"{GRAPH_BASE}/{page_id}/videos",
            data={
                "file_url": video_url,
                "title": title,
                "description": description,
                "access_token": token,
            },
            timeout=120,
        )
        return self._raise_for_graph_error(resp)

    def post_facebook_video_file(
        self, page_id: str, video_path: Any, title: str, description: str
    ) -> Dict[str, Any]:
        """Upload and publish a local video file directly to a Facebook Page."""
        token = self._get_page_token(page_id)
        with open(video_path, "rb") as fh:
            resp = requests.post(
                f"https://graph-video.facebook.com/v21.0/{page_id}/videos",
                data={
                    "title": title,
                    "description": description,
                    "access_token": token,
                },
                files={"source": fh},
                timeout=300,
            )
        return self._raise_for_graph_error(resp)

    def _wait_for_ig_container(
        self, creation_id: str, max_wait_sec: int = 180
    ) -> None:
        """Poll Instagram media container until FINISHED."""
        deadline = time.time() + max_wait_sec
        while time.time() < deadline:
            resp = requests.get(
                f"{GRAPH_BASE}/{creation_id}",
                params={"fields": "status_code", "access_token": self.access_token},
                timeout=30,
            )
            data = self._raise_for_graph_error(resp)
            status = data.get("status_code")
            if status == "FINISHED":
                return
            if status == "ERROR":
                raise RuntimeError(f"Instagram media container failed: {data}")
            time.sleep(5)
        raise TimeoutError(
            f"Instagram container {creation_id} did not finish in {max_wait_sec}s"
        )

    def post_instagram_photo(
        self, ig_user_id: str, image_url: str, caption: str
    ) -> Dict[str, Any]:
        """Publish an image post to an Instagram Business account."""
        create_resp = requests.post(
            f"{GRAPH_BASE}/{ig_user_id}/media",
            data={
                "image_url": image_url,
                "caption": caption,
                "access_token": self.access_token,
            },
            timeout=60,
        )
        creation_id = self._raise_for_graph_error(create_resp)["id"]
        self._wait_for_ig_container(creation_id)

        pub_resp = requests.post(
            f"{GRAPH_BASE}/{ig_user_id}/media_publish",
            data={"creation_id": creation_id, "access_token": self.access_token},
            timeout=60,
        )
        return self._raise_for_graph_error(pub_resp)

    def post_instagram_reel(
        self, ig_user_id: str, video_url: str, caption: str
    ) -> Dict[str, Any]:
        """Publish a Reel to an Instagram Business account."""
        create_resp = requests.post(
            f"{GRAPH_BASE}/{ig_user_id}/media",
            data={
                "media_type": "REELS",
                "video_url": video_url,
                "caption": caption,
                "access_token": self.access_token,
            },
            timeout=60,
        )
        creation_id = self._raise_for_graph_error(create_resp)["id"]
        self._wait_for_ig_container(creation_id, max_wait_sec=240)

        pub_resp = requests.post(
            f"{GRAPH_BASE}/{ig_user_id}/media_publish",
            data={"creation_id": creation_id, "access_token": self.access_token},
            timeout=60,
        )
        return self._raise_for_graph_error(pub_resp)
