import copy
import json
from pathlib import Path

import pandas as pd
import pytest

import metrix_fgsmh


HISTORICAL_FIXTURES_DIR = (
    Path(__file__).resolve().parent / "fixtures" / "historical_2026"
)


def series_registry(event_id="Q1", metrix_id=123456, status="ongoing"):
    competitions = {
        event_id: {
            "metrix_id": metrix_id,
            "type": "series",
            "status": status,
        }
    }
    return {
        "season": 2027,
        "default_competition": event_id,
        "competitions": competitions,
    }


def single_registry(event_id="VUOSIKOKOUS", metrix_id=654321, status="completed"):
    return {
        "season": 2027,
        "default_competition": event_id,
        "competitions": {
            event_id: {
                "metrix_id": metrix_id,
                "type": "single",
                "status": status,
            }
        },
    }


def series_table(user_ids, ranks, names=None):
    if names is None:
        names = [f"Pelaaja {user_id}" for user_id in user_ids]
    return pd.DataFrame(
        {
            "UserID": [str(user_id) for user_id in user_ids],
            "Nimi": names,
            "SarjaSijoitus": ranks,
        }
    )


def test_first_series_result_storage(tmp_path):
    registry = series_registry(status="ongoing")
    table = series_table(["101", "202"], [1, 2])
    json_data = {"Competition": {"ID": 123456, "TourResults": []}}

    event_id = metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "123456",
        json_data,
        table,
        registry,
        data_dir=tmp_path,
    )

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "Q1.json")
    assert event_id == "Q1"
    assert stored["event_id"] == "Q1"
    assert stored["metrix_id"] == 123456
    assert stored["status"] == "ongoing"
    assert stored["players"] == [
        {"user_id": "101", "name": "Pelaaja 101", "rank": 1},
        {"user_id": "202", "name": "Pelaaja 202", "rank": 2},
    ]


def test_series_rerun_replaces_all_players(tmp_path):
    registry = series_registry()

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "123456",
        {"Competition": {"TourResults": []}},
        series_table(["101", "202", "303"], [1, 2, 3]),
        registry,
        data_dir=tmp_path,
    )
    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "123456",
        {"Competition": {"TourResults": []}},
        series_table(["202", "404"], [1, 2]),
        registry,
        data_dir=tmp_path,
    )

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "Q1.json")
    assert [player["user_id"] for player in stored["players"]] == ["202", "404"]
    assert "101" not in {player["user_id"] for player in stored["players"]}


def test_other_competition_results_remain_unchanged(tmp_path):
    q1_registry = series_registry("Q1", 123456)
    q2_registry = series_registry("Q2", 123457)

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "123456",
        {"Competition": {}},
        series_table(["101"], [1]),
        q1_registry,
        data_dir=tmp_path,
    )
    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "123457",
        {"Competition": {}},
        series_table(["202"], [1]),
        q2_registry,
        data_dir=tmp_path,
    )
    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "123456",
        {"Competition": {}},
        series_table(["303"], [1]),
        q1_registry,
        data_dir=tmp_path,
    )

    q1 = metrix_fgsmh.lue_tulosaineisto(tmp_path / "Q1.json")
    q2 = metrix_fgsmh.lue_tulosaineisto(tmp_path / "Q2.json")
    assert q1["players"][0]["user_id"] == "303"
    assert q2["players"][0]["user_id"] == "202"


def test_single_competition_storage_uses_metrix_place_and_user_id(tmp_path):
    registry = single_registry(status="ongoing")
    competition = {
        "Results": [
            {"UserID": "101", "Name": "A", "Place": 1},
            {"UserID": "202", "Name": "B", "Place": 4},
            {"UserID": "303", "Name": "DNF", "Place": 0},
            {"UserID": "404", "Name": "Missing place", "Place": None},
            {"RegistrationID": "505", "Name": "No UserID", "Place": 2},
        ]
    }

    with pytest.raises(ValueError, match="puuttuva UserID"):
        metrix_fgsmh.paivita_pro_tour_tulosaineisto(
            "654321",
            {"Competition": competition},
            None,
            registry,
            data_dir=tmp_path,
        )


