"""Pytest configuration for the llm_script test suite."""

import logging

import pytest
from homeassistant.core import HomeAssistant


@pytest.fixture(autouse=True)
def suppress_sqlalchemy_logs() -> None:
    """Suppress SQLAlchemy INFO-level log spam from recorder_mock."""
    logging.getLogger("sqlalchemy.engine.Engine").setLevel(logging.WARNING)


@pytest.fixture
def script_states(hass: HomeAssistant) -> None:
    """Register fake script entity states for tests."""
    hass.states.async_set(
        "script.google_maps_search", "off", {"friendly_name": "Google Maps Search"}
    )
    hass.states.async_set(
        "script.turn_off_lights", "off", {"friendly_name": "Turn Off Lights"}
    )
