import copy
import json
from pathlib import Path

import pytest

import metrix_fgsmh


ROOT = Path(__file__).resolve().parents[1]
SCORING_PATH = ROOT / "templates" / "scoring_2027.json"
COMPETITIONS_PATH = ROOT / "templates" / "competitions_2027.json"
HISTORICAL_REGISTRY_PATH = (
    ROOT / "tests" / "fixtures" / "historical_2026" / "registry.json"
)


@pytest.fixture
def scoring_config():
    return metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)


@pytest.fixture
def competition_registry():
    return metrix_fgsmh.lue_kilpailurekisteri(COMPETITIONS_PATH)


def test_scoring_config_is_loaded_and_validated(scoring_config):
    assert scoring_config["season"] == 2027
    assert scoring_config["placement_points"]["1"] == 1000
    assert scoring_config["placement_points"]["40"] == 25
    assert scoring_config["default_finish_points"] == 25
    assert scoring_config["non_participation_points"] == 0


def test_competition_registry_has_seven_events(competition_registry):
    assert set(competition_registry["competitions"]) == {
        "Q1",
        "Q2",
        "Q3",
        "Q4",
        "VUOSIKOKOUS",
        "SJOGREN",
        "MEIKKU",
    }
    assert competition_registry["default_competition"] == "Q1"
    competitions = competition_registry["competitions"]
    assert [competitions[event_id]["type"] for event_id in ("Q1", "Q2", "Q3", "Q4")] == [
        "series",
        "series",
        "series",
        "series",
    ]
    assert all(
        competitions[event_id]["type"] == "single"
        for event_id in ("VUOSIKOKOUS", "SJOGREN", "MEIKKU")
    )
    assert all(
        competitions[event_id]["metrix_id"] is None
        and competitions[event_id]["status"] == "upcoming"
        and "result_metrix_id" not in competitions[event_id]
        for event_id in competitions
    )


def test_historical_registry_keeps_2026_competition_ids():
    registry = json.loads(HISTORICAL_REGISTRY_PATH.read_text(encoding="utf-8"))

    assert registry["metadata"]["competition_year"] == 2026
    assert registry["metadata"]["player_data_included"] is False
    assert {
        event_id: competition["metrix_id"]
        for event_id, competition in registry["competitions"].items()
    } == {
        "Q1": 3519469,
        "Q2": 3557960,
        "Q3": 3683971,
        "Q4": 3788591,
        "VUOSIKOKOUS": 3557984,
        "SJOGREN": 3536676,
        "MEIKKU": 3798596,
    }
    assert registry["competitions"]["SJOGREN"]["result_metrix_id"] == 3536677


def test_all_placement_boundaries(scoring_config):
    expected = {
        "1": 1000,
        "40": 25,
    }
    assert metrix_fgsmh.laske_pro_tour_pisteet(1, scoring_config) == expected["1"]
    assert metrix_fgsmh.laske_pro_tour_pisteet(40, scoring_config) == expected["40"]
    assert metrix_fgsmh.laske_pro_tour_pisteet(41, scoring_config) == 25
    assert metrix_fgsmh.laske_pro_tour_pisteet(100, scoring_config) == 25


@pytest.mark.parametrize("invalid_rank", [None, 0, -1, 1.5, "x", True])
def test_invalid_placements_are_not_treated_as_25_points(
    invalid_rank,
    scoring_config,
):
    assert metrix_fgsmh.laske_pro_tour_pisteet(
        invalid_rank,
        scoring_config,
    ) is None


def test_shared_rank_uses_same_points(scoring_config):
    players = [
        {"user_id": "101", "rank": 4},
        {"user_id": "202", "rank": 4},
        {"user_id": "303", "rank": 6},
    ]

    result = metrix_fgsmh.laske_pro_tour_kilpailun_pisteet(
        players,
        scoring_config,
    )

    assert result == {"101": 675, "202": 675, "303": 575}


def test_invalid_and_missing_user_ids_are_not_added(scoring_config):
    players = [
        {"user_id": "101", "rank": 0},
        {"user_id": "202", "rank": None},
        {"rank": 1},
        {"user_id": "303", "rank": 41},
    ]

    result = metrix_fgsmh.laske_pro_tour_kilpailun_pisteet(
        players,
        scoring_config,
    )

    assert result == {"303": 25}


