"""Test the llm_script integration setup and teardown."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm
from pytest_homeassistant.common import MockConfigEntry

from custom_components.llm_script import (
    async_setup,
    async_setup_entry,
    async_unload_entry,
)
from custom_components.llm_script.const import (
    CONF_API_PROMPT,
    CONF_NAME,
    CONF_SCRIPTS,
    DOMAIN,
)


def _make_entry(
    name: str = "Android Phone", api_prompt: str | None = None
) -> MockConfigEntry:
    """Return a config entry for a script group."""
    data = {
        CONF_NAME: name,
        CONF_SCRIPTS: ["script.google_maps_search"],
    }
    if api_prompt is not None:
        data[CONF_API_PROMPT] = api_prompt
    return MockConfigEntry(domain=DOMAIN, data=data)


async def test_setup_entry_creates_entity_and_api(
    hass: HomeAssistant, script_states: None
) -> None:
    """Setting up an entry adds the entity and registers the API."""
    assert await async_setup(hass, {}) is True

    entry = _make_entry()
    entry.add_to_hass(hass)
    assert await async_setup_entry(hass, entry) is True
    await hass.async_block_till_done()

    state = hass.states.get("llm_script.android_phone")
    assert state is not None
    assert state.state == "1"
    assert state.attributes["scripts"] == ["script.google_maps_search"]
    assert state.attributes["tool_domain"] == "llm_script__android_phone"

    api_ids = [api.id for api in llm.async_get_apis(hass)]
    assert "llm_script__android_phone" in api_ids


async def test_unload_entry(hass: HomeAssistant, script_states: None) -> None:
    """Unloading an entry removes the entity and unregisters the API."""
    assert await async_setup(hass, {}) is True

    entry = _make_entry()
    entry.add_to_hass(hass)
    assert await async_setup_entry(hass, entry) is True
    await hass.async_block_till_done()

    assert await async_unload_entry(hass, entry) is True
    await hass.async_block_till_done()

    # Unload keeps the registry entry (for reloads) and leaves an
    # 'unavailable' state behind; the definitive check is that the
    # component no longer manages the entity.
    component = hass.data[DOMAIN]["component"]
    assert component.get_entity("llm_script.android_phone") is None
    assert "llm_script__android_phone" not in [
        api.id for api in llm.async_get_apis(hass)
    ]


async def test_unload_without_setup(hass: HomeAssistant) -> None:
    """Unloading an entry that was never set up is a no-op."""
    entry = _make_entry()
    entry.add_to_hass(hass)
    assert await async_unload_entry(hass, entry) is True


async def test_api_prompt_defaults_and_entry_value(
    hass: HomeAssistant, script_states: None
) -> None:
    """The registered API carries the entry's prompt, defaulting to empty."""
    assert await async_setup(hass, {}) is True

    default_entry = _make_entry()
    default_entry.add_to_hass(hass)
    assert await async_setup_entry(hass, default_entry) is True

    prompt_entry = _make_entry(name="Iphone", api_prompt="Only for phone questions.")
    prompt_entry.add_to_hass(hass)
    assert await async_setup_entry(hass, prompt_entry) is True
    await hass.async_block_till_done()

    assert default_entry.runtime_data.api._api_prompt == ""
    assert prompt_entry.runtime_data.api._api_prompt == "Only for phone questions."
