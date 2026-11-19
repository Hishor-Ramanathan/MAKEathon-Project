"""Checklist 2.9 of the frontend prompt as tests: one source for colours, FHNW icons only."""
import re
import tomllib
from pathlib import Path

import pytest

from theme import tokens

APP_DIR = Path(__file__).resolve().parents[1]
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b")
BOOTSTRAP_DEFAULTS = {"#DC3545", "#0D6EFD", "#198754", "#FD7E14"}
CONFIG = tomllib.loads((APP_DIR / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]


def source_files() -> list[Path]:
    """App code and our stylesheet; static assets (logo, avatars) and tests are not code that styles the app."""
    files = [*APP_DIR.glob("*.py"), *APP_DIR.glob("theme/*.py"), APP_DIR / "theme" / "fhnw.css"]
    return [path for path in files if path.name != "tokens.py"]


@pytest.mark.parametrize("path", source_files(), ids=lambda path: path.name)
def test_no_hex_value_outside_the_token_file(path):
    assert not HEX.findall(path.read_text(encoding="utf-8"))


def test_no_bootstrap_default_colours_anywhere():
    all_values = {value.upper() for palette in tokens.PALETTES.values() for value in palette.values()}
    config_values = {value.upper() for value in CONFIG.values() if isinstance(value, str) and value.startswith("#")}
    assert not (all_values | config_values) & BOOTSTRAP_DEFAULTS


@pytest.mark.parametrize(("key", "expected"), [
    ("primaryColor", tokens.COLORS["accent"]),
    ("backgroundColor", tokens.COLORS["background"]),
    ("secondaryBackgroundColor", tokens.COLORS["surface"]),
    ("textColor", tokens.COLORS["text"]),
    ("borderColor", tokens.COLORS["line"]),
    ("linkColor", tokens.COLORS["text"]),
    ("blueColor", tokens.COLORS["info"]),
    ("blueBackgroundColor", tokens.COLORS["info_bg"]),
    ("greenColor", tokens.COLORS["success"]),
    ("greenBackgroundColor", tokens.COLORS["success_bg"]),
    ("orangeColor", tokens.COLORS["warning"]),
    ("orangeBackgroundColor", tokens.COLORS["warning_bg"]),
    ("redColor", tokens.COLORS["danger"]),
    ("redBackgroundColor", tokens.COLORS["danger_bg"]),
    ("blueTextColor", tokens.COLORS["text"]),
    ("redTextColor", tokens.COLORS["text"]),
])
def test_streamlit_theme_repeats_the_tokens(key, expected):
    assert CONFIG[key].upper() == expected.upper()


def test_corners_are_square():
    assert CONFIG["baseRadius"] == CONFIG["buttonRadius"] == "none"


def test_every_icon_the_app_uses_is_an_fhnw_icon():
    code = "\n".join(path.read_text(encoding="utf-8") for path in APP_DIR.glob("*.py"))
    used = set(re.findall(r'icon\("([a-z0-9-]+)"', code)) | set(re.findall(r'\("([a-z0-9-]+)", "[A-Z]', code))
    used = {name for name in used if not name.startswith("wg-")}  # section anchors in wissensgraph.py, not icons
    swatch_icons = {swatch.icon for swatch in [*tokens.QUADRANT_STYLES.values(), *tokens.DECISION_STYLES.values()]}
    assert used | swatch_icons <= set(tokens.ICONS)
    assert ":material/" not in code


def test_custom_properties_cover_every_palette_step():
    css = tokens.css_custom_properties()
    assert "--fhnw-yellow-500: #FDE52E;" in css and "--fhnw-accent: #FDE52E;" in css
    assert css.count("--fhnw-") == sum(len(p) for p in tokens.PALETTES.values()) + len(tokens.COLORS) + 2


def test_stylesheet_only_uses_defined_custom_properties():
    css = (APP_DIR / "theme" / "fhnw.css").read_text(encoding="utf-8")
    defined = set(re.findall(r"(--fhnw-[a-z0-9-]+):", tokens.css_custom_properties() + css))
    assert set(re.findall(r"var\((--fhnw-[a-z0-9-]+)", css)) <= defined


@pytest.mark.parametrize("role", list(tokens.ROLE_STYLES))
def test_role_avatars_use_palette_colours_with_aa_contrast(role):
    """Avatar initials are small text: 4.5:1; yellow stays Pythia's."""
    from style import contrast_ratio

    swatch = tokens.ROLE_STYLES[role]
    palette_values = {value for palette in tokens.PALETTES.values() for value in palette.values()}
    assert {swatch.fill, swatch.text} <= palette_values
    assert swatch.fill not in tokens.YELLOW.values()
    assert contrast_ratio(swatch.text, swatch.fill) >= 4.5


def test_role_avatar_svg_takes_the_role_colours():
    from style import avatar

    svg = avatar(tokens.ROLE_STYLES["KI-Expert:in"], "KI-Expert:in")
    swatch = tokens.ROLE_STYLES["KI-Expert:in"]
    assert f'fill="{swatch.fill}"' in svg and f'fill="{swatch.text}"' in svg and ">KI</text>" in svg
    assert 'aria-label="KI-Expert:in"' in svg


@pytest.mark.parametrize("role", list(tokens.ROLE_STYLES))
def test_every_role_shows_its_pictogram_from_the_method_slide(role):
    from style import ROLE_ICON_DIR, ROLE_ICONS, role_avatar

    assert (ROLE_ICON_DIR / ROLE_ICONS[role]).is_file()
    html = role_avatar(role)
    assert f"/img/roles/{ROLE_ICONS[role]}" in html and f'alt="{role}"' in html


def test_unknown_role_falls_back_to_initials():
    from style import role_avatar

    assert ">?</text>" in role_avatar("Unbekannt")
