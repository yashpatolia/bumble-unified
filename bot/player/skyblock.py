from config import API_KEY
from constants import GAMEMODE
from lib import get_uuid, get_username, deep_get, request
from player.level import SkyblockLevel
from player.networth import Networth, sack_value
from player.catacombs import Catacombs
from player.class_average import ClassAverage
from player.slayers import Slayers
from player.magical_power import MagicalPower


class PlayerNotFoundError(Exception):
    """Raised when a username/uuid can't be resolved to a Mojang account."""


class HypixelAPIError(Exception):
    """Raised when the Hypixel API rejects or fails a request (e.g. bad key, API down)."""


class Player:
    def __init__(self, uuid: str = None, username: str = None):
        self.__uuid = uuid or get_uuid(username=username)
        if not self.__uuid:
            raise PlayerNotFoundError(username or uuid)
        self.__username = username or get_username(uuid=uuid)

        self.__profiles = self.__fetch_skyblock_profiles()
        self.__selected_profile, self.__gamemode = self.__get_selected_profile()

        # Pre-slice member data so subclasses receive only what they need
        self.__member_data = (
            self.__selected_profile.get("members", {}).get(self.__uuid, {})
            if self.__selected_profile else {}
        )
        self.__all_member_data: list[tuple[dict, str]] = [
            (p.get("members", {}).get(self.__uuid, {}), GAMEMODE[p.get("game_mode", "")])
            for p in self.__profiles
        ]

        # Cache subclasses — constructing on every property access re-runs all computation
        self._level = SkyblockLevel(self.__member_data, self.__all_member_data)
        self._catacombs = Catacombs(self.__member_data, self.__all_member_data)
        self._class_average = ClassAverage(self.__member_data)
        self._slayers = Slayers(self.__member_data)
        self._magical_power = MagicalPower(self.__member_data)

    def __fetch_skyblock_profiles(self) -> list:
        from db import manager
        data = request(f"https://api.hypixel.net/v2/skyblock/profiles?uuid={self.uuid}&key={API_KEY}")
        success = bool(data.get("success"))
        manager.record_api_call("/v2/skyblock/profiles", success)
        if not success:
            raise HypixelAPIError(data.get("cause") or "Hypixel API request failed")
        return data.get("profiles") or []

    def __get_selected_profile(self) -> tuple[dict | None, str]:
        for profile in self.__profiles:
            if profile["selected"]:
                return profile, GAMEMODE[profile.get("game_mode", "")]
        return None, ""

    @property
    def uuid(self) -> str:
        return self.__uuid

    @property
    def username(self) -> str:
        return self.__username

    @property
    def gamemode(self) -> str:
        return self.__gamemode

    @property
    def level(self) -> SkyblockLevel:
        return self._level

    @property
    def pet_score(self) -> int:
        return deep_get(self.__member_data, ["leveling", "highest_pet_score"], default=0)

    @property
    def infernal_kuudra_runs(self) -> int:
        return deep_get(self.__member_data, ["nether_island_player_data", "kuudra_completed_tiers", "infernal"], default=0)

    @property
    def pests_killed(self) -> int:
        """Garden pests killed, summed from the bestiary's `pest_<name>_<level>` entries."""
        kills = deep_get(self.__member_data, ["bestiary", "kills"], default={})
        return sum(count for mob, count in kills.items() if mob.startswith("pest_"))

    def unique_visitors_served(self) -> int:
        """Different garden visitors served. A method, not a property: it costs one API call."""
        if not self.__selected_profile:
            return 0
        from db import manager
        profile_id = self.__selected_profile.get("profile_id")
        data = request(f"https://api.hypixel.net/v2/skyblock/garden?profile={profile_id}&key={API_KEY}")
        success = bool(data.get("success"))
        # A profile that never visited its garden has none to return, which is not an error.
        no_garden = data.get("cause") == "No result was found"
        manager.record_api_call("/v2/skyblock/garden", success or no_garden)
        if no_garden:
            return 0
        if not success:
            raise HypixelAPIError(data.get("cause") or "Hypixel API request failed")
        return deep_get(data, ["garden", "commission_data", "unique_npcs_served"], default=0)

    @property
    def purse(self) -> int:
        return round(deep_get(self.__member_data, ["currencies", "coin_purse"], 0))

    @property
    def bank(self) -> int:
        if not self.__selected_profile:
            return 0
        return round(deep_get(self.__selected_profile, ["banking", "balance"], 0))

    @property
    def personal_bank(self) -> int:
        return round(deep_get(self.__member_data, ["profile", "bank_account"], 0))

    def networth(self, skyhelper) -> Networth:
        profile_id = self.__selected_profile.get("profile_id") if self.__selected_profile else None
        return Networth(self.__uuid, self.__member_data, profile_id, self.bank, skyhelper)

    def sack_value(self, skyhelper) -> int:
        return sack_value(self.__member_data, self.bank, skyhelper)

    @property
    def catacombs(self) -> Catacombs:
        return self._catacombs

    @property
    def class_average(self) -> ClassAverage:
        return self._class_average

    @property
    def slayers(self) -> Slayers:
        return self._slayers

    @property
    def magical_power(self) -> MagicalPower:
        return self._magical_power

