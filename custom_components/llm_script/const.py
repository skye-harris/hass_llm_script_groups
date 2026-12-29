"""Constants for the LLM Script integration."""

from homeassistant.core import split_entity_id
from homeassistant.util import slugify

DOMAIN = "llm_script"

CONF_NAME = "name"
CONF_SCRIPTS = "scripts"
CONF_API_PROMPT = "api_prompt"

# The single script run variable under which the injected LLM context is
# delivered. Namespacing everything under one key avoids collisions with the
# script's own fields/variables and with the engine-owned names (`context`,
# `this`, `wait`, `trigger`, `repeat`).
CONTEXT_VARIABLE_KEY = "llm_context"

# Default API prompt for script groups that do not configure one of their
# own. Groups can set a custom prompt via the config flow / options flow.
API_PROMPT = ""

# OpenAI-style providers accept tool names of at most 64 characters; generated
# tool names are capped at this length.
TOOL_NAME_MAX_LENGTH = 64


def group_slug(name: str) -> str:
    """Return the snake_case slug identifying a script group."""
    return slugify(name)


def tool_domain(name: str) -> str:
    """Return the tool domain for a script group name.

    The tool domain is the integration domain followed by the snake_case
    group name, separated by a double underscore, e.g.
    ``llm_script__android_phone``.
    """
    return f"{DOMAIN}__{group_slug(name)}"


def script_tool_name(group_tool_domain: str, script_entity_id: str) -> str:
    """Return the tool name for a script within a tool domain.

    The tool domain and the script object id are joined with a double
    underscore, so the name stays within the character set OpenAI-style
    providers accept. The result is capped at TOOL_NAME_MAX_LENGTH, the
    limit those providers enforce. Example:
    ``llm_script__android_phone__google_maps_search``.
    """
    name = f"{group_tool_domain}__{split_entity_id(script_entity_id)[1]}"
    return name[:TOOL_NAME_MAX_LENGTH]
