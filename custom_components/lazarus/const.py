"""Constants for the Lazarus integration."""

DOMAIN = "lazarus"

CONF_DOMAINS = "domains"
CONF_MODE = "filter_mode"        # "exclude" (all renderable minus list) or "include" (only list)
CONF_ENTITIES = "entities"       # the include/exclude list
CONF_FAVORITES = "favorites"     # entities pinned to the panel's Favourites strip
CONF_IDLE_RETURN = "idle_return_sec"  # secs of no-touch before the panel returns to home (0 = never)
DEFAULT_IDLE_RETURN = 0
CONF_STRIP_BUILTIN = "strip_builtin"    # which STRIP_BUILTIN tiles may show (unset = all)
CONF_STRIP_SENSORS = "strip_sensors"    # sensor.*/binary_sensor.* shown as home strip tiles
CONF_STRIP_ACTIONS = "strip_actions"    # script.*/scene.*/automation.* shown as buttons
STRIP_BUILTIN = ["energy", "solar", "irrigation"]
CONF_ASSIST_AGENT = "assist_agent"      # conversation.* entity behind the "Ask" button (unset = no button)
CONF_ASSIST_TTS = "assist_tts"          # tts.* entity that speaks the replies (unset = tts.piper if present)
CONF_ASSIST_PHRASES = "assist_phrases"  # one-tap questions (empty = the panel's defaults)

# Categories offered on the config page = ONLY what the panel actually renders today:
#   - toggle domains it can control
#   - the "sensor" category, which resolves to TEMPERATURE + HUMIDITY only (the panel's sensor bar
#     supports nothing else yet). Everything else — binary_sensors, power/energy, motion, batteries,
#     versions, … — is excluded by construction, so the picker stays short and usable.
#   - scenes, published per room as `scenes` (grouped by HA area), not as `entities`
SCENE_DOMAIN = "scene"
TOGGLE_DOMAINS = ("light", "switch", "fan", "input_boolean")
SENSOR_DEVICE_CLASSES = ("temperature", "humidity")  # extend when the panel supports more

SUPPORTED_DOMAINS = ["light", "switch", "fan", "input_boolean", "sensor", SCENE_DOMAIN]


def is_renderable(dom, ent, state):
    """True only for entities the panel can actually render: toggles, scenes, temp/humidity."""
    if ent is not None and (ent.entity_category is not None or ent.hidden_by is not None):
        return False  # diagnostic/config + hidden (device chip temp, batteries, ...)
    if dom in TOGGLE_DOMAINS or dom == SCENE_DOMAIN:
        return True
    if dom == "sensor" and state is not None:
        attrs = state.attributes
        if attrs.get("device_class") in SENSOR_DEVICE_CLASSES:
            return True
        if attrs.get("unit_of_measurement") in ("°C", "°F"):  # temp sensor lacking device_class
            return True
    return False