def test_competition_is_identified_only_by_metrix_id(competition_registry):
    competition_registry["competitions"]["Q1"]["metrix_id"] = 123456

    assert metrix_fgsmh.tunnista_pro_tour_kisa(
        "123456",
        competition_registry,
    ) == "Q1"
    assert metrix_fgsmh.tunnista_pro_tour_kisa(
        "123457",
        competition_registry,
    ) is None
    assert metrix_fgsmh.tunnista_pro_tour_kisa(
        "not-an-id",
        competition_registry,
    ) is None


def test_duplicate_metrix_ids_are_rejected():
    registry = metrix_fgsmh.lue_kilpailurekisteri(COMPETITIONS_PATH)
    registry["competitions"]["Q1"]["metrix_id"] = 123
    registry["competitions"]["Q2"]["metrix_id"] = 123

    with pytest.raises(ValueError, match="useammalle"):
        metrix_fgsmh.validoi_kilpailurekisteri(registry)


def test_cancelled_competition_and_weekly_event_ids_are_valid():
    registry = metrix_fgsmh.lue_kilpailurekisteri(COMPETITIONS_PATH)
    registry["competitions"]["Q1"]["status"] = "cancelled"
    registry["competitions"]["Q2"]["cancelled_event_ids"] = [101, 202]

    assert metrix_fgsmh.validoi_kilpailurekisteri(registry) == registry

    registry["competitions"]["Q2"]["cancelled_event_ids"] = [101, 101]
    with pytest.raises(ValueError, match="kahdesti"):
        metrix_fgsmh.validoi_kilpailurekisteri(registry)


def test_cancelled_event_ids_are_only_valid_for_series_competitions():
    registry = metrix_fgsmh.lue_kilpailurekisteri(COMPETITIONS_PATH)
    registry["competitions"]["MEIKKU"]["cancelled_event_ids"] = [101]

    with pytest.raises(ValueError, match="sarjakilpailu"):
        metrix_fgsmh.validoi_kilpailurekisteri(registry)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda c: c.update(season=2026), "kausi"),
        (lambda c: c.update(scoring_system="old"), "scoring_system"),
        (lambda c: c["placement_points"].pop("40"), "tasan sijat"),
        (lambda c: c["placement_points"].update({"1": -100}), "ei-negatiivisia"),
        (lambda c: c.update(default_finish_points=None), "default_finish_points"),
    ],
)
def test_scoring_config_error_cases(mutation, message):
    config = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)
    config = copy.deepcopy(config)
    mutation(config)

    with pytest.raises(ValueError, match=message):
        metrix_fgsmh.validoi_pistekonfiguraatio(config)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (lambda c: c.update(season=2026), "kausi"),
        (
            lambda c: c["competitions"]["Q1"].update(status="unknown"),
            "status",
        ),
        (
            lambda c: c["competitions"]["Q1"].update(type="unknown"),
            "type",
        ),
        (
            lambda c: c["competitions"].pop("MEIKKU"),
            "seitsemän",
        ),
    ],
)
def test_competition_registry_error_cases(mutation, message):
    registry = metrix_fgsmh.lue_kilpailurekisteri(COMPETITIONS_PATH)
    registry = copy.deepcopy(registry)
    mutation(registry)

    with pytest.raises(ValueError, match=message):
        metrix_fgsmh.validoi_kilpailurekisteri(registry)


def test_invalid_json_is_reported(tmp_path):
    invalid_file = tmp_path / "invalid.json"
    invalid_file.write_text("{invalid", encoding="utf-8")

    with pytest.raises(ValueError, match="Epäkelpo JSON-tiedosto"):
        metrix_fgsmh.lue_json_tiedosto(invalid_file)


def test_missing_json_is_reported(tmp_path):
    missing_file = tmp_path / "missing.json"

    with pytest.raises(ValueError, match="Tiedostoa ei löytynyt"):
        metrix_fgsmh.lue_json_tiedosto(missing_file)