def test_single_competition_accepts_only_valid_rows(tmp_path):
    registry = single_registry(status="ongoing")
    competition = {
        "Results": [
            {"UserID": "101", "Name": "A", "Place": 1, "DNF": None},
            {"UserID": "202", "Name": "B", "Place": 4, "DNF": None},
            {"UserID": "303", "Name": "DNF", "Place": 0, "DNF": "DNF"},
        ]
    }

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "654321",
        {"Competition": competition},
        None,
        registry,
        data_dir=tmp_path,
    )

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "VUOSIKOKOUS.json")
    assert stored["status"] == "ongoing"
    assert stored["players"] == [
        {"user_id": "101", "name": "A", "rank": 1},
        {"user_id": "202", "name": "B", "rank": 4},
        {
            "user_id": "303",
            "name": "DNF",
            "rank": 5,
            "status": "DNF",
            "metrix_status": "DNF",
            "sum": None,
            "place": 0,
            "withdrawals": [
                {"dnf": "DNF", "sum": None, "place": 0, "round_id": None}
            ],
        },
    ]


def test_duplicate_user_id_is_rejected(tmp_path):
    registry = single_registry()
    competition = {
        "Results": [
            {"UserID": "101", "Name": "A", "Place": 1},
            {"UserID": "101", "Name": "A toinen", "Place": 2},
        ]
    }

    with pytest.raises(ValueError, match="kahdesti"):
        metrix_fgsmh.paivita_pro_tour_tulosaineisto(
            "654321",
            {"Competition": competition},
            None,
            registry,
            data_dir=tmp_path,
        )
    assert not (tmp_path / "VUOSIKOKOUS.json").exists()


@pytest.mark.parametrize(
    "competition",
    [
        {},
        {"Results": []},
        {"Results": [{"UserID": "101", "Name": "A", "Place": 0}]},
    ],
)
def test_incomplete_single_data_preserves_existing_file(tmp_path, competition):
    registry = single_registry()
    target = tmp_path / "VUOSIKOKOUS.json"
    original = {
        "season": 2027,
        "event_id": "VUOSIKOKOUS",
        "metrix_id": 654321,
        "status": "ongoing",
        "fetched_at": "2027-01-01T12:00:00+00:00",
        "players": [
            {"user_id": "101", "name": "A", "rank": 1},
        ],
    }
    target.write_text(json.dumps(original), encoding="utf-8")

    with pytest.raises(ValueError):
        metrix_fgsmh.paivita_pro_tour_tulosaineisto(
            "654321",
            {"Competition": competition},
            None,
            registry,
            data_dir=tmp_path,
        )

    assert metrix_fgsmh.lue_tulosaineisto(target) == original


def test_failed_atomic_save_preserves_existing_file(tmp_path, monkeypatch):
    registry = series_registry()
    target = tmp_path / "Q1.json"
    original = {
        "season": 2027,
        "event_id": "Q1",
        "metrix_id": 123456,
        "status": "ongoing",
        "fetched_at": "2027-01-01T12:00:00+00:00",
        "players": [{"user_id": "101", "name": "A", "rank": 1}],
    }
    target.write_text(json.dumps(original), encoding="utf-8")

    def fail_replace(source, destination):
        raise OSError("disk write failed")

    monkeypatch.setattr(metrix_fgsmh.os, "replace", fail_replace)

    with pytest.raises(OSError, match="disk write failed"):
        metrix_fgsmh.paivita_pro_tour_tulosaineisto(
            "123456",
            {"Competition": {}},
            series_table(["202"], [1]),
            registry,
            data_dir=tmp_path,
        )

    assert metrix_fgsmh.lue_tulosaineisto(target) == original
    assert list(tmp_path.glob(".Q1.*.tmp")) == []


def test_api_failure_does_not_trigger_or_replace_storage(tmp_path):
    registry = series_registry()
    target = tmp_path / "Q1.json"
    original = {
        "season": 2027,
        "event_id": "Q1",
        "metrix_id": 123456,
        "status": "ongoing",
        "fetched_at": "2027-01-01T12:00:00+00:00",
        "players": [{"user_id": "101", "name": "A", "rank": 1}],
    }
    target.write_text(json.dumps(original), encoding="utf-8")

    with pytest.raises(ValueError, match="puutteellinen"):
        metrix_fgsmh.paivita_pro_tour_tulosaineisto(
            "123456",
            None,
            series_table(["202"], [1]),
            registry,
            data_dir=tmp_path,
        )

    assert metrix_fgsmh.lue_tulosaineisto(target) == original


def test_outside_competition_does_not_create_or_modify_storage(tmp_path):
    registry = series_registry()
    table = series_table(["101"], [1])

    event_id = metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "999999",
        {"Competition": {"Results": []}},
        table,
        registry,
        data_dir=tmp_path,
    )

    assert event_id is None
    assert list(tmp_path.iterdir()) == []


