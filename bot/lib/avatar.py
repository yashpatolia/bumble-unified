import time

_BUCKET_SECONDS = 3600


def mc_avatar_url(name: str) -> str:
    """Head image for a Minecraft name. Discord caches webhook avatars by URL for a long time, so a
    stale or fallback (Steve) image would stick forever; the hourly query value makes it a new URL
    each hour and lets a changed skin show up."""
    return f"https://mc-heads.net/avatar/{name}?t={int(time.time() // _BUCKET_SECONDS)}"
