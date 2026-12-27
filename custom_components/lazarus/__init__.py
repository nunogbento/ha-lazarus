"""Lazarus integration — resolves a curated entity set and publishes sensor.lazarus_entities."""
from __future__ import annotations
import pathlib
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers import entity_registry as er
from .const import CONF_DOMAINS, CONF_ENTITIES, CONF_MODE, DOMAIN, SCENE_DOMAIN

PLATFORMS = ["sensor"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Lazarus from a config entry."""
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    # Register the bundled panel.html + icons as static files (once per HA instance).
    if not hass.data.get(f"{DOMAIN}_static_registered"):
        hass.data[f"{DOMAIN}_static_registered"] = True
        await hass.http.async_register_static_paths([
            StaticPathConfig(
                "/lazarus",
                str(pathlib.Path(__file__).parent / "www"),
                False,
            )
        ])
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """1.1 -> 1.2: scenes became a category; switch them on so existing panels keep theirs."""
    if entry.version == 1 and entry.minor_version < 2:
        options = dict(entry.options)
        domains = options.get(CONF_DOMAINS)
        if domains and SCENE_DOMAIN not in domains:
            options[CONF_DOMAINS] = [*domains, SCENE_DOMAIN]
            if options.get(CONF_MODE) == "include":
                # Include mode shows only listed entities, so list the scenes that exist today.
                listed = options.get(CONF_ENTITIES, [])
                found = [
                    e.entity_id
                    for e in er.async_get(hass).entities.values()
                    if e.domain == SCENE_DOMAIN and e.entity_id not in listed
                ]
                options[CONF_ENTITIES] = [*listed, *found]
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload so the sensor picks up the new filter."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