def test_ongoing_competition_storage_is_marked_ongoing(tmp_path):
    registry = series_registry(status="ongoing")
    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "123456",
        {"Competition": {}},
        series_table(["101"], [1]),
        registry,
        data_dir=tmp_path,
    )

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "Q1.json")
    assert stored["status"] == "ongoing"


def test_meikku_dnf_players_are_not_ranked_with_complete_players(tmp_path):
    fixture_input = json.loads(
        (HISTORICAL_FIXTURES_DIR / "meikku_accepted_synthetic_input.json").read_text(
            encoding="utf-8"
        )
    )
    expected_data = json.loads(
        (
            HISTORICAL_FIXTURES_DIR
            / "meikku_accepted_synthetic_expected.json"
        ).read_text(encoding="utf-8")
    )
    registry = single_registry(
        event_id="MEIKKU",
        metrix_id=fixture_input["metadata"]["metrix_id"],
        status="completed",
    )

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        str(fixture_input["metadata"]["metrix_id"]),
        {"Competition": fixture_input["competition"]},
        None,
        registry,
        data_dir=tmp_path,
    )

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "MEIKKU.json")
    players = {player["user_id"]: player for player in stored["players"]}

    assert expected_data["metadata"]["classification"] == (
        "non-official regression expectation"
    )
    for user_id, expected in expected_data["players"].items():
        if "total" in expected:
            rounds = [
                row["Sum"]
                for subcompetition in fixture_input["competition"]["SubCompetitions"]
                for row in subcompetition["Results"]
                if row["UserID"] == user_id
            ]
            assert sum(rounds) == expected["total"]
        assert players[user_id]["rank"] == expected["rank"]
        if "status" in expected:
            assert players[user_id]["status"] == expected["status"]
            assert (
                len(players[user_id]["withdrawals"])
                == expected["withdrawal_rounds"]
            )


def test_subcompetition_totals_create_final_ranks(tmp_path):
    registry = single_registry(
        event_id="MEIKKU",
        metrix_id=3798596,
        status="completed",
    )
    competition = {
        "Results": [],
        "SubCompetitions": [
            {
                "Results": [
                    {"UserID": "101", "Name": "A", "Place": 1, "Sum": 39, "DNF": None},
                    {"UserID": "202", "Name": "B", "Place": 2, "Sum": 40, "DNF": None},
                    {"UserID": "303", "Name": "C", "Place": 3, "Sum": 45, "DNF": None},
                ]
            },
            {
                "Results": [
                    {"UserID": "101", "Name": "A", "Place": 3, "Sum": 45, "DNF": None},
                    {"UserID": "202", "Name": "B", "Place": 1, "Sum": 43, "DNF": None},
                    {"UserID": "303", "Name": "C", "Place": 2, "Sum": 44, "DNF": None},
                ]
            },
        ],
    }

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "3798596",
        {"Competition": competition},
        None,
        registry,
        data_dir=tmp_path,
)

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "MEIKKU.json")
    assert stored["status"] == "completed"
    assert stored["players"] == [
        {"user_id": "202", "name": "B", "rank": 1},
        {"user_id": "101", "name": "A", "rank": 2},
        {"user_id": "303", "name": "C", "rank": 3},
    ]


def test_direct_final_places_take_precedence_over_subcompetition_sums(tmp_path):
    registry = single_registry(
        event_id="MEIKKU",
        metrix_id=3798596,
        status="completed",
    )
    competition = {
        "Results": [
            {"UserID": "101", "Name": "A", "Place": 4, "Sum": 120, "DNF": None},
            {"UserID": "202", "Name": "B", "Place": 1, "Sum": 100, "DNF": None},
        ],
        "SubCompetitions": [
            {"Results": [{"UserID": "101", "Name": "A", "Sum": 1}]},
            {"Results": [{"UserID": "202", "Name": "B", "Sum": 100}]},
        ],
    }

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "3798596",
        {"Competition": competition},
        None,
        registry,
        data_dir=tmp_path,
    )

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "MEIKKU.json")
    assert stored["players"] == [
        {"user_id": "202", "name": "B", "rank": 1},
        {"user_id": "101", "name": "A", "rank": 4},
    ]


