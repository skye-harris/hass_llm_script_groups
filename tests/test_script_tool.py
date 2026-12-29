"""Test the context-injecting script tool."""

from typing import Any

from homeassistant.core import (
    Context,
    HomeAssistant,
    ServiceCall,
    ServiceRegistry,
    SupportsResponse,
)
from homeassistant.helpers import llm
from homeassistant.helpers.chat_session import ChatSession, current_session

from custom_components.llm_script.const import CONTEXT_VARIABLE_KEY, DOMAIN
from custom_components.llm_script.script_tool import ContextScriptTool


def _llm_context() -> llm.LLMContext:
    """Return a representative LLM context."""
    return llm.LLMContext(
        platform="conversation",
        context=Context(user_id="user-123"),
        language="en",
        assistant="conversation",
        device_id="device-7",
        agent_id="agent-42",
    )


def _register_capture_service(
    hass: HomeAssistant, service_name: str, captured: list[ServiceCall]
) -> None:
    """Register a script service that captures its calls and responds."""

    async def _handler(service: ServiceCall) -> dict[str, Any]:
        """Capture the service call and return a response."""
        captured.append(service)
        return {"response": "ok"}

    registry: ServiceRegistry = hass.services
    registry.async_register(
        "script", service_name, _handler, supports_response=SupportsResponse.OPTIONAL
    )


async def test_tool_name(hass: HomeAssistant, script_states: None) -> None:
    """The tool name joins tool domain and script object id with double underscores."""
    tool = ContextScriptTool(hass, "script.google_maps_search", "Android Phone")
    assert tool.name == "llm_script__android_phone__google_maps_search"
    assert tool.integration == DOMAIN


async def test_tool_name_capped_at_64_chars(
    hass: HomeAssistant, script_states: None
) -> None:
    """A long group name still yields a tool name within the 64-char provider cap."""
    long_group_name = "A group whose slug plus the script id would run way past"
    tool = ContextScriptTool(hass, "script.google_maps_search", long_group_name)
    # The uncapped name would be far longer; the cap truncates it to exactly 64.
    assert len(tool.name) == 64
    assert tool.name.startswith("llm_script__")


async def test_async_call_injects_context(
    hass: HomeAssistant, script_states: None
) -> None:
    """The service call carries the tool args plus the llm_context variable."""
    tool = ContextScriptTool(hass, "script.google_maps_search", "Android Phone")
    captured: list[ServiceCall] = []
    _register_capture_service(hass, "google_maps_search", captured)
    original_args = {"query": "sydney"}

    token = current_session.set(ChatSession(conversation_id="conv-9"))
    try:
        result = await tool.async_call(
            hass,
            llm.ToolInput(tool_name=tool.name, tool_args=original_args),
            _llm_context(),
        )
    finally:
        current_session.reset(token)

    assert result.data == {"result": {"response": "ok"}}
    # The caller's args dict must not be mutated.
    assert "llm_context" not in original_args

    assert len(captured) == 1
    data = captured[0].data
    assert data is not None
    assert data["query"] == "sydney"
    # Only the agreed context fields are injected.
    assert data[CONTEXT_VARIABLE_KEY] == {
        "agent_id": "agent-42",
        "conversation_id": "conv-9",
        "device_id": "device-7",
        "platform": "conversation",
    }


async def test_async_call_without_session(
    hass: HomeAssistant, script_states: None
) -> None:
    """A missing chat session degrades conversation_id to None."""
    tool = ContextScriptTool(hass, "script.turn_off_lights", "Group")
    captured: list[ServiceCall] = []
    _register_capture_service(hass, "turn_off_lights", captured)

    await tool.async_call(
        hass,
        llm.ToolInput(tool_name=tool.name, tool_args={}),
        llm.LLMContext(
            platform="intent",
            context=None,
            language=None,
            assistant="conversation",
            device_id=None,
            agent_id=None,
        ),
    )

    assert len(captured) == 1
    data = captured[0].data
    assert data is not None
    assert data[CONTEXT_VARIABLE_KEY] == {
        "agent_id": None,
        "conversation_id": None,
        "device_id": None,
        "platform": "intent",
    }
