"""Image du tracé du prochain circuit, rognée pour remplir les cartes."""

from __future__ import annotations

from io import BytesIO
import logging

import aiohttp
from PIL import Image, ImageChops

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import MotoGPConfigEntry
from .coordinator import MotoGPCoordinator
from .entity import MotoGPEntity

_LOGGER = logging.getLogger(__name__)
MARGIN = 0.03  # marge conservée autour du tracé (3 % de la plus grande dimension)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MotoGPConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([TrackImage(entry.runtime_data)])


def trim_image(data: bytes) -> bytes:
    """Retire les marges vides (transparentes ou de la couleur du coin) d'une image."""
    with Image.open(BytesIO(data)) as src:
        img = src.convert("RGBA")
    alpha = img.getchannel("A")
    if alpha.getextrema()[0] < 250:
        bbox = alpha.point(lambda a: 255 if a > 16 else 0).getbbox()
    else:
        background = Image.new("RGBA", img.size, img.getpixel((0, 0)))
        diff = ImageChops.difference(img, background).convert("L")
        bbox = diff.point(lambda v: 255 if v > 24 else 0).getbbox()
    if bbox:
        pad = int(max(img.size) * MARGIN)
        left, top, right, bottom = bbox
        img = img.crop(
            (max(left - pad, 0), max(top - pad, 0), min(right + pad, img.width), min(bottom + pad, img.height))
        )
    out = BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


class TrackImage(MotoGPEntity, ImageEntity):
    """Tracé du Grand Prix à venir ou en cours."""

    _attr_content_type = "image/png"
    _attr_icon = "mdi:go-kart-track"
    _attr_name = "Tracé du circuit"

    def __init__(self, coordinator: MotoGPCoordinator) -> None:
        key = f"{coordinator.category_key}_trace_circuit"
        super().__init__(coordinator, key)
        ImageEntity.__init__(self, coordinator.hass)
        self.entity_id = f"image.{key}"
        self._url: str | None = None
        self._cache: tuple[str, bytes] | None = None
        self._update_url()

    def _update_url(self) -> None:
        gp = self.coordinator.data.next_gp(dt_util.utcnow())
        url = gp.get("trace") if gp else None
        if url != self._url:
            self._url = url
            self._attr_image_last_updated = dt_util.utcnow()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._update_url()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        return super().available and self._url is not None

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        return {"source": self._url}

    async def async_image(self) -> bytes | None:
        url = self._url
        if url is None:
            return None
        if self._cache and self._cache[0] == url:
            return self._cache[1]
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                resp.raise_for_status()
                raw = await resp.read()
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.warning("Tracé du circuit indisponible (%s) : %s", url, err)
            return None
        try:
            data = await self.hass.async_add_executor_job(trim_image, raw)
        except OSError as err:  # format inattendu : on renvoie l'image telle quelle
            _LOGGER.debug("Rognage impossible pour %s : %s", url, err)
            data = raw
        self._cache = (url, data)
        return data
