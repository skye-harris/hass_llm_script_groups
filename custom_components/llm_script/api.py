"""The Script Group API for the LLM Script integration."""

import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers import llm
from homeassistant.helpers.llm import selector_serializer

from .const import API_PROMPT, tool_domain
from .script_tool import ContextScriptTool

_LOGGER = logging.getLogger(__name__)


class ScriptGroupAPI(llm.API):
    """Expose one script group's scripts as LLM tools.

    One instance per config entry. The API id is the group's tool domain
    (``llm_script__<group_slug>``), so conversation agents can enable a
    group like any other registered API.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        name: str,
        scripts: list[str],
        api_prompt: str = API_PROMPT,
    ) -> None:
        """Initialize the API for one script group."""
        super().__init__(hass=hass, id=tool_domain(name), name=name)
        self._group_name = name
        self._scripts = list(scripts)
        self._api_prompt = api_prompt

    async def async_get_api_instance(
        self, llm_context: llm.LLMContext
    ) -> llm.APIInstance:
        """Return an API instance with one tool per configured script.

        Tools are built lazily per request: a script's parameter schema
        comes from the service description cache, which only exists once
        the script entity is loaded. Scripts that vanished since the group
        was configured are skipped with a warning.
        """
        tools: list[llm.Tool] = []
        for script_entity_id in self._scripts:
            if self.hass.states.get(script_entity_id) is None:
                _LOGGER.warning(
                    "Skipping missing script %s in script group %s",
                    script_entity_id,
                    self._group_name,
                )
                continue
            tools.append(
                ContextScriptTool(self.hass, script_entity_id, self._group_name)
            )

        return llm.APIInstance(
            api=self,
            api_prompt=self._api_prompt,
            llm_context=llm_context,
            tools=tools,
            custom_serializer=selector_serializer,
        )
