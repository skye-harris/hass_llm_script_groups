"""Test the llm_script config flow."""

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.llm_script import async_setup
from custom_components.llm_script.config_flow import LlmScriptConfigFlow
from custom_components.llm_script.const import (
    CONF_API_PROMPT,
    CONF_NAME,
    CONF_SCRIPTS,
    DOMAIN,
)


async def test_user_step_creates_entry(
    hass: HomeAssistant, script_states: None
) -> None:
    """A name plus script selection creates a script group entry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Android Phone",
            CONF_SCRIPTS: ["script.google_maps_search"],
        },
    )
    assert result["type"] == "create_entry"
    assert result["title"] == "Android Phone"
    assert result["data"] == {
        CONF_NAME: "Android Phone",
        CONF_SCRIPTS: ["script.google_maps_search"],
        CONF_API_PROMPT: "",
    }
    await hass.async_block_till_done()


async def test_user_step_stores_api_prompt(
    hass: HomeAssistant, script_states: None
) -> None:
    """An optional API prompt is stored on the entry, stripped."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Android Phone",
            CONF_SCRIPTS: ["script.google_maps_search"],
            CONF_API_PROMPT: "  Only for phone questions.  ",
        },
    )
    assert result["type"] == "create_entry"
    assert result["data"][CONF_API_PROMPT] == "Only for phone questions."


async def test_user_step_requires_scripts(
    hass: HomeAssistant, script_states: None
) -> None:
    """Submitting without scripts re-shows the form with an error."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_NAME: "Android Phone", CONF_SCRIPTS: []},
    )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "no_scripts"


async def test_user_step_requires_name(
    hass: HomeAssistant, script_states: None
) -> None:
    """Submitting without a name re-shows the form with an error."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_NAME: "  ", CONF_SCRIPTS: ["script.google_maps_search"]},
    )
    assert result["type"] == "form"
    assert result["errors"][CONF_NAME] == "invalid_name"


async def test_user_step_rejects_stale_scripts(
    hass: HomeAssistant, script_states: None
) -> None:
    """A script that disappears between form render and submit is rejected.

    The select selector validates against the options captured when the form
    was rendered, so a script that vanishes after rendering still passes
    schema validation and must be caught by the flow handler.
    """
    hass.states.async_set("script.temp", "off", {"friendly_name": "Temp Script"})

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    hass.states.async_remove("script.temp")

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_NAME: "Android Phone", CONF_SCRIPTS: ["script.temp"]},
    )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "scripts_missing"


async def test_duplicate_group_name_aborts(
    hass: HomeAssistant, script_states: None
) -> None:
    """A second group with the same name aborts: tool domains would collide."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Android Phone",
            CONF_SCRIPTS: ["script.google_maps_search"],
        },
    )
    await hass.async_block_till_done()

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Android Phone",
            CONF_SCRIPTS: ["script.turn_off_lights"],
        },
    )
    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"


def _make_group_entry(
    name: str, scripts: list[str], unique_id: str, api_prompt: str = ""
) -> MockConfigEntry:
    """Return a config entry for a script group."""
    return MockConfigEntry(
        domain=DOMAIN,
        unique_id=unique_id,
        title=name,
        data={
            CONF_NAME: name,
            CONF_SCRIPTS: scripts,
            CONF_API_PROMPT: api_prompt,
        },
    )


async def _start_options_flow(hass: HomeAssistant, entry: MockConfigEntry) -> dict:
    """Start the options flow for the given entry."""
    return await hass.config_entries.options.async_init(entry.entry_id)


def test_config_flow_supports_options_flow_instead_of_reconfigure() -> None:
    """The flow advertises an options flow and no reconfigure step.

    The frontend offers 'Configure' on an entry when its flow supports an
    options flow, and only offers reconfigure when the flow defines a
    reconfigure step; this integration now uses the former.
    """
    entry = _make_group_entry(
        "Android Phone", ["script.google_maps_search"], "android_phone"
    )
    assert LlmScriptConfigFlow.async_supports_options_flow(entry) is True
    assert entry.supports_reconfigure is False


async def test_options_flow_updates_entry(
    hass: HomeAssistant, script_states: None
) -> None:
    """The options flow updates data, unique_id, title and entity id."""
    assert await async_setup(hass, {}) is True
    entry = _make_group_entry(
        "Android Phone", ["script.google_maps_search"], "android_phone"
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("llm_script.android_phone") is not None

    result = await _start_options_flow(hass, entry)
    assert result["type"] == "form"
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Renamed Phone",
            CONF_SCRIPTS: ["script.turn_off_lights"],
        },
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    assert entry.data == {
        CONF_NAME: "Renamed Phone",
        CONF_SCRIPTS: ["script.turn_off_lights"],
        CONF_API_PROMPT: "",
    }
    assert entry.unique_id == "renamed_phone"
    assert entry.title == "Renamed Phone"

    # The entity follows the new name; the old entity id is gone.
    state = hass.states.get("llm_script.renamed_phone")
    assert state is not None
    assert state.attributes["tool_domain"] == "llm_script__renamed_phone"
    assert hass.states.get("llm_script.android_phone") is None


async def test_options_flow_keeps_entity_id_when_target_taken(
    hass: HomeAssistant, script_states: None
) -> None:
    """Renaming onto an entity id owned by a foreign registry entry keeps ours.

    The options-flow name check only sees other config entries, so a registry
    entry without one can already own the target id. The setup-time entity-id
    sync must then keep the group's current entity id rather than collide.
    """
    assert await async_setup(hass, {}) is True
    entry = _make_group_entry(
        "Android Phone", ["script.google_maps_search"], "android_phone"
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("llm_script.android_phone") is not None

    # A foreign registry entry (no config entry behind it) owns the id the
    # group would move to when renamed.
    registry = er.async_get(hass)
    registry.async_get_or_create(
        DOMAIN, DOMAIN, "foreign-group", suggested_object_id="renamed_phone"
    )

    result = await _start_options_flow(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Renamed Phone",
            CONF_SCRIPTS: ["script.google_maps_search"],
        },
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    # The group kept its original entity id; the foreign entry kept the target.
    assert (
        registry.async_get_entity_id(DOMAIN, DOMAIN, entry.entry_id)
        == "llm_script.android_phone"
    )
    assert registry.async_get("llm_script.renamed_phone") is not None
    assert hass.states.get("llm_script.android_phone") is not None


async def test_options_flow_same_name_succeeds(
    hass: HomeAssistant, script_states: None
) -> None:
    """Editing without renaming must not collide with the entry itself."""
    entry = _make_group_entry(
        "Android Phone", ["script.google_maps_search"], "android_phone"
    )
    entry.add_to_hass(hass)

    result = await _start_options_flow(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Android Phone",
            CONF_SCRIPTS: ["script.turn_off_lights"],
        },
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    assert entry.data[CONF_SCRIPTS] == ["script.turn_off_lights"]


def _suggested_values(form_result: dict) -> dict:
    """Extract the values pre-filled into a form schema's fields."""
    suggested = {}
    for key in form_result["data_schema"].schema:
        description = getattr(key, "description", None)
        if isinstance(description, dict) and "suggested_value" in description:
            suggested[getattr(key, "schema", None)] = description["suggested_value"]
    return suggested


