"""sensor.lazarus_<name> — the resolved, area-grouped entity set the panel renders."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_ASSIST_AGENT,
    CONF_ASSIST_PHRASES,
    CONF_ASSIST_TTS,
    CONF_DOMAINS,
    CONF_ENTITIES,
    CONF_FAVORITES,
    CONF_IDLE_RETURN,
    CONF_MODE,
    CONF_STRIP_ACTIONS,
    CONF_STRIP_BUILTIN,
    CONF_STRIP_SENSORS,
    DEFAULT_IDLE_RETURN,
    SCENE_DOMAIN,
    STRIP_BUILTIN,
    SUPPORTED_DOMAINS,
    is_renderable,
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([LazarusSensor(hass, entry)], True)


class LazarusSensor(SensorEntity):
    """Publishes the curated entity set, grouped by HA area, for the iPad panel to read."""

    _attr_has_entity_name = False
    _attr_icon = "mdi:tablet-dashboard"
    _attr_should_poll = True  # recompute periodically so new devices/areas are picked up

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self._entry = entry
        # Per-panel sensor, e.g. name "Kitchen" -> sensor.lazarus_kitchen. The panel selects
        # which one via ?panel=<slug> in its URL, so multiple iPads share one panel.html.
        name = (entry.data.get("name") or entry.title or "").strip()
        self._attr_name = ("Lazarus " + name).strip() if name else "Lazarus Entities"
        self._attr_unique_id = entry.entry_id
        self._attr_native_value = 0
        self._attr_extra_state_attributes = {"rooms": [], "favorites": []}

    def _area_of(self, ent, devs):
        if ent is None:
            return "_other"
        if ent.area_id:
            return ent.area_id
        dev = devs.async_get(ent.device_id) if ent.device_id else None
        if dev and not dev.area_id:
            # HA 2026.9+ splits multi-channel devices into child devices, which inherit the
            # parent's area. Not dr.async_get_effective_area_id: older HA doesn't have it.
            parent_id = getattr(dev, "parent_device_id", None)
            dev = devs.async_get(parent_id) if parent_id else None
        return (dev.area_id if dev else None) or "_other"

    async def async_update(self) -> None:
        opts = self._entry.options
        domains = opts.get(CONF_DOMAINS, [])
        mode = opts.get(CONF_MODE, "exclude")
        listed = set(opts.get(CONF_ENTITIES, []))
        favorites = list(opts.get(CONF_FAVORITES, []))
        idle_return = int(opts.get(CONF_IDLE_RETURN, DEFAULT_IDLE_RETURN))

        areas = ar.async_get(self.hass)
        ents = er.async_get(self.hass)
        devs = dr.async_get(self.hass)

        grouped: dict[str, list] = {}
        scenes: dict[str, list] = {}
        count = 0
        for state in self.hass.states.async_all():
            eid = state.entity_id
            dom = eid.split(".")[0]
            if dom not in SUPPORTED_DOMAINS:  # hard guard: never surface a domain the panel can't render
                continue
            if dom not in domains:
                continue
            ent = ents.async_get(eid)
            # Hard guard: only entities the panel can render (toggles, scenes, temp/humidity sensors).
            if not is_renderable(dom, ent, state):
                continue
            if mode == "include":
                if eid not in listed:
                    continue
            elif eid in listed:  # exclude mode
                continue

            area_id = self._area_of(ent, devs)
            if dom == SCENE_DOMAIN:
                # Hand-written HA scenes first, then integration-provided ones (Hue, ...), by name.
                native = ent is None or ent.platform == "homeassistant"
                name = state.attributes.get("friendly_name") or eid
                scenes.setdefault(area_id, []).append((not native, name.lower(), eid))
                continue
            grouped.setdefault(area_id, []).append(
                {
                    "entity_id": eid,
                    "domain": dom,
                    "name": state.attributes.get("friendly_name") or eid,
                }
            )
            count += 1

        rooms = []
        for area_id in grouped.keys() | scenes.keys():
            items = grouped.get(area_id, [])
            if area_id == "_other":
                name = "Other"
            else:
                area = areas.async_get_area(area_id)
                name = area.name if area else area_id
            items.sort(key=lambda x: x["name"])
            rooms.append(
                {
                    "id": area_id,
                    "name": name,
                    "entities": items,
                    # IDs only: the attributes must stay under the recorder's 16 KB limit.
                    "scenes": [eid for _, _, eid in sorted(scenes.get(area_id, []))],
                }
            )
        rooms.sort(key=lambda r: (r["id"] == "_other", r["name"]))

        self._attr_native_value = count
        self._attr_extra_state_attributes = {
            "rooms": rooms,
            "favorites": favorites,
            "idle_return_sec": idle_return,
            "filter_mode": mode,
            "domains": domains,
            "strip": {
                "builtin": list(opts.get(CONF_STRIP_BUILTIN, STRIP_BUILTIN)),
                "sensors": list(opts.get(CONF_STRIP_SENSORS, [])),
                "actions": list(opts.get(CONF_STRIP_ACTIONS, [])),
            },
        }
        if agent := opts.get(CONF_ASSIST_AGENT):
            self._attr_extra_state_attributes["assist"] = {
                "agent": agent,
                "tts": opts.get(CONF_ASSIST_TTS),
                "phrases": list(opts.get(CONF_ASSIST_PHRASES, [])),
            }