def test_direct_results_place_ranks_dnfs_after_completed_players_and_awards_points(
    tmp_path,
):
    registry = single_registry(event_id="MEIKKU", metrix_id=3798596)
    results = [
        {
            "UserID": str(index),
            "Name": f"P{index}",
            "Place": index,
            "Sum": 40 + index,
            "DNF": None,
        }
        for index in range(1, 19)
    ]
    results.extend(
        [
            {"UserID": "19", "Name": "DNF A", "Place": 1, "Sum": 0, "DNF": "DNF"},
            {"UserID": "20", "Name": "DNF B", "Place": 2, "Sum": 0, "DNF": "DNF"},
            {"UserID": "21", "Name": "DNS", "Place": 1, "Sum": 0, "DNF": "DNS"},
            {"UserID": "22", "Name": "DQ", "Place": 2, "Sum": 55, "DNF": "DQ"},
        ]
    )
    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "3798596",
        {"Competition": {"Results": results}},
        None,
        registry,
        data_dir=tmp_path,
    )

    players = metrix_fgsmh.lue_tulosaineisto(tmp_path / "MEIKKU.json")["players"]
    by_user_id = {player["user_id"]: player for player in players}
    assert by_user_id["19"]["rank"] == 19
    assert by_user_id["20"]["rank"] == 19
    assert by_user_id["19"]["status"] == "DNF"
    assert by_user_id["19"]["sum"] == 0
    assert by_user_id["19"]["place"] == 1
    assert by_user_id["21"]["rank"] is None
    assert by_user_id["21"]["status"] == "DNS"
    assert by_user_id["22"]["rank"] is None
    assert by_user_id["22"]["status"] == "DSQ"

    scoring = metrix_fgsmh.lue_pistekonfiguraatio(
        Path(__file__).resolve().parents[1] / "templates" / "scoring_2027.json"
    )
    points = metrix_fgsmh.laske_pro_tour_kilpailun_pisteet(players, scoring)
    assert points["19"] == 250
    assert points["20"] == 250
    assert "21" not in points
    assert "22" not in points


def test_tourresults_place_dnfs_rank_after_completed_players(tmp_path):
    registry = single_registry(event_id="SJOGREN", metrix_id=3536676)
    competition = {
        "TourResults": [
            {"UserID": "101", "Name": "A", "Place": 1, "Sum": 50, "DNF": None},
            {"UserID": "202", "Name": "B", "Place": 1, "Sum": 0, "DNF": "DNF"},
        ]
    }

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "3536676",
        {"Competition": competition},
        None,
        registry,
        data_dir=tmp_path,
    )

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "SJOGREN.json")
    assert stored["players"] == [
        {"user_id": "101", "name": "A", "rank": 1},
        {
            "user_id": "202",
            "name": "B",
            "rank": 2,
            "status": "DNF",
            "metrix_status": "DNF",
            "sum": 0,
            "place": 1,
            "withdrawals": [
                {"dnf": "DNF", "sum": 0, "place": 1, "round_id": None}
            ],
        },
    ]


def test_all_dnf_subcompetition_results_are_preserved_without_rank(tmp_path):
    registry = single_registry(event_id="MEIKKU", metrix_id=3798596)
    competition = {
        "Results": [],
        "SubCompetitions": [
            {
                "ID": 501,
                "Results": [
                    {"UserID": "101", "Name": "A", "Place": 1, "Sum": 0, "DNF": "DNF"},
                    {"UserID": "202", "Name": "B", "Place": 2, "Sum": 0, "DNF": "DNF"},
                ],
            },
            {
                "ID": 502,
                "Results": [
                    {"UserID": "101", "Name": "A", "Place": 1, "Sum": 0, "DNF": "DNF"},
                    {"UserID": "202", "Name": "B", "Place": 2, "Sum": 0, "DNF": "DNF"},
                ],
            },
        ],
    }

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "3798596",
        {"Competition": competition},
        None,
        registry,
        data_dir=tmp_path,
    )

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "MEIKKU.json")
    assert {player["user_id"] for player in stored["players"]} == {"101", "202"}
    assert all(player["rank"] is None for player in stored["players"])
    assert all(player["status"] == "DNF" for player in stored["players"])
    assert all(len(player["withdrawals"]) == 2 for player in stored["players"])


def test_missing_dnf_field_is_not_interpreted_as_completed(tmp_path):
    registry = single_registry()
    competition = {
        "Results": [
            {"UserID": "101", "Name": "Unknown state", "Place": 1, "Sum": 50},
        ]
    }

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "654321",
        {"Competition": competition},
        None,
        registry,
        data_dir=tmp_path,
    )

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "VUOSIKOKOUS.json")
    assert stored["players"] == [
        {
            "user_id": "101",
            "name": "Unknown state",
            "rank": None,
            "status": "UNKNOWN",
            "metrix_status": None,
            "sum": 50,
            "place": 1,
        }
    ]
