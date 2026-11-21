def mc_avatar_url(name: str) -> str:
    """Head image for a Minecraft name. The size segment matters: mc-heads served the default
    Steve head for some names on the bare /avatar/<name> URL while /avatar/<name>/128 returned
    the real skin."""
    return f"https://mc-heads.net/avatar/{name}/128"
