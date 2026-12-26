# People Weight Tracker

[![Home Assistant minimum version](https://img.shields.io/badge/Home%20Assistant-2025.10%2B-%232C3E50?logo=homeassistant&logoColor=41BDF5&style=for-the-badge)](https://www.home-assistant.io/)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-%232C3E50?logo=homeassistantcommunitystore&logoColor=41BDF5&style=for-the-badge)](https://hacs.xyz/docs/faq/custom_repositories/)
[![Validate](https://img.shields.io/github/actions/workflow/status/Zehir/people-weight-tracker/validate.yml?branch=main&label=Validate&style=for-the-badge&color=2980B9)](https://github.com/Zehir/people-weight-tracker/actions/workflows/validate.yml)
[![GitHub Sponsors](https://img.shields.io/github/sponsors/Zehir?style=for-the-badge&color=16A085)](https://github.com/sponsors/Zehir)

Home Assistant integration that keeps **the weight history of each person** using your bathroom scales, whatever their brand: weighings are assigned to the right person on their own, you choose when in doubt, and mistakes can be corrected.

Everything stays in Home Assistant. Requires [Home Assistant 2025.10](https://www.home-assistant.io/)+ and a scale that already has a weight sensor there.

<p align="center">
  <img src="https://raw.githubusercontent.com/Zehir/people-weight-tracker/main/custom_components/people_weight_tracker/brand/icon@2x.png" width="160" />
</p>

> 🇫🇷 **En français :** intégration Home Assistant qui garde **l'historique du poids de chaque personne**, quelle que soit la marque du pèse-personne. Les pesées sont attribuées automatiquement, vous choisissez en cas de doute, et les erreurs se corrigent depuis une page ou une carte de tableau de bord. L'interface est en français.

## Installation

### HACS

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Zehir&repository=people-weight-tracker&category=integration)

Or by hand:

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/Zehir/people-weight-tracker`, category **Integration**.
2. Install **People Weight Tracker**, then restart Home Assistant.

### Manual

Copy `custom_components/people_weight_tracker` into your `config/custom_components/` folder, then restart Home Assistant.

## Setup

Under **Settings → Devices & services → Add integration**, choose **People Weight Tracker**, then the weight sensors of your scales. Then add people, on the [page](#page-and-card) or with **Configure**.

## Scales

Any sensor with the device class `weight` can be followed, in any unit of mass. You can follow several scales: they share the same people, so whichever scale someone uses, the weighing goes to the same history.

| | [Terraillon BLE](https://github.com/Zehir/terraillon-ble) | Any other weight sensor |
|---|---|---|
| Time of the weighing | From the scale | When the sensor changed |
| Weighings made while Home Assistant was off | All of them | The last one at most |
| Same weight twice in a row | Two weighings | One, unless the sensor goes back to 0 in between |

With another sensor, the weight is stored once it has stayed the same for 10 seconds, as some scales report it while it settles. What the sensor says when you choose it is not counted, only what comes next.

## People

On the page, or under **Settings → Devices & services → People Weight Tracker → Configure**, you can:

- **Add, edit or remove a person.** An approximate weight helps to recognize them until their first weighing.
- **Assign or delete weighings.** Pick one or more weighings, then who they belong to, or delete them.
- **Settings**: the scales to follow, and the tolerance, 3 kg by default.

A new weighing is assigned on its own when a single person's weight, taken from their closest weighing in time, is within the tolerance. When several people match, or none, it waits for you to assign it. The same goes while someone's weight is unknown (no weighing and no approximate weight).

Once there is at least one person, a **Weighings** device appears with:

| Entity | Description |
|---|---|
| `sensor.weighings_weight_<person>` | Latest weight of this person |
| `sensor.weighings_to_assign` | Number of weighings assigned to nobody |
| `select.weighings_last_weighing_by` | Who the latest weighing belongs to: pick someone to assign or correct it from a dashboard |

(Entity IDs are in English whatever the language of Home Assistant.)

Weighings are kept when you stop following a scale, or remove it from Home Assistant. They are even kept when you remove People Weight Tracker, and come back if you add it again. To erase them, remove the people along with their weighings, and delete the weighings to assign, before removing People Weight Tracker.

## Page and card

The device page has a link (**Visit**) to a page listing the weighings: each one to assign is shown with its weight, its time and one button per person, then a graph of everyone (30 days, 90 days, 1 year or everything), each with their color: click a name to hide or show someone. Click a point to see the weighing, change who it belongs to or delete it. Administrators also get the settings there: people and their colors, scales to follow, tolerance, and whether the buttons to assign a weighing show the weight of each person. The card has its own option for the latter, and one to hide the graph, in its visual editor.

The same content is available as a dashboard card, **People Weight Tracker** in the card picker, with nothing else to install:

```yaml
type: custom:people-weight-tracker-card
title: Weighings        # optional
show_chart: false       # optional, hide the graph
show_person_weight: false   # optional, hide the weight under each name when assigning
```

The page and the card are not limited to administrators: every user of Home Assistant can see, assign and delete weighings there. Only administrators can change the settings.

Weights are shown in kilograms there. The sensors follow the unit you choose for them.

## Graphs

There are three places to see the weight of someone over time:

| Where | Follows corrections | Time of each weighing |
|---|---|---|
| **Weighings page and card** | Yes | Exact |
| **Statistics graph** card, with the statistic `<person> (People Weight Tracker)` | Yes | Rounded to the hour |
| **Sensor history** (its details, History panel) | **No** | When Home Assistant received it |

Home Assistant has no way to correct the history of a sensor: after deleting or reassigning a weighing, the sensor shows the right weight again but its history keeps the wrong value, until it is purged (after 10 days by default).

If that bothers you, keep the sensors but don't record their history. In `configuration.yaml` (complete your `recorder:` section if you already have one):

```yaml
recorder:
  exclude:
    entity_globs:
      - sensor.weighings_weight_*
```

Restart Home Assistant, then run this action once, under **Developer tools → Actions**, to erase what was already recorded:

```yaml
action: recorder.purge_entities
data:
  entity_globs:
    - sensor.weighings_weight_*
  keep_days: 0
```

What you lose: the graph in the details of these sensors, and these sensors in the History panel. Their current value, the statistics and the graphs of the page and card are not affected.

## Event and actions

Every weighing stored fires an event `people_weight_tracker_weighing`:

```yaml
weighing_id: "3f0c..."
weight: 72.4            # kg
timestamp: "2026-12-13T19:57:25+00:00"
scale: Bathroom scale
person: Alice           # null when in doubt
latest: true            # false for an older weighing received late
```


| Action | Description |
|---|---|
| `people_weight_tracker.get_weighings` | Returns the weighings, optionally of one `person` or only the `unassigned` ones |
| `people_weight_tracker.assign_weighing` | Assigns `weighing_id` to `person` (a name), or to nobody without it |
| `people_weight_tracker.delete_weighing` | Deletes `weighing_id` |

For example, to be asked on your phone when in doubt:

```yaml
mode: parallel
triggers:
  - trigger: event
    event_type: people_weight_tracker_weighing
    event_data:
      latest: true
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.person is none }}"
actions:
  - variables:
      id: "{{ trigger.event.data.weighing_id }}"
  - action: notify.mobile_app_my_phone
    data:
      message: "{{ trigger.event.data.weight }} kg: who is it?"
      data:
        actions:
          - action: "ALICE_{{ id }}"
            title: Alice
          - action: "BOB_{{ id }}"
            title: Bob
  - wait_for_trigger:
      - trigger: event
        event_type: mobile_app_notification_action
        event_data:
          action: "ALICE_{{ id }}"
      - trigger: event
        event_type: mobile_app_notification_action
        event_data:
          action: "BOB_{{ id }}"
    timeout: "12:00:00"
    continue_on_timeout: false
  - action: people_weight_tracker.assign_weighing
    data:
      weighing_id: "{{ id }}"
      person: "{{ 'Alice' if wait.trigger.event.data.action.startswith('ALICE') else 'Bob' }}"
```

## Support

Bugs and ideas go to [GitHub issues](https://github.com/Zehir/people-weight-tracker/issues). If this integration is useful to you, you can support its development through [GitHub Sponsors](https://github.com/sponsors/Zehir).

## Credits

The code of this integration was entirely generated by Claude Opus 5.6.

## License

[MIT](LICENSE.md) © Zehir
