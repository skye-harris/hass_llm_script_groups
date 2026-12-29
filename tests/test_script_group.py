"""Test the script group entity."""

from custom_components.llm_script.script_group import ScriptGroupEntity


def test_entity_state_and_attributes() -> None:
    """The entity reports the script count, scripts and tool domain."""
    entity = ScriptGroupEntity(
        "entry-1", "Android Phone", ["script.google_maps_search", "script.a"]
    )
    assert entity.name == "Android Phone"
    assert entity.unique_id == "entry-1"
    assert entity.state == 2
    assert entity.extra_state_attributes == {
        "scripts": ["script.google_maps_search", "script.a"],
        "tool_domain": "llm_script__android_phone",
    }