async def test_options_flow_updates_api_prompt(
    hass: HomeAssistant, script_states: None
) -> None:
    """The options flow updates the prompt; the form pre-fills the current one."""
    entry = _make_group_entry(
        "Android Phone",
        ["script.google_maps_search"],
        "android_phone",
        api_prompt="Old prompt",
    )
    entry.add_to_hass(hass)

    result = await _start_options_flow(hass, entry)
    assert result["type"] == "form"
    # The form pre-fills the group's current configuration.
    suggested = _suggested_values(result)
    assert suggested[CONF_NAME] == "Android Phone"
    assert suggested[CONF_API_PROMPT] == "Old prompt"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Android Phone",
            CONF_SCRIPTS: ["script.google_maps_search"],
            CONF_API_PROMPT: "New prompt",
        },
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    assert entry.data[CONF_API_PROMPT] == "New prompt"


async def test_options_flow_legacy_entry_without_prompt(
    hass: HomeAssistant, script_states: None
) -> None:
    """An entry created before the prompt field existed edits fine."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="android_phone",
        title="Android Phone",
        data={
            CONF_NAME: "Android Phone",
            CONF_SCRIPTS: ["script.google_maps_search"],
        },
    )
    entry.add_to_hass(hass)

    result = await _start_options_flow(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Android Phone",
            CONF_SCRIPTS: ["script.google_maps_search"],
        },
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    assert entry.data[CONF_API_PROMPT] == ""


async def test_options_flow_rejects_name_collision(
    hass: HomeAssistant, script_states: None
) -> None:
    """Renaming onto another group's name is a form error, not an abort."""
    entry_a = _make_group_entry(
        "Android Phone", ["script.google_maps_search"], "android_phone"
    )
    entry_b = _make_group_entry("Iphone", ["script.turn_off_lights"], "iphone")
    entry_a.add_to_hass(hass)
    entry_b.add_to_hass(hass)

    result = await _start_options_flow(hass, entry_a)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_NAME: "Iphone",
            CONF_SCRIPTS: ["script.google_maps_search"],
        },
    )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "name_in_use"


async def test_options_flow_requires_scripts(
    hass: HomeAssistant, script_states: None
) -> None:
    """The options form validates its submission like the user step."""
    entry = _make_group_entry(
        "Android Phone", ["script.google_maps_search"], "android_phone"
    )
    entry.add_to_hass(hass)

    result = await _start_options_flow(hass, entry)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={CONF_NAME: "Android Phone", CONF_SCRIPTS: []},
    )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "no_scripts"
