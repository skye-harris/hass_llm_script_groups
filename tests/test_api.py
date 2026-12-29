"""Test the script group API."""

from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import llm

from custom_components.llm_script.api import ScriptGroupAPI


def _llm_context() -> llm.LLMContext:
    """Return a representative LLM context."""
    return llm.LLMContext(
        platform="conversation",
        context=Context(user_id="user-123"),
        language="en",
        assistant="conversation",
        device_id=None,
        agent_id="agent-42",
    )


async def test_api_id_and_tools(hass: HomeAssistant, script_states: None) -> None:
    """The API exposes one tool per existing script and skips missing ones."""
    api = ScriptGroupAPI(
        hass,
        "Android Phone",
        ["script.google_maps_search", "script.gone"],
    )
    assert api.id == "llm_script__android_phone"
    assert api.name == "Android Phone"

    instance = await api.async_get_api_instance(_llm_context())
    assert [tool.name for tool in instance.tools] == [
        "llm_script__android_phone__google_maps_search"
    ]
    # No prompt configured: the instance carries the empty default.
    assert instance.api_prompt == ""


async def test_api_custom_prompt(hass: HomeAssistant, script_states: None) -> None:
    """A group can configure its own API prompt."""
    api = ScriptGroupAPI(
        hass,
        "Android Phone",
        ["script.google_maps_search"],
        api_prompt="Only call these tools when asked about the phone.",
    )
    instance = await api.async_get_api_instance(_llm_context())
    assert instance.api_prompt == "Only call these tools when asked about the phone."


async def test_api_instance_without_scripts(hass: HomeAssistant) -> None:
    """An API with all scripts missing yields an empty tool list."""
    api = ScriptGroupAPI(hass, "Empty Group", ["script.gone"])
    instance = await api.async_get_api_instance(_llm_context())
    assert instance.tools == []
