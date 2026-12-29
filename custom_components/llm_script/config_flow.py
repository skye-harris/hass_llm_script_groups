"""Config flow for the LLM Script integration."""

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .const import (
    CONF_API_PROMPT,
    CONF_NAME,
    CONF_SCRIPTS,
    DOMAIN,
    group_slug,
)

_LOGGER = logging.getLogger(__name__)


def script_options(hass: HomeAssistant) -> list[SelectOptionDict]:
    """Return select options for every script entity currently registered.

    The options are rebuilt each time the form renders, so the list stays
    fresh as scripts come and go.
    """
    return [
        SelectOptionDict(
            label=state.name or state.entity_id,
            value=state.entity_id,
        )
        for state in sorted(
            hass.states.async_all("script"),
            key=lambda state: state.name or state.entity_id,
        )
    ]


def user_step_schema(hass: HomeAssistant) -> vol.Schema:
    """Return the schema for the user step: name, scripts, optional prompt."""
    return vol.Schema(
        {
            vol.Required(CONF_NAME): str,
            vol.Optional(CONF_SCRIPTS): SelectSelector(
                SelectSelectorConfig(
                    options=script_options(hass),
                    multiple=True,
                    mode=SelectSelectorMode.DROPDOWN,
                ),
            ),
            vol.Optional(CONF_API_PROMPT, default=""): TextSelector(
                TextSelectorConfig(multiline=True),
            ),
        }
    )


def _validate_submission(
    hass: HomeAssistant, user_input: dict[str, Any]
) -> tuple[str, list[str], str, dict[str, str]]:
    """Validate a form submission.

    Returns the cleaned name, the selected scripts, the cleaned API prompt
    (empty when not set) and any form errors.
    """
    name = str(user_input.get(CONF_NAME) or "").strip()
    scripts: list[str] = list(user_input.get(CONF_SCRIPTS) or [])
    api_prompt = str(user_input.get(CONF_API_PROMPT) or "").strip()
    errors: dict[str, str] = {}

    if not name:
        errors[CONF_NAME] = "invalid_name"
    elif not scripts:
        errors["base"] = "no_scripts"
    else:
        existing = {state.entity_id for state in hass.states.async_all("script")}
        if missing := [
            script_entity_id
            for script_entity_id in scripts
            if script_entity_id not in existing
        ]:
            _LOGGER.warning("Selected scripts no longer exist: %s", ", ".join(missing))
            errors["base"] = "scripts_missing"

    return name, scripts, api_prompt, errors


class LlmScriptConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow for a script group."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow for an existing script group."""
        return LlmScriptOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the user step: group name, scripts and optional prompt."""
        errors: dict[str, str] = {}
        if user_input is not None:
            name, scripts, api_prompt, errors = _validate_submission(
                self.hass, user_input
            )
            if not errors:
                # The tool domain is derived from the name, so two groups
                # with the same slug would collide on API id and tool
                # names.
                await self.async_set_unique_id(group_slug(name))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=name,
                    data={
                        CONF_NAME: name,
                        CONF_SCRIPTS: scripts,
                        CONF_API_PROMPT: api_prompt,
                    },
                )

        schema = user_step_schema(self.hass)
        if user_input is not None and errors:
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class LlmScriptOptionsFlow(OptionsFlow):
    """Handle the options flow for an existing script group.

    This replaces the integration's former reconfigure step: it edits the
    entry's data (name, scripts, API prompt) and reloads the entry, so
    the group is reconfigured exactly as before, just through the
    options-flow UI the frontend offers for entries that support it.
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle editing an existing script group.

        Lets the user change the group's name, script selection and API
        prompt. The entry is reloaded with the new configuration.
        """
        entry = self.config_entry
        errors: dict[str, str] = {}
        if user_input is not None:
            name, scripts, api_prompt, errors = _validate_submission(
                self.hass, user_input
            )
            if not errors:
                slug = group_slug(name)
                # Unlike the user step, a collision must not abort here:
                # the user would lose their edits, so it is reported on
                # the form instead. Note that
                # _abort_if_unique_id_configured cannot be used either,
                # since an unchanged name would match this entry's own
                # unique_id.
                if any(
                    other.entry_id != entry.entry_id
                    and group_slug(str(other.data.get(CONF_NAME, ""))) == slug
                    for other in self.hass.config_entries.async_entries(DOMAIN)
                ):
                    errors["base"] = "name_in_use"
                else:
                    # The options-flow result only ever writes entry
                    # options, but this integration keeps all of its
                    # configuration in entry data, and the name also
                    # drives the unique_id, the title and the entity id.
                    # Update the entry directly and reload it, exactly
                    # like the reconfigure step this replaces.
                    self.hass.config_entries.async_update_entry(
                        entry,
                        unique_id=slug,
                        title=name,
                        data={
                            CONF_NAME: name,
                            CONF_SCRIPTS: scripts,
                            CONF_API_PROMPT: api_prompt,
                        },
                    )
                    self.hass.config_entries.async_schedule_reload(entry.entry_id)
                    return self.async_create_entry(title="", data={})

        # Pre-fill the form with the entry's current configuration,
        # dropping scripts that no longer exist.
        suggested = dict(entry.data)
        existing = {state.entity_id for state in self.hass.states.async_all("script")}
        suggested[CONF_SCRIPTS] = [
            script_entity_id
            for script_entity_id in suggested.get(CONF_SCRIPTS, [])
            if script_entity_id in existing
        ]
        schema = user_step_schema(self.hass)
        if user_input is not None and errors:
            schema = self.add_suggested_values_to_schema(schema, user_input)
        else:
            schema = self.add_suggested_values_to_schema(schema, suggested)
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
