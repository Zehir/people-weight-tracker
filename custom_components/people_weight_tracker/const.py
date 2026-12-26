"""Constants for People Weight Tracker."""

DOMAIN = "people_weight_tracker"

EVENT_WEIGHING = f"{DOMAIN}_weighing"
SIGNAL_HISTORY = f"{DOMAIN}_history"

PANEL_PATH = "people-weight-tracker"

CONF_SCALES = "scales"  # weight sensors followed, in the options of the config entry

# People and settings, in the storage
CONF_PEOPLE = "people"
CONF_APPROXIMATE_WEIGHT = "approximate_weight"
CONF_COLOR = "color"
CONF_TOLERANCE = "tolerance"
CONF_SHOW_PERSON_WEIGHT = "show_person_weight"
DEFAULT_TOLERANCE = 3.0  # kg

# Colors given to people in this order. Checked together for contrast in light
# and dark themes, and for color blindness between neighbors.
COLORS = (
    "#338ced",
    "#e76624",
    "#00a888",
    "#d28e05",
    "#e24d8b",
    "#0aac23",
    "#9887ef",
    "#eb6263",
)
