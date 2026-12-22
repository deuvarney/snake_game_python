"""Graphics options: how much the game draws, so a slow device can draw less. No pygame.

Each option has choices from the cheapest to the richest. A preset (Low, Medium, High) is a
set of choices for all of them; any other mix is "Custom". The renderer reads these each frame.
"""

from dataclasses import dataclass, fields

# name -> (what the settings page calls it, its choices from cheapest to richest)
OPTIONS: dict[str, tuple[str, tuple[str, ...]]] = {
    "smooth_edges": ("Smooth edges", ("off", "on")),  # draw the snake at 2x and scale it down
    "smoothness": ("Body smoothness", ("coarse", "normal", "fine")),  # how many circles the body is
    "body": ("Body shading", ("simple", "full")),  # three shading layers or five
    "shadow": ("Shadow", ("off", "simple", "soft")),
    "effects": ("Effects", ("off", "reduced", "full")),  # flying bits, confetti, flash, shake
    "face": ("Face", ("simple", "full")),  # simple has no tongue and no open mouth
}

PRESETS: dict[str, dict[str, str]] = {
    "low": {"smooth_edges": "off", "smoothness": "coarse", "body": "simple", "shadow": "off", "effects": "off", "face": "simple"},
    "medium": {"smooth_edges": "on", "smoothness": "normal", "body": "simple", "shadow": "simple", "effects": "reduced", "face": "full"},
    "high": {"smooth_edges": "on", "smoothness": "fine", "body": "full", "shadow": "soft", "effects": "full", "face": "full"},
}  # fmt: skip
# Shown on the Performance page rather than the Graphics page, but part of the presets all the same.
PERFORMANCE_OPTIONS = ("smoothness",)
LOOKS_OPTIONS = tuple(option for option in OPTIONS if option not in PERFORMANCE_OPTIONS)

# How often to draw, as a share of the display's refreshes. Not part of the presets: it depends on
# the screen (a 144 Hz one wants every 2nd), not on how rich the picture is. Cheapest first.
FRAME_RATES = ("third", "half", "full")
FRAME_RATE_LABELS = {"third": "Third", "half": "Half", "full": "Full"}  # of the refreshes
FRAME_DIVISOR = {"third": 3, "half": 2, "full": 1}
PRESET_ORDER = ("low", "medium", "high")
CUSTOM = "custom"

# How much of the flying bits and shaking each choice of "effects" keeps.
EFFECTS_SCALE = {"off": 0.0, "reduced": 0.4, "full": 1.0}


def label(choice: str) -> str:
    return choice.capitalize()


@dataclass
class Graphics:
    """The choice made for each option. The default is the richest, High."""

    smooth_edges: str = "on"
    smoothness: str = "fine"
    body: str = "full"
    shadow: str = "soft"
    effects: str = "full"
    face: str = "full"

    # --- what the renderer asks ---------------------------------------------------------------

    @property
    def smooth(self) -> bool:
        return self.smooth_edges == "on"

    @property
    def effects_scale(self) -> float:
        return EFFECTS_SCALE[self.effects]

    # --- presets ------------------------------------------------------------------------------

    @property
    def preset(self) -> str:
        """ "low", "medium" or "high" if the choices match one exactly, otherwise "custom"."""
        mine = self.to_dict()
        return next((name for name, values in PRESETS.items() if values == mine), CUSTOM)

    def use_preset(self, name: str) -> None:
        for option, choice in PRESETS[name].items():
            setattr(self, option, choice)

    def step_preset(self, step: int, wrap: bool = False) -> None:
        """Go to the next preset up (+1) or down (-1), stopping at the ends unless wrap comes
        round. From Custom, down or wrapping goes to High (the richest, nearest the defaults)
        and up does nothing."""
        current = self.preset
        if current == CUSTOM:
            if step < 0 or wrap:
                self.use_preset("high")
            return
        index = PRESET_ORDER.index(current) + step
        index = index % len(PRESET_ORDER) if wrap else min(max(index, 0), len(PRESET_ORDER) - 1)
        self.use_preset(PRESET_ORDER[index])

    # --- single options -----------------------------------------------------------------------

    def adjust(self, option: str, step: int, wrap: bool = False) -> None:
        """Move one option a choice up or down; with wrap, past the end comes round."""
        if option not in OPTIONS:
            raise ValueError(f"no such graphics option: {option}")
        choices = OPTIONS[option][1]
        index = choices.index(getattr(self, option)) + step
        index = index % len(choices) if wrap else min(max(index, 0), len(choices) - 1)
        setattr(self, option, choices[index])

    def can_decrease(self, option: str) -> bool:
        return OPTIONS[option][1].index(getattr(self, option)) > 0

    def can_increase(self, option: str) -> bool:
        choices = OPTIONS[option][1]
        return choices.index(getattr(self, option)) < len(choices) - 1

    # --- saving -------------------------------------------------------------------------------

    def to_dict(self) -> dict[str, str]:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def from_dict(cls, data: object) -> "Graphics":
        """Read saved choices, keeping the default for anything missing or not a real choice."""
        graphics = cls()
        if isinstance(data, dict):
            for option, (_, choices) in OPTIONS.items():
                if data.get(option) in choices:
                    setattr(graphics, option, data[option])
        return graphics
