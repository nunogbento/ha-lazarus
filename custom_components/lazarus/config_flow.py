"""Config + options flow for Lazarus (HomeKit-Bridge style: categories, then include/exclude)."""
from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.util import slugify
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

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
    DOMAIN,
    SCENE_DOMAIN,
    STRIP_BUILTIN,
    SUPPORTED_DOMAINS,
    is_renderable,
)


class LazarusConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Single-instance config flow; all real configuration lives in the options flow."""

    VERSION = 1
    MINOR_VERSION = 2  # 2: scenes became a selectable category

    async def async_step_user(self, user_input=None):
        # Multiple panels allowed — one config entry per iPad, each with its own filter + favourites.
        if user_input is not None:
            name = user_input["name"].strip()
            await self.async_set_unique_id(name.lower())
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=name, data={"name": name})
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required("name", default="Main"): str}),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return LazarusOptionsFlow()


class LazarusOptionsFlow(config_entries.OptionsFlow):
    """Step 1: categories + mode. Step 2: include/exclude list + favourites. Step 3: home strip.
    Step 4: assistant."""

    def __init__(self) -> None:
        self._domains: list[str] = []
        self._mode: str = "exclude"
        self._idle: int = DEFAULT_IDLE_RETURN
        self._entities: list[str] = []
        self._favorites: list[str] = []
        self._strip: dict[str, list[str]] = {}

    def _panel_url(self) -> str:
        """The URL to open this panel on its iPad (…/lazarus/panel.html?panel=<slug>)."""
        name = (self.config_entry.data.get("name") or self.config_entry.title or "").strip()
        slug = slugify(name) if name else ""
        try:
            base = get_url(self.hass, prefer_external=False, allow_internal=True)
        except NoURLAvailableError:
            base = ""
        return base + "/lazarus/panel.html?panel=" + slug

    async def async_step_init(self, user_input=None):
        opts = self.config_entry.options
        if user_input is not None:
            self._domains = user_input[CONF_DOMAINS]
            self._mode = user_input[CONF_MODE]
            self._idle = int(user_input.get(CONF_IDLE_RETURN, DEFAULT_IDLE_RETURN))
            return await self.async_step_entities()

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_DOMAINS,
                    default=opts.get(CONF_DOMAINS, ["light", "switch", "sensor", SCENE_DOMAIN]),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=SUPPORTED_DOMAINS,
                        multiple=True,
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key="domains",
                    )
                ),
                vol.Required(
                    CONF_MODE, default=opts.get(CONF_MODE, "exclude")
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=["exclude", "include"],
                        mode=SelectSelectorMode.LIST,
                        translation_key="filter_mode",
                    )
                ),
                vol.Optional(
                    CONF_IDLE_RETURN,
                    default=opts.get(CONF_IDLE_RETURN, DEFAULT_IDLE_RETURN),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=0, max=3600, step=5, unit_of_measurement="seconds",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="init", data_schema=schema,
            description_placeholders={"url": self._panel_url()},
        )

    async def async_step_entities(self, user_input=None):
        opts = self.config_entry.options
        if user_input is not None:
            self._entities = user_input.get(CONF_ENTITIES, [])
            self._favorites = user_input.get(CONF_FAVORITES, [])
            return await self.async_step_strip()

        # Limit the picker to the entities the panel would actually show: selected domains, minus
        # diagnostic/config + hidden (batteries, versions, signal, …). No point excluding what's
        # already auto-dropped, and it keeps the list short.
        ents = er.async_get(self.hass)
        candidates = []
        for state in self.hass.states.async_all():
            eid = state.entity_id
            dom = eid.split(".")[0]
            if dom not in self._domains:
                continue
            ent = ents.async_get(eid)
            if not is_renderable(dom, ent, state):
                continue
            candidates.append(eid)
        candidates.sort()
        # The Favourites strip renders devices only, so scenes are not offered there.
        fav_candidates = [e for e in candidates if not e.startswith(SCENE_DOMAIN + ".")]

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_ENTITIES, default=opts.get(CONF_ENTITIES, [])
                ): EntitySelector(
                    EntitySelectorConfig(include_entities=candidates, multiple=True)
                ),
                vol.Optional(
                    CONF_FAVORITES, default=opts.get(CONF_FAVORITES, [])
                ): EntitySelector(
                    EntitySelectorConfig(include_entities=fav_candidates, multiple=True)
                ),
            }
        )
        return self.async_show_form(
            step_id="entities",
            data_schema=schema,
            description_placeholders={"mode": self._mode, "url": self._panel_url()},
        )

    async def async_step_strip(self, user_input=None):
        opts = self.config_entry.options
        if user_input is not None:
            self._strip = {
                key: user_input.get(key, [])
                for key in (CONF_STRIP_BUILTIN, CONF_STRIP_SENSORS, CONF_STRIP_ACTIONS)
            }
            return await self.async_step_assist()

        def entities(key, domains):
            return {
                vol.Optional(
                    key, description={"suggested_value": opts.get(key, [])}
                ): EntitySelector(EntitySelectorConfig(domain=domains, multiple=True))
            }

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_STRIP_BUILTIN, default=opts.get(CONF_STRIP_BUILTIN, STRIP_BUILTIN)
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=STRIP_BUILTIN,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                        translation_key="strip_builtin",
                    )
                ),
                **entities(CONF_STRIP_SENSORS, ["sensor", "binary_sensor"]),
                **entities(CONF_STRIP_ACTIONS, ["script", SCENE_DOMAIN, "automation"]),
            }
        )
        return self.async_show_form(step_id="strip", data_schema=schema)

    async def async_step_assist(self, user_input=None):
        opts = self.config_entry.options
        if user_input is not None:
            data = {
                CONF_DOMAINS: self._domains,
                CONF_MODE: self._mode,
                CONF_IDLE_RETURN: self._idle,
                CONF_ENTITIES: self._entities,
                CONF_FAVORITES: self._favorites,
                **self._strip,
            }
            for key in (CONF_ASSIST_AGENT, CONF_ASSIST_TTS, CONF_ASSIST_PHRASES):
                if user_input.get(key):
                    data[key] = user_input[key]
            return self.async_create_entry(title="", data=data)

        # suggested_value rather than default, so a chosen agent or voice can be cleared again
        def optional(key):
            return vol.Optional(key, description={"suggested_value": opts.get(key)})

        schema = vol.Schema(
            {
                optional(CONF_ASSIST_AGENT): EntitySelector(
                    EntitySelectorConfig(domain="conversation")
                ),
                optional(CONF_ASSIST_TTS): EntitySelector(EntitySelectorConfig(domain="tts")),
                optional(CONF_ASSIST_PHRASES): TextSelector(TextSelectorConfig(multiple=True)),
            }
        )
        return self.async_show_form(step_id="assist", data_schema=schema)
