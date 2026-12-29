"""The LLM Script integration."""

import logging
from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import llm
from homeassistant.helpers.entity_component import EntityComponent
from homeassistant.helpers.typing import ConfigType

from .api import ScriptGroupAPI
from .const import (
    API_PROMPT,
    CONF_API_PROMPT,
    CONF_NAME,
    CONF_SCRIPTS,
    DOMAIN,
    group_slug,
)
from .script_group import ScriptGroupEntity

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


@dataclass(slots=True)
class ScriptGroupRuntimeData:
    """Runtime data for a loaded script group."""

    api: ScriptGroupAPI
    entity: ScriptGroupEntity
    unregister_api: Callable[[], None]


def _async_get_component(hass: HomeAssistant) -> EntityComponent[ScriptGroupEntity]:
    """Return the script group entity component, creating it if needed."""
    data = hass.data.setdefault(DOMAIN, {})
    if (component := data.get("component")) is None:
        component = EntityComponent[ScriptGroupEntity](_LOGGER, DOMAIN, hass)
        data["component"] = component
    return component


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the LLM Script integration."""
    _async_get_component(hass)
    return True


def _async_sync_entity_id(hass: HomeAssistant, entry_id: str, name: str) -> None:
    """Keep the script group's entity id in sync with its (renamed) name.

    The entity registry entry is keyed by the config entry's unique_id, so
    it would otherwise keep the entity id from when the group was first set
    up, even after the options flow renamed the group.
    """
    registry = er.async_get(hass)
    desired_entity_id = f"{DOMAIN}.{group_slug(name)}"
    existing_entity_id = registry.async_get_entity_id(DOMAIN, DOMAIN, entry_id)
    if existing_entity_id is None or existing_entity_id == desired_entity_id:
        return

    if registry.async_get(desired_entity_id) is not None:
        # Defensive: another entity already owns the desired id; keep ours.
        _LOGGER.warning(
            "Cannot move entity %s to %s: the entity id is already taken",
            existing_entity_id,
            desired_entity_id,
        )
        return

    # A ghost 'unavailable' state left behind by a since-removed group
    # would block the rename; a state on this domain without a registry
    # entry can only be such a ghost.
    hass.states.async_remove(desired_entity_id)
    registry.async_update_entity(existing_entity_id, new_entity_id=desired_entity_id)
    # The unload that precedes a reload leaves an 'unavailable' state
    # behind under the old id; drop it so the entity only lives on once.
    hass.states.async_remove(existing_entity_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a script group from a config entry."""
    name: str = entry.data[CONF_NAME]
    scripts: list[str] = list(entry.data[CONF_SCRIPTS])
    api_prompt: str = str(entry.data.get(CONF_API_PROMPT, API_PROMPT))

    _async_sync_entity_id(hass, entry.entry_id, name)

    component = _async_get_component(hass)
    entity = ScriptGroupEntity(entry.entry_id, name, scripts)
    await component.async_add_entities([entity])

    api = ScriptGroupAPI(hass, name, scripts, api_prompt=api_prompt)
    entry.runtime_data = ScriptGroupRuntimeData(
        api=api,
        entity=entity,
        unregister_api=llm.async_register_api(hass, api),
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a script group."""
    runtime_data: ScriptGroupRuntimeData | None = getattr(entry, "runtime_data", None)
    if runtime_data is None:
        return True

    runtime_data.unregister_api()
    component = _async_get_component(hass)
    await component.async_remove_entity(runtime_data.entity.entity_id)
    entry.runtime_data = None
    return True
