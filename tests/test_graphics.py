import pytest

from snake import graphics as gfx
from snake.graphics import OPTIONS, PRESET_ORDER, PRESETS, Graphics


def test_the_default_is_the_richest_preset():
    assert Graphics().preset == "high"
    assert Graphics().to_dict() == PRESETS["high"]


def test_every_preset_uses_a_real_choice_for_every_option():
    for name, values in PRESETS.items():
        assert set(values) == set(OPTIONS), name
        for option, choice in values.items():
            assert choice in OPTIONS[option][1], (name, option)


def test_presets_get_richer_and_are_all_different():
    def cost(values):
        return sum(OPTIONS[o][1].index(v) for o, v in values.items())

    assert [cost(PRESETS[p]) for p in PRESET_ORDER] == sorted(
        cost(PRESETS[p]) for p in PRESET_ORDER
    )
    assert len({tuple(v.values()) for v in PRESETS.values()}) == 3


@pytest.mark.parametrize("name", PRESET_ORDER)
def test_using_a_preset_makes_it_the_preset(name):
    g = Graphics()
    g.use_preset(name)
    assert g.preset == name and g.to_dict() == PRESETS[name]


def test_changing_one_option_makes_it_custom():
    g = Graphics()
    g.adjust("shadow", -1)
    assert g.shadow == "simple" and g.preset == "custom"
    g.adjust("shadow", +1)
    assert g.preset == "high"  # and back to a preset when the choices match one again


def test_an_option_stops_at_its_ends_unless_wrapping():
    g = Graphics(effects="full")
    g.adjust("effects", +1)
    assert g.effects == "full"
    g.adjust("effects", +1, wrap=True)
    assert g.effects == "off"
    g.adjust("effects", -1)
    assert g.effects == "off"
    g.adjust("effects", -1, wrap=True)
    assert g.effects == "full"


def test_can_decrease_and_increase():
    g = Graphics(shadow="off")
    assert (g.can_decrease("shadow"), g.can_increase("shadow")) == (False, True)
    g.shadow = "simple"
    assert (g.can_decrease("shadow"), g.can_increase("shadow")) == (True, True)
    g.shadow = "soft"
    assert (g.can_decrease("shadow"), g.can_increase("shadow")) == (True, False)


def test_an_unknown_option_is_an_error():
    with pytest.raises(ValueError):
        Graphics().adjust("sparkle", +1)


def test_the_preset_steps_stop_at_the_ends_and_wrap_on_request():
    g = Graphics()
    g.use_preset("low")
    g.step_preset(-1)
    assert g.preset == "low"
    g.step_preset(+1)
    assert g.preset == "medium"
    g.step_preset(+1)
    g.step_preset(+1)
    assert g.preset == "high"
    g.step_preset(+1, wrap=True)
    assert g.preset == "low"


def test_from_custom_down_or_wrapping_goes_to_high_and_up_does_nothing():
    g = Graphics(shadow="off")
    assert g.preset == "custom"
    g.step_preset(+1)
    assert g.preset == "custom"
    g.step_preset(-1)
    assert g.preset == "high"
    g.shadow = "off"
    g.step_preset(+1, wrap=True)
    assert g.preset == "high"


def test_what_the_renderer_asks():
    assert Graphics().smooth and not Graphics(smooth_edges="off").smooth
    assert [Graphics(effects=e).effects_scale for e in ("off", "reduced", "full")] == [0, 0.4, 1]


def test_saved_choices_load_back():
    for g in (Graphics(), Graphics(shadow="off", face="simple", effects="reduced")):
        assert Graphics.from_dict(g.to_dict()) == g


def test_damaged_saved_choices_keep_the_defaults():
    assert Graphics.from_dict(None) == Graphics()
    assert Graphics.from_dict("low") == Graphics()
    loaded = Graphics.from_dict({"shadow": "off", "face": "sparkly", "effects": 3, "extra": 1})
    assert loaded == Graphics(shadow="off")


def test_labels_are_capitalised():
    assert gfx.label("simple") == "Simple"


def test_body_smoothness_runs_from_coarse_to_fine_and_high_is_the_old_spacing():
    from snake import constants as c

    choices = OPTIONS["smoothness"][1]
    assert choices == ("coarse", "normal", "fine")
    spacing = [c.SMOOTHNESS_SPACING[choice] for choice in choices]
    assert spacing == sorted(spacing, reverse=True)  # finer is closer together
    assert c.SMOOTHNESS_SPACING["fine"] == c.PATH_SPACING  # what High always drew


def test_smoothness_is_shown_on_the_performance_page_but_is_part_of_the_presets():
    assert "smoothness" in PRESETS["low"] and gfx.PERFORMANCE_OPTIONS == ("smoothness",)
    assert "smoothness" not in gfx.LOOKS_OPTIONS
    assert set(gfx.LOOKS_OPTIONS) | set(gfx.PERFORMANCE_OPTIONS) == set(OPTIONS)
    g = Graphics()
    g.adjust("smoothness", -1)
    assert g.preset == "custom"


def test_frame_rates_go_from_cheapest_to_richest_with_a_divisor_and_a_label_each():
    assert gfx.FRAME_RATES == ("third", "half", "full")
    assert [gfx.FRAME_DIVISOR[f] for f in gfx.FRAME_RATES] == [3, 2, 1]
    assert set(gfx.FRAME_RATE_LABELS) == set(gfx.FRAME_RATES)
