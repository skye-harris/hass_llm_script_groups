"""Context-injecting script tool for the LLM Script integration."""

from typing import Any, override

from homeassistant.components.script.llm import ScriptTool
from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm
from homeassistant.helpers.chat_session import current_session

from .const import CONTEXT_VARIABLE_KEY, DOMAIN, script_tool_name, tool_domain


class ContextScriptTool(ScriptTool):
    """A ScriptTool that injects LLM context into the script run.

    The context travels as a single namespaced run variable
    (``llm_context``) in the per-script service call, so scripts can read
    it with ``{{ llm_context.agent_id }}`` and friends. Everything else
    about the call is inherited from the core ``ScriptTool``/``ActionTool``
    machinery: description and parameter schema from the script's service
    description, area/floor selector resolution, ``blocking=True`` and
    ``return_response=True`` so ``stop:`` responses still reach the LLM.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        script_entity_id: str,
        group_name: str,
    ) -> None:
        """Initialize the tool for one script in one script group."""
        super().__init__(hass, script_entity_id)
        self.name = script_tool_name(tool_domain(group_name), script_entity_id)
        self.integration = DOMAIN

    def _context_payload(self, llm_context: llm.LLMContext) -> dict[str, Any]:
        """Build the context payload injected into the script run."""
        session = current_session.get()
        return {
            "agent_id": llm_context.agent_id,
            "conversation_id": session.conversation_id if session else None,
            "device_id": llm_context.device_id,
            "platform": llm_context.platform,
        }

    @override
    async def async_call(
        self,
        hass: HomeAssistant,
        tool_input: llm.ToolInput,
        llm_context: llm.LLMContext,
    ) -> llm.ToolResult:
        """Run the script with the LLM context injected as a run variable."""
        tool_args = {
            **tool_input.tool_args,
            CONTEXT_VARIABLE_KEY: self._context_payload(llm_context),
        }
        return await super().async_call(
            hass,
            llm.ToolInput(
                tool_name=tool_input.tool_name,
                tool_args=tool_args,
                id=tool_input.id,
                external=tool_input.external,
            ),
            llm_context,
        )
