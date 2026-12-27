"""The Discord colour role for a dye, shared by /dyes and the panel's Dyes page."""
from typing import Optional

from db import manager


def selected_dye(member) -> Optional[str]:
    """The dye whose colour role the member holds, or None."""
    held = {role.id for role in member.roles}
    return next((dye_id for dye_id, role_id in manager.get_dye_roles().items() if role_id in held), None)


async def apply_dye_role(member, dye_id: str) -> bool:
    """Gives `member` the dye's role and removes the other dye roles. False if the dye has no
    role on this server. The caller checks that the member owns the dye."""
    dye_roles = manager.get_dye_roles()
    new_role = member.guild.get_role(dye_roles[dye_id]) if dye_id in dye_roles else None
    if new_role is None:
        return False
    others = [member.guild.get_role(role_id) for role_id in dye_roles.values()]
    remove = [role for role in others if role in member.roles and role != new_role]
    if remove:
        await member.remove_roles(*remove)
    await member.add_roles(new_role)
    return True
