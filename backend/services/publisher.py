"""
backend/services/publisher.py - Real + Mock OAuth Publishing Adapter
====================================================================
Publishes posts to LinkedIn or Twitter/X when OAuth access tokens are
configured, and runs in transparent mock mode otherwise. Records every
attempt in `publish_logs` and creates user notifications.
"""

import os
from typing import Any, Dict, Tuple

import httpx

from config import LINKEDIN_CLIENT_ID, X_CLIENT_ID
from backend.core.logging_config import get_logger
from backend.database import add_notification, add_publish_log

logger = get_logger("services.publisher")


def get_oauth_status(settings: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Return OAuth readiness & mock-mode status for LinkedIn and X."""
    linkedin_token = os.getenv("LINKEDIN_ACCESS_TOKEN", "")
    x_token = os.getenv("X_ACCESS_TOKEN", "")
    return {
        "linkedin": {
            "configured": bool(LINKEDIN_CLIENT_ID and linkedin_token),
            "connected": bool((settings or {}).get("linkedin_connected")) or bool(linkedin_token),
            "mode": "live" if linkedin_token else "mock",
        },
        "x": {
            "configured": bool(X_CLIENT_ID and x_token),
            "connected": bool((settings or {}).get("x_connected")) or bool(x_token),
            "mode": "live" if x_token else "mock",
        },
    }


def dispatch_to_platform(
    post: Dict[str, Any],
    attempt: int = 1,
) -> Tuple[bool, str, str]:
    """
    Dispatch a post to its target platform.
    Returns (success, mode_status, detail_message).
    """
    platform = post.get("platform", "LinkedIn")
    user_id = post.get("user_id")
    post_id = post["id"]
    caption = (post.get("caption") or "").strip()
    hashtags = (post.get("hashtags") or "").strip()
    cta = (post.get("call_to_action") or "").strip()

    if not caption:
        detail = "Cannot publish post with empty caption."
        add_publish_log(post_id, user_id, platform, "failed", detail, attempt=attempt)
        return False, "failed", detail

    full_text = "\n\n".join(part for part in [caption, cta, hashtags] if part)

    # Attempt real LinkedIn publish if token present
    linkedin_token = os.getenv("LINKEDIN_ACCESS_TOKEN", "")
    linkedin_author = os.getenv("LINKEDIN_AUTHOR_URN", "")
    if platform in ("LinkedIn", "All Platforms") and linkedin_token and linkedin_author:
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(
                    "https://api.linkedin.com/v2/ugcPosts",
                    headers={
                        "Authorization": f"Bearer {linkedin_token}",
                        "X-Restli-Protocol-Version": "2.0.0",
                    },
                    json={
                        "author": linkedin_author,
                        "lifecycleState": "PUBLISHED",
                        "specificContent": {
                            "com.linkedin.ugc.ShareContent": {
                                "shareCommentary": {"text": full_text[:2950]},
                                "shareMediaCategory": "NONE",
                            }
                        },
                        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
                    },
                )
                resp.raise_for_status()
            detail = f"Published to LinkedIn API (HTTP {resp.status_code})."
            add_publish_log(post_id, user_id, platform, "success", detail, attempt=attempt)
            add_notification(user_id, "Post published to LinkedIn", post.get("topic", "Untitled"), "published", post_id)
            return True, "success", detail
        except Exception as exc:
            detail = f"LinkedIn API error: {exc}"
            add_publish_log(post_id, user_id, platform, "failed", detail, attempt=attempt)
            return False, "failed", detail

    # Attempt real X publish if token present
    x_token = os.getenv("X_ACCESS_TOKEN", "")
    if platform == "Twitter/X" and x_token:
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(
                    "https://api.twitter.com/2/tweets",
                    headers={"Authorization": f"Bearer {x_token}"},
                    json={"text": full_text[:280]},
                )
                resp.raise_for_status()
            detail = f"Published to X API v2 (HTTP {resp.status_code})."
            add_publish_log(post_id, user_id, platform, "success", detail, attempt=attempt)
            add_notification(user_id, "Post published to X", post.get("topic", "Untitled"), "published", post_id)
            return True, "success", detail
        except Exception as exc:
            detail = f"X API error: {exc}"
            add_publish_log(post_id, user_id, platform, "failed", detail, attempt=attempt)
            return False, "failed", detail

    # Mock mode (when no live OAuth access tokens configured)
    detail = f"Published in mock mode for {platform} ({len(full_text)} chars). Connect OAuth keys in Settings to dispatch live."
    add_publish_log(post_id, user_id, platform, "mock_success", detail, attempt=attempt)
    add_notification(user_id, f"Published ({platform})", f"\"{post.get('topic', 'Untitled')}\" went live (mock mode).", "published", post_id)
    logger.info("Post #%s published via mock adapter (%s).", post_id, platform)
    return True, "mock_success", detail
