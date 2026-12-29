"""End-to-end test: injected context reaches the script's templates.

Sets up a real YAML script entity, runs it through ContextScriptTool and
checks that the injected ``llm_context`` run variable is readable from the
script's configured variables — proving the whole injection chain:
tool call -> per-script service -> run variables -> templates.
"""

from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import llm
from homeassistant.helpers.chat_session import ChatSession, current_session
from homeassistant.setup import async_setup_component

from custom_components.llm_script.script_tool import ContextScriptTool


async def test_injected_context_reaches_script_templates(
    hass: HomeAssistant,
) -> None:
    """A YAML script can read the llm_context variable injected by the tool."""
    assert await async_setup_component(
        hass,
        "script",
        {
            "script": {
                "echo_context": {
                    "variables": {
                        # The value of the response variable becomes the
                        # service response, so it must be a dict.
                        "echoed": {
                            "agent_id": "{{ llm_context.agent_id }}",
                            "conversation_id": "{{ llm_context.conversation_id }}",
                            "platform": "{{ llm_context.platform }}",
                        }
                    },
                    "sequence": [{"stop": "done", "response_variable": "echoed"}],
                }
            }
        },
    )
    await hass.async_block_till_done()

    tool = ContextScriptTool(hass, "script.echo_context", "Android Phone")
    token = current_session.set(ChatSession(conversation_id="conv-7"))
    try:
        result = await tool.async_call(
            hass,
            llm.ToolInput(tool_name=tool.name, tool_args={}),
            llm.LLMContext(
                platform="conversation",
                context=Context(user_id="user-123"),
                language="en",
                assistant="conversation",
                device_id=None,
                agent_id="agent-42",
            ),
        )
    finally:
        current_session.reset(token)

    assert result.data == {
        "result": {
            "agent_id": "agent-42",
            "conversation_id": "conv-7",
            "platform": "conversation",
        }
    }
