"""Fahrplan metro map: stations, hubs and the snake layout of the catalogue's overview."""
import pytest

from fragebogen import load_method_steps
from metro_map import ANSWERED, CURRENT, OPEN, PER_ROW, map_nodes, map_svg, node_position
from theme import tokens


@pytest.fixture(scope="module")
def nodes():
    return map_nodes(load_method_steps(), answered={"1.1.1"}, current="1.1.2")


def test_every_step_is_a_station_in_fahrplan_order(nodes):
    stations = [node.target for node in nodes if node.kind == "station"]
    assert len(stations) == 32 and stations[0] == "1.1.1" and stations[-1] == "3.1"


def test_hubs_mark_each_level_and_design_thinking_phase(nodes):
    hubs = [node.label for node in nodes if node.kind == "hub"]
    assert hubs == [
        ("1.1 Design", "Unternehmensebene"), ("1.2 Design", "Prozessebene"), ("1.3 Design", "Aufgabenebene"),
        ("1.3.1", "Empathize Phase"), ("1.3.2", "Define Phase"), ("1.3.3", "Ideate Phase"),
        ("1.3.4", "Prototype Phase"), ("1.3.5", "Test Phase"), ("2. Build",), ("3. Run",)]


def test_a_hub_opens_the_first_station_after_it(nodes):
    build = next(node for node in nodes if node.label == ("2. Build",))
    assert build.target == "2.1"


def test_station_state_shows_progress(nodes):
    states = {node.target: node.state for node in nodes if node.kind == "station"}
    assert (states["1.1.1"], states["1.1.2"], states["1.1.3"]) == (ANSWERED, CURRENT, OPEN)


def test_rows_snake_left_to_right_then_back():
    first_row_end, second_row_start = node_position(PER_ROW - 1), node_position(PER_ROW)
    assert first_row_end[0] == second_row_start[0] and second_row_start[1] > first_row_end[1]
    assert node_position(PER_ROW + 1)[0] < second_row_start[0]


def test_svg_has_a_clickable_target_per_node_in_fhnw_colours(nodes):
    svg = map_svg(nodes)
    assert svg.count('class="metro-node"') == len(nodes)
    assert 'data-station="3.1"' in svg
    assert all(color in svg for color in tokens.METRO_LINES.values())
