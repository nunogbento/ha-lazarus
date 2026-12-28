<p align="center">
  <img src="branding/icon.png" width="128" alt="Lazarus logo">
</p>

<h1 align="center">Lazarus</h1>

<p align="center"><em>Give your old tablets a second life.</em><br>
A Home Assistant wall panel for legacy iPads &amp; iPhones (iOS 10.3+).</p>

Lazarus is a Home Assistant custom integration that revives legacy iOS devices — iPads and iPhones
running iOS 10.3 or older — as always-on wall panels. It bundles `panel.html` and serves it as a
**standalone static page** at `/lazarus/panel.html?panel=<slug>`, completely bypassing the Lovelace
frontend shell (which old iOS Safari cannot run). It also resolves a curated entity set and publishes
it as `sensor.lazarus_<name>` so the panel displays the right rooms and devices without any hard-coded
config in the HTML file itself.

## Why it exists

iOS 10.3 Safari lacks the JavaScript APIs that the modern Home Assistant frontend requires. Rather than
hacking the HA frontend into compatibility, Lazarus takes the opposite approach: it serves a
self-contained, dependency-free `panel.html` written in vanilla ES5 JS that works on any browser from
2012 onwards. The integration wires up the plumbing — static file serving + a sensor that tells the
panel what to show.

## Features

- **Static panel** served at `/lazarus/panel.html?panel=<slug>` — no Lovelace, no build tools, iOS
  10.3 compatible
- **Multi-panel** support: add the integration once per iPad; each entry is named (e.g. *Kitchen*,
  *Bedroom*) and gets its own `sensor.lazarus_kitchen`, `sensor.lazarus_bedroom`, …
- **Configurable categories** from the HA UI: light, switch, fan, input_boolean, sensor, scene
- **Include / exclude** filter: show only a specific list, or show everything except a list
- **Idle behaviour** configurable from the UI: *Return to home after N seconds* (0 = stay in the selected room)
- **Favourites** strip: entities pinned to the panel's top strip
- **Rooms = HA Areas**: the panel mirrors your HA area assignments automatically
- **Scenes per room**: each room lists the scenes assigned to its HA area above its devices, with your own
  HA scenes first, then integration-provided ones (e.g. Hue)
- **Home strip**: tiles for the sensors you choose, plus buttons for scripts, scenes and automations
- **Ask your assistant**: an optional *Ask* button for typed or dictated questions to any Home Assistant
  conversation agent, with spoken replies

## Install

**HACS (custom repo):** Add `https://github.com/nunogbento/ha-lazarus` as a custom Integration
repository in HACS, install *Lazarus*, then restart Home Assistant.

**Manual:** Copy `custom_components/lazarus/` into your HA `config/custom_components/` directory,
then restart Home Assistant.

## Configuration

1. Go to **Settings → Devices & Services → Add Integration** and search for **Lazarus**.
2. Enter a name for this panel (e.g. *Kitchen*, *Main*, *Bedroom*). Each name maps to a sensor and a
   URL — use a different name for each iPad.
3. Click **Configure** on the new entry to open the options flow:
   - **Step 1 — Categories**: pick the device categories to show (`light`, `switch`, `sensor`, …) and
     whether to refine by include or exclude. The current panel URL is displayed here — copy it to your
     iPad's home screen.
   - **Step 2 — Entities & Favourites**: optionally pick the include/exclude list and the entities to
     pin in the Favourites strip.
   - **Step 3 — Home strip**: choose the built-in tiles, sensors and action buttons at the top of the home screen.
   - **Step 4 — Assistant**: optionally pick a conversation agent, a voice and one-tap questions.
4. Open the displayed URL on your iPad (e.g. `http://<ha-ip>/lazarus/panel.html?panel=kitchen`).

5. **Sign in** on the iPad with a Home Assistant account. This is needed once per device.

The config page shows each panel's exact URL so you can bookmark it directly on the iPad.

## Signing in

The panel uses Home Assistant's own login, including two-factor codes. The device then stays signed in, also
across Lazarus updates.

- **Use a separate, non-admin user for each panel**, so you can revoke one without affecting the others.
  To sign a panel out, remove its refresh token in that user's profile (*Security* tab), or disable the user.
- The sign-in is stored on the device in the browser's `localStorage`. An icon added to the home screen has its
  own storage, separate from Safari, so sign in from the icon if that is how you open the panel. In private
  browsing the sign-in is lost on reload.
- **Upgrading from 0.1.x:** if you pasted a long-lived token into `panel.html`, delete that token in your HA
  profile. That file is served without authentication, so treat the token as exposed.

## Home strip

- **Sensors** can be any `sensor` or `binary_sensor`. They appear in the order you add them, with their HA name.
- **Action buttons** run a script, scene or automation. The first tap asks for confirmation and a second tap
  within 4 seconds runs it. Anyone who can touch the panel can use them, so choose accordingly.
- Scripts run without extra input. Automations run only if their conditions are met; HA doesn't report whether
  they were, so the button says *Triggered* either way.
- The **built-in tiles** (energy, solar, irrigation) and the alerts bell read fixed entity names from the
  author's setup. They stay hidden if you don't have those entities.

## Assistant

Pick a conversation agent in step 4 and an **Ask** button appears on the home screen and in every room.

- **iOS 10 gives web pages no microphone access**, so there is no wake word or push-to-talk. Tap the text box and
  use the microphone key on the iPad's keyboard to dictate.
- Replies are spoken through the text-to-speech entity you choose, or Piper if it is installed. If you hear
  nothing, check the iPad's side switch: it can mute the panel.
- The conversation closes and clears itself after 3 minutes without a touch.
- The agent can do whatever your Assist setup allows. Check which entities are exposed under
  *Settings → Voice assistants* before putting it on a wall.

## Multi-panel setup

Add the integration **once per iPad**. Each entry has its own filter, favourites, and sensor. All
iPads share the same `panel.html` — they each select the right sensor via `?panel=<name>` in the URL.
With no `?panel=` argument the panel auto-detects the first `sensor.lazarus_*` that has rooms, so a
single-panel setup needs no URL change.

## Technical notes

- The **`sensor` category resolves to temperature + humidity only**. The panel's sensor bar supports
  nothing else yet; everything else (binary sensors, power/energy, motion, batteries) is excluded by
  construction to keep the picker short. To add more sensor types, extend `SENSOR_DEVICE_CLASSES` in
  `custom_components/lazarus/const.py`.
- **Devices follow the HA area** of the entity, its device, or that device's parent.
- **Scenes follow the HA area**, not the name. A scene with no area shows up under *Other*. Scenes written
  in `scenes.yaml` need an `id:` before HA lets you assign an area. Upgrading from 0.1.x switches the
  `scene` category on for existing panels; untick it, or exclude single scenes, to hide them.
- The page itself is served without authentication and contains no secrets; all data comes from the HA API after
  sign-in.
- The static path is registered once per HA instance (guarded by `lazarus_static_registered` in
  `hass.data`) and is not unregistered on entry unload — HA does not support removing static paths at
  runtime.
- `panel.html` falls back to the hardcoded `CFG` object when no `sensor.lazarus_*` is present, so
  the panel always works even before the integration is configured.

## License

MIT — see [LICENSE](LICENSE).
