"""The Script Group entity for the LLM Script integration."""

from typing import Any

from homeassistant.helpers.entity import Entity

from .const import tool_domain


class ScriptGroupEntity(Entity):
    """Entity representing one configured script group.

    The entity lives on its own (custom) domain: one entity per config
    entry, named after the group. Its state is the number of scripts in
    the group; its attributes list the scripts and the tool domain.
    """

    _attr_has_entity_name = False
    _attr_should_poll = False

    def __init__(self, entry_id: str, name: str, scripts: list[str]) -> None:
        """Initialize the script group entity."""
        self._entry_id = entry_id
        self._attr_name = name
        self._attr_unique_id = entry_id
        self._scripts = list(scripts)

    @property
    def state(self) -> int:
        """Return the number of scripts in the group."""
        return len(self._scripts)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the state attributes of the entity."""
        return {
            "scripts": list(self._scripts),
            "tool_domain": tool_domain(self._attr_name or ""),
        }
