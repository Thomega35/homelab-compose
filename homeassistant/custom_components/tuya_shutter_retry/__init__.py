"""Retry rejected Tuya shutter commands independently."""

import asyncio
import logging

import voluptuous as vol

from homeassistant.const import EVENT_CALL_SERVICE, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, target

DOMAIN = "tuya_shutter_retry"
RETRY_INTERVAL = 30
RETRY_DURATION = 600
LOGGER = logging.getLogger(__name__)
SCHEMA = vol.Schema(
    {
        vol.Required("entity_id"): cv.entity_id,
        vol.Required("direction"): vol.In(("open", "close")),
    }
)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register the retry service."""
    jobs: dict[str, tuple[str, asyncio.Task]] = {}

    @callback
    def cancel_for_cover_command(event):
        data = event.data
        if data.get("domain") != "cover":
            return
        service = data.get("service")
        if service not in {
            "open_cover",
            "close_cover",
            "stop_cover",
            "toggle",
            "set_cover_position",
        }:
            return
        selection = target.TargetSelection(data.get("service_data", {}))
        if "all" in selection.entity_ids or not selection.has_any_target:
            entities = set(jobs)
        else:
            selected = target.async_extract_referenced_entity_ids(hass, selection)
            entities = selected.referenced | selected.indirectly_referenced
        for entity in entities:
            job = jobs.get(entity)
            if job and service != f"{job[0]}_cover":
                LOGGER.info("Cancelling retry for %s after %s", entity, service)
                job[1].cancel()

    hass.bus.async_listen(EVENT_CALL_SERVICE, cancel_for_cover_command)

    async def notify(entity: str, message: str) -> None:
        LOGGER.error("%s: %s", entity, message)
        await hass.services.async_call(
            "persistent_notification",
            "create",
            {
                "title": "Échec de commande du volet",
                "message": f"{entity}: {message}",
                "notification_id": f"tuya_shutter_retry_{entity.replace('.', '_')}",
            },
            blocking=True,
        )

    async def run(entity: str, direction: str) -> None:
        deadline = hass.loop.time() + RETRY_DURATION
        try:
            while True:
                state = hass.states.get(entity)
                if state is None or state.state == STATE_UNAVAILABLE:
                    await notify(entity, "Volet indisponible ; commande non envoyée.")
                    return
                try:
                    await hass.services.async_call(
                        "cover",
                        f"{direction}_cover",
                        {"entity_id": entity},
                        blocking=True,
                    )
                except HomeAssistantError as error:
                    if (
                        error.translation_domain != "tuya"
                        or error.translation_key != "command_rejected"
                    ):
                        await notify(entity, f"Commande impossible : {error}")
                        return
                    remaining = deadline - hass.loop.time()
                    if remaining <= 0:
                        await notify(
                            entity,
                            f"Tuya refuse toujours la commande {direction} après 10 minutes.",
                        )
                        return
                    LOGGER.warning(
                        "Tuya rejected %s for %s; retrying in %s seconds",
                        direction,
                        entity,
                        min(RETRY_INTERVAL, remaining),
                    )
                    await asyncio.sleep(min(RETRY_INTERVAL, remaining))
                    if hass.loop.time() >= deadline:
                        await notify(
                            entity,
                            f"Tuya refuse toujours la commande {direction} après 10 minutes.",
                        )
                        return
                else:
                    LOGGER.info(
                        "Command %s accepted by Home Assistant for %s",
                        direction,
                        entity,
                    )
                    return
        finally:
            current = jobs.get(entity)
            if current and current[1] is asyncio.current_task():
                del jobs[entity]

    async def command(call: ServiceCall) -> None:
        entity = call.data["entity_id"]
        if not entity.startswith("cover."):
            raise HomeAssistantError(f"Not a cover entity: {entity}")
        if existing := jobs.get(entity):
            existing[1].cancel()
        direction = call.data["direction"]
        task = hass.async_create_background_task(
            run(entity, direction), f"{DOMAIN} {entity}", eager_start=False
        )
        jobs[entity] = (direction, task)

    hass.services.async_register(DOMAIN, "command", command, schema=SCHEMA)
    return True
