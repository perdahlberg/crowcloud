"""CrowCloud API client."""
import logging
import aiohttp

_LOGGER = logging.getLogger(__name__)

TOKEN_URL = "https://api.crowcloud.xyz/o/token/"
REVOKE_URL = "https://api.crowcloud.xyz/o/revoke_token/"
BASE_URL = "https://api.crowcloud.xyz"

# OAuth2 client credentials — hardcoded in CrowCloud web app JS bundle.
# If login suddenly returns invalid_client, Crow has rotated these.
# Find new values in Chrome DevTools > Sources > search for "_client_id".
CLIENT_ID = "mZLnfMd4MHisLMzI1acMR1YHeCpfSTPo6XWFbE4b"
CLIENT_SECRET = "9mjsA2yqxadPefD8BAXkwinA2rCYHXseiqyHfnetOtUcyMsJwVeFUTWbaopPujxw2zzKXCP94lggi4dp4Ah4d8Q04efOMIKg2SHEuOSUwtOSV1hzXmmtNmFDpf17rq4Q"

# Headers that the CrowCloud API requires to accept requests
_BASE_HEADERS = {
    "Origin": "https://www.crowcloud.com",
    "Referer": "https://www.crowcloud.com/",
    "X-Crow-Language": "en",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/147.0.0.0 Safari/537.36"
    ),
}


class CrowCloudAPI:
    """Client for the CrowCloud REST API."""

    def __init__(self, username: str, password: str, panel_id: str):
        self._username = username
        self._password = password
        self._panel_id = panel_id  # e.g. "0013a129f971"
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def login(self) -> bool:
        """Authenticate and retrieve access token."""
        session = await self._get_session()
        data = {
            "grant_type": "password",
            "username": self._username,
            "password": self._password,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        }
        login_headers = {
            **_BASE_HEADERS,
            "Content-Type": "application/x-www-form-urlencoded",
        }
        try:
            async with session.post(TOKEN_URL, data=data, headers=login_headers) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    self._access_token = result["access_token"]
                    self._refresh_token = result["refresh_token"]
                    _LOGGER.debug("CrowCloud login successful")
                    return True
                else:
                    body = await resp.text()
                    _LOGGER.error(
                        "CrowCloud login failed: HTTP %s — response: %s",
                        resp.status,
                        body[:500],
                    )
                    return False
        except Exception as e:
            _LOGGER.error("CrowCloud login error: %s", e)
            return False

    def _headers(self) -> dict:
        return {**_BASE_HEADERS, "Authorization": f"Bearer {self._access_token}"}

    async def _get(self, path: str) -> dict | list | None:
        """Perform authenticated GET request, retry login once on 401."""
        session = await self._get_session()
        url = f"{BASE_URL}{path}"
        try:
            async with session.get(url, headers=self._headers()) as resp:
                if resp.status == 401:
                    _LOGGER.debug("Token expired, re-logging in")
                    await self.login()
                    async with session.get(url, headers=self._headers()) as resp2:
                        if resp2.status == 200:
                            return await resp2.json()
                elif resp.status == 200:
                    return await resp.json()
                else:
                    _LOGGER.warning("GET %s returned %s", path, resp.status)
        except Exception as e:
            _LOGGER.error("GET %s error: %s", path, e)
        return None

    async def _patch(self, path: str, payload: dict) -> dict | None:
        """Perform authenticated PATCH request."""
        session = await self._get_session()
        url = f"{BASE_URL}{path}"
        try:
            async with session.patch(url, json=payload, headers=self._headers()) as resp:
                if resp.status == 200:
                    return await resp.json()
                else:
                    _LOGGER.warning("PATCH %s returned %s", path, resp.status)
        except Exception as e:
            _LOGGER.error("PATCH %s error: %s", path, e)
        return None

    async def _post(self, path: str, payload: dict) -> dict | None:
        """Perform authenticated POST request."""
        session = await self._get_session()
        url = f"{BASE_URL}{path}"
        try:
            async with session.post(url, json=payload, headers=self._headers()) as resp:
                if resp.status in (200, 204):
                    try:
                        return await resp.json()
                    except Exception:
                        return {}
                else:
                    _LOGGER.warning("POST %s returned %s", path, resp.status)
        except Exception as e:
            _LOGGER.error("POST %s error: %s", path, e)
        return None

    # --- Data endpoints ---

    async def get_areas(self) -> list:
        """Get all areas (partitions) with arm state."""
        result = await self._get(f"/panels/{self._panel_id}/areas/")
        return result or []

    async def get_zones(self) -> list:
        """Get all zones (sensors)."""
        result = await self._get(f"/panels/{self._panel_id}/zones/")
        return result or []

    async def get_troubles(self) -> dict:
        """Get panel trouble states."""
        result = await self._get(f"/panels/{self._panel_id}/troubles/")
        return result or {}

    async def get_doorlocks(self) -> list:
        """Get door locks."""
        result = await self._get(f"/panels/{self._panel_id}/doorlocks/")
        return result or []

    async def get_keypads(self) -> list:
        """Get all keypads (incl. temperature)."""
        result = await self._get(f"/panels/{self._panel_id}/keypads/")
        return result or []

    async def get_events(self) -> list:
        """Get recent events."""
        result = await self._get(f"/panels/{self._panel_id}/events/?page_size=10&page=1")
        if result and "results" in result:
            return result["results"]
        return []

    async def get_panic(self) -> dict:
        """Get panic alarm state."""
        result = await self._get(f"/panels/{self._panel_id}/panic/")
        return result or {}

    # --- Control endpoints ---

    async def arm_area(self, area_id: int) -> bool:
        """Arm an area."""
        result = await self._patch(
            f"/panels/{self._panel_id}/areas/{area_id}/",
            {"arm_action": {}}
        )
        return result is not None

    async def disarm_area(self, area_id: int) -> bool:
        """Disarm an area."""
        result = await self._patch(
            f"/panels/{self._panel_id}/areas/{area_id}/",
            {"disarm_action": {}}
        )
        return result is not None

    async def stay_arm_area(self, area_id: int) -> bool:
        """Stay/home arm an area."""
        result = await self._patch(
            f"/panels/{self._panel_id}/areas/{area_id}/",
            {"stay_action": {}}
        )
        return result is not None

    async def set_doorlock(self, lock_id: int, locked: bool) -> bool:
        """Lock or unlock a door lock."""
        result = await self._patch(
            f"/panels/{self._panel_id}/doorlocks/{lock_id}/",
            {"locked": locked}
        )
        return result is not None

    async def fetch_all(self) -> dict:
        """Fetch all data in one coordinator update."""
        areas = await self.get_areas()
        zones = await self.get_zones()
        troubles = await self.get_troubles()
        doorlocks = await self.get_doorlocks()
        keypads = await self.get_keypads()
        panic = await self.get_panic()
        return {
            "areas": areas,
            "zones": zones,
            "troubles": troubles,
            "doorlocks": doorlocks,
            "keypads": keypads,
            "panic": panic,
        }

    async def close(self):
        """Close the session and revoke tokens."""
        if self._access_token:
            session = await self._get_session()
            try:
                await session.post(REVOKE_URL, data={"token": self._access_token})
                if self._refresh_token:
                    await session.post(REVOKE_URL, data={"token": self._refresh_token})
            except Exception:
                pass
        if self._session and not self._session.closed:
            await self._session.close()
