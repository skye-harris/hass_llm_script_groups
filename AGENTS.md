# AGENTS.md

## Environment

- **Virtualenv: `.venv-container/`** (Python 3.14) — this is the venv to use
  for everything in this repo. Do not use a system Python or create another
  one. Recreate if ever missing (or to match CI exactly):
  `python3.14 -m venv .venv-container && .venv-container/bin/python -m pip install -r requirements.txt`
- **Dependencies float on purpose** — `requirements.txt` uses `>=` ranges
  (`homeassistant>=2026.12.3`, `pytest-homeassistant>=2026.12.3`) and leaves
  `habluetooth` uncapped (pytest-homeassistant pins its own compatible
  version, e.g. `habluetooth==7.2.1` for 2026.12.4). Do NOT tighten these
  back to `==` pins: we want CI to fail when things upstream change — a new
  HA / pytest-homeassistant / dependency release that breaks the suite is
  the intended early-warning signal, not noise. When CI goes red after an
  upstream bump, adapt the integration/tests to the new API; don't re-pin
  to silence it.
- `flake8` is in `requirements.txt` because the `python-app` workflow's lint
  step runs it and GitHub runners don't preinstall it — don't drop it.
- Reference repos on this machine:
  - `/src/llm_intents` — the integration this project is modelled on
    (API-per-entry registration, config flow style, test layout, house style).
  - `/src/homeassistant-core` — HA core source (2027.1.0.dev0). Note the
    installed runtime here is the stable PyPI `homeassistant` that
    `requirements.txt` currently resolves to (2026.12.4 at the time of
    writing) in `.venv-container`; check the venv's copy when in doubt about
    API shape.

## Commands

- **Test**: `.venv-container/bin/python -m pytest` (27 tests, ~1s)
- **Single file**: `.venv-container/bin/python -m pytest tests/test_script_tool.py -v`
- **Lint**: `.venv-container/bin/ruff check .`
- **Format**: `.venv-container/bin/ruff format .` (CI-style check:
  `.venv-container/bin/ruff format . --check`)
- Ruff runs with `select = ["ALL"]`; keep docstrings and type annotations on
  everything, matching the surrounding modules. `pyproject.toml` also has a
  `[tool.mypy]` block, but mypy is NOT installed in the venv — don't try to
  run it.

## Architecture

- `custom_components/llm_script/` — the integration (domain `llm_script`).
  Groups are called **script groups**; "tool" describes only the LLM-facing
  side (tool domain, tool names):
  - `const.py`: naming scheme helpers (`group_slug`, `tool_domain`,
    `script_tool_name`), `CONTEXT_VARIABLE_KEY`, `API_PROMPT` (the default
    empty prompt), `CONF_API_PROMPT`.
  - `config_flow.py`: user step (name + multi-select of all script entities
    + optional multi-line API prompt, options rebuilt at every form render)
    plus an options flow (`LlmScriptOptionsFlow`, wired via
    `async_get_options_flow`) for existing entries in place of a reconfigure
    step — pre-filled, same validation; name collisions with *other* entries
    are a form error, not an abort — `_abort_if_unique_id_configured` would
    match the entry's own unique_id. An options-flow create-entry result
    only writes entry *options*, so the step updates the entry directly
    (data/title/unique_id) and schedules the reload itself.
  - `__init__.py`: `EntityComponent` (custom domain) + one `ScriptGroupAPI`
    registered per config entry via `llm.async_register_api`; also syncs the
    entity id to the current group name on every setup (see gotchas).
  - `api.py`: `ScriptGroupAPI(llm.API)` — builds tools **lazily per request**
    (the script's parameter schema comes from the service description cache,
    which only exists once the script entity is loaded); skips scripts that
    vanished since configuration. The instance's `api_prompt` is the
    per-group prompt from the entry data (default `API_PROMPT` = `""`).
  - `script_tool.py`: `ContextScriptTool(ScriptTool)` — overrides the tool
    name and injects the `llm_context` run variable into the per-script
    service call; everything else inherits from core `ScriptTool`/
    `ActionTool`.
  - `script_group.py`: `ScriptGroupEntity` — one entity per entry on the
    custom `llm_script` domain; state = script count.

## Testing

- Pytest runs with `asyncio_mode = auto` (setup.cfg) — no
  `@pytest.mark.asyncio` decorators needed.
- `tests/conftest.py` provides a `script_states` fixture that registers the
  fake script entities (`script.google_maps_search`,
  `script.turn_off_lights`) the config-flow/API tests select from.

## Naming scheme (do not change without asking)

| Thing | Value | Example (group "android phone") |
|---|---|---|
| Integration domain | `llm_script` | `custom_components/llm_script/` |
| Tool domain | `llm_script__<group_slug>` | `llm_script__android_phone` |
| API id | same as tool domain | `llm_script__android_phone` |
| Tool name | `<tool_domain>__<script_object_id>` | `llm_script__android_phone__google_maps_search` |
| Injected variable | `llm_context` | `{{ llm_context.agent_id }}` |

## Gotchas

- **Tool names join tool domain and script object id with `__`**, so they
  stay within the `^[a-zA-Z0-9_-]{1,64}$` set OpenAI-style providers accept.
  HA does not sanitize tool names; those providers' 64-character cap still
  applies.
- `llm_context` is injected as ONE namespaced run variable on purpose.
  Engine-owned names must never be injected as top-level keys: `context`
  (always overwritten by the script engine), `this`, `wait`, `trigger`,
  `repeat`. A script that defines its own `llm_context` variable loses to the
  injected one (run variables beat config variables).
- The `llm_context` payload is deliberately trimmed to `agent_id`,
  `conversation_id`, `device_id` and `platform` — don't add fields without
  asking. `conversation_id` comes from the `chat_session` context var, the
  rest from `LLMContext`; missing values degrade to `None`, never raise.
- Renaming a group via the options flow: the entity registry entry is keyed
  by unique_id, so it keeps the OLD entity id across reloads —
  `_async_sync_entity_id()` in `__init__.py` moves it to the new slug on
  every setup and removes the `unavailable` ghost states left behind by the
  preceding unload (and by any since-removed group under the target id).
- Testing the options flow: it schedules the reload itself via
  `ConfigEntries.async_schedule_reload` → `ConfigEntries.async_reload`,
  which only runs fully for an entry set up via the real machinery
  (`async_setup(hass, {})` + `hass.config_entries.async_setup(entry.entry_id)`).
  Calling `async_setup_entry` directly leaves the entry un-LOADED and the
  reload silently no-ops — assert entity effects only in full-machinery tests.
- A script `stop:` `response_variable` value becomes the service response
  verbatim, so with `return_response=True` it must be a dict.
- Unload keeps the entity registry entry (HA behavior for reloads) and leaves
  an `unavailable` state behind; assert removal via the `EntityComponent`,
  not via states or the registry.
- `llm.async_register_api` raises on duplicate API ids — that's why the config
  flow aborts on a slug collision (`async_set_unique_id`).
- Entities on the custom domain need `_attr_should_poll = False` or the test
  harness reports a lingering polling timer.
- Service data travels as JSON-serializable values only — keep the
  `llm_context` payload to primitives.