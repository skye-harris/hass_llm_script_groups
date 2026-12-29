# LLM Script Groups

Home Assistant custom integration that allows creating groups of scripts that can be exposed separately to your
LLM-backed conversation agents.

As standard, exposing your scripts to your conversation agents is an all-or-nothing affair.
Scripts are exposed as part of the AssistAPI (aka `Device control`), and conversation agents can only add that as a
whole, and not select which scripts are exposed to which agents.

This integration aims to resolve this by creating groupings of scripts, with each one exposed to your conversation
agents as a separate tool API.
Conversation Agents can select one or more of these in their configuration flow, and bring-in only the tools that that
particular agent should have.

Additionally, LLM request context is forwarded to scripts exposed by this integration when they are called by the LLM.
This allows your scripts to be aware of the device that the request has been made via, along with some details of the
conversation pipeline making the request.

## Installation

[![image](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=skye-harris&repository=hass_llm_script_groups&category=integration)

**Manual:** copy `custom_components/llm_script` into your `config/custom_components/` directory and restart Home Assistant.

## Configuration

1. **Settings → Devices & Services → Add Integration → LLM Script Groups**.
2. Enter a name, select the scripts the group should expose, optionally set an
   API prompt that will be included in your conversation agents system prompt.
3. Save. An entity for your script group is created and registered as LLM tools with Home Assistant.
4. Enable the API in your conversation agent's configuration.

## Additional Script Context

Each tool call injects an `llm_context` variable into the script run with the following attributes:

| Attribute         | Description                                                            |
|-------------------|------------------------------------------------------------------------|
| `agent_id`        | The conversation agent / AI task entity ID                             |
| `conversation_id` | The current conversation ID                                            |
| `device_id`       | Device ID, if the request came from a voice satellite or companion app |
| `platform`        | The conversation agent integration handling the request                |

Example script that starts Google Maps navigation on an Android phone that made the request:

```yaml
description: Start navigation to a destination in Google Maps on the phone.
fields:
  destination:
    required: true
    selector:
      text: null
sequence:
  - variables:
      notify_entity: >-
        {{ (device_entities(llm_context.device_id) | select('match', '^notify\\.')) | list | first }}
      notify_service: notify.mobile_app_{{ notify_entity.split('.', 1)[1] }}
  - action: '{{ notify_service }}'
    data:
      message: command_activity
      data:
        intent_package_name: com.google.android.apps.maps
        intent_action: android.intent.action.VIEW
        intent_uri: google.navigation:q={{ destination | urlencode }}
alias: Navigate Google Maps
```

## Important Information

- **Do not also expose a script to Assist via the regular means** (the built-in Assist API's script exposure). An agent
  with both enabled would see the same script twice.
- **Two groups containing the same script enabled on one agent** give that agent multiple copies of the tool.
  Be careful with your groupings here and if adding the same script to multiple groups, be careful when applying these
  to your conversation agents.

## Additionally

This integration may go through a few small tweaks as I test it out internally however its core functionality is otherwise working as intended.
Bug fixes will be handled but it's unlikely to see any major changes or new features added as I otherwise consider its functionality simple and _"complete"_.

Ideally, this kind of functionality will come to exist natively within Home Assistant and this integration will no longer be required :)

If you find this integration useful and would like to support my work, please consider [buying me a coffee](https://www.buymeacoffee.com/skyeharris).