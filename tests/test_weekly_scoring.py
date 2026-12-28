import json
from pathlib import Path

import pandas as pd
import pytest

import metrix_fgsmh


FIXTURES_DIR = (
    Path(__file__).resolve().parent / "fixtures" / "historical_2026"
)


def test_101_1_points_and_tied_placements():
    df = pd.DataFrame(
        {
            "UserID": ["1", "2", "3", "4"],
            "Nimi": ["A", "B", "C", "D"],
            "Kisa": [70, 70, 80, 90],
        }
    )

    result = metrix_fgsmh.laske_historialliset_2026_pisteet(
        df,
        ["Kisa"],
        max_events=8,
    )
    points = result.set_index("UserID")["Pisteet: Kisa"].to_dict()

    assert points == {"1": 101.0, "2": 101.0, "3": 51.0, "4": 26.0}


def test_101_1_top_eight_and_participation_bonus():
    event_columns = [f"Kisa{i}" for i in range(1, 11)]
    df = pd.DataFrame(
        {
            "UserID": ["1", "2"],
            "Nimi": ["A", "B"],
        }
    )

    for event in event_columns:
        df[event] = [100, 90]

    df.loc[df["Nimi"] == "B", "Kisa10"] = pd.NA

    result = metrix_fgsmh.laske_historialliset_2026_pisteet(
        df,
        event_columns,
        max_events=8,
    )
    a = result.set_index("UserID").loc["1"]
    b = result.set_index("UserID").loc["2"]

    assert a["Osallistumiset_yht"] == 10
    assert b["Osallistumiset_yht"] == 9
    assert a["Sijoituspisteet_8_parasta"] == 458
    assert b["Sijoituspisteet_8_parasta"] == 808
    assert a["Kokonaispisteet"] == 468
    assert b["Kokonaispisteet"] == 817


def test_tied_total_score_uses_shared_minimum_ranking():
    df = pd.DataFrame(
        {
            "UserID": ["1", "2"],
            "Nimi": ["A", "B"],
            "Kisa": [70, 70],
        }
    )

    result = metrix_fgsmh.laske_uudet_pisteet(df, ["Kisa"], max_events=8)

    assert result["SarjaSijoitus"].tolist() == [1, 1]


def test_historical_101_1_formula_matches_hand_calculated_fixture():
    input_data = json.loads(
        (FIXTURES_DIR / "weekly_101_1_synthetic_input.json").read_text(
            encoding="utf-8"
        )
    )
    expected_data = json.loads(
        (FIXTURES_DIR / "weekly_101_1_synthetic_expected.json").read_text(
            encoding="utf-8"
        )
    )
    raw = pd.DataFrame(input_data["players"])

    result = metrix_fgsmh.laske_historialliset_2026_pisteet(
        raw,
        input_data["event_columns"],
        max_events=8,
    ).set_index("UserID")

    assert expected_data["metadata"]["classification"] == (
        "non-official synthetic regression expectation"
    )
    for expected in expected_data["players"]:
        actual = result.loc[expected["UserID"]]
        assert actual["Osallistumiset_yht"] == expected["participations"]
        assert actual["Sijoituspisteet_8_parasta"] == expected[
            "placement_points_8_best"
        ]
        assert actual["Kokonaispisteet"] == expected["total_points"]
        assert actual["SarjaSijoitus"] == expected["rank"]
        for event, points in expected["points"].items():
            assert actual[f"Pisteet: {event}"] == points


def test_dnf_is_ranked_after_all_finished_players_and_counts_as_participation():
    players = [
        {"UserID": str(index), "Nimi": f"P{index}", "Kisa": 40 + index, "Tila: Kisa": "FINISHED"}
        for index in range(1, 19)
    ]
    players.extend(
        [
            {"UserID": "19", "Nimi": "DNF A", "Kisa": 0, "Tila: Kisa": "DNF"},
            {"UserID": "20", "Nimi": "DNF B", "Kisa": 0, "Tila: Kisa": "DNF"},
            {"UserID": "21", "Nimi": "DNS", "Kisa": 0, "Tila: Kisa": "DNS"},
            {"UserID": "22", "Nimi": "DSQ", "Kisa": 1, "Tila: Kisa": "DSQ"},
        ]
    )
    df = pd.DataFrame(players)

    old = metrix_fgsmh.laske_sarjapisteet(df, ["Kisa"]).set_index("UserID")
    current = metrix_fgsmh.laske_uudet_pisteet(df, ["Kisa"]).set_index("UserID")

    assert current.loc["19", "UudetPisteet: Kisa"] == 6
    assert current.loc["20", "UudetPisteet: Kisa"] == 6
    assert current.loc["19", "Osallistumiset_yht"] == 1
    assert current.loc["20", "Osallistumiset_yht"] == 1
    assert current.loc["21", "Osallistumiset_yht"] == 0
    assert current.loc["22", "Osallistumiset_yht"] == 0
    assert old.loc["19", "Pisteet: Kisa"] == 1
    assert old.loc["20", "Pisteet: Kisa"] == 1
    assert old.loc["19", "Osallistumiset_yht"] == 1
    assert old.loc["21", "Osallistumiset_yht"] == 0
    assert old.loc["22", "Osallistumiset_yht"] == 0


def test_all_dnf_weekly_competition_retains_participation_without_finish_points():
    df = pd.DataFrame(
        {
            "UserID": ["1", "2"],
            "Nimi": ["DNF A", "DNF B"],
            "Kisa": [0, 0],
            "Tila: Kisa": ["DNF", "DNF"],
        }
    )

    result = metrix_fgsmh.laske_uudet_pisteet(df, ["Kisa"]).set_index("UserID")

    assert result["UudetPisteet: Kisa"].to_dict() == {"1": 0.0, "2": 0.0}
    assert result["Osallistumiset_yht"].to_dict() == {"1": 1, "2": 1}
    assert result["Kokonaispisteet"].to_dict() == {"1": 1.0, "2": 1.0}


@pytest.mark.parametrize(
    ("scores", "expected"),
    [
        ([50], [100]),
        ([40, 50], [100, 1]),
        ([36, 40, 44, 48, 52], [100, 75, 50, 26, 1]),
        (list(range(20, 40)), [100] + [0] * 18 + [1]),
        (list(range(40, 80)), [100] + [0] * 38 + [1]),
    ],
)
def test_1_100_first_and_last_placements(scores, expected):
    df = pd.DataFrame(
        {
            "UserID": [str(index + 1) for index in range(len(scores))],
            "Nimi": [f"P{index + 1}" for index in range(len(scores))],
            "Kisa": scores,
            "Tila: Kisa": ["FINISHED"] * len(scores),
        }
    )

    result = metrix_fgsmh.laske_vuoden_2027_pisteet(
        df,
        ["Kisa"],
    ).set_index("UserID")
    actual = [
        int(result.loc[str(index + 1), "UudetPisteet: Kisa"])
        for index in range(len(scores))
    ]
    if len(scores) in {20, 40}:
        assert actual[0] == 100
        assert actual[-1] == 1
        assert len(actual) == len(scores)
    else:
        assert actual == expected


@pytest.mark.parametrize(
    ("scores", "expected_ranks"),
    [
        ([70, 70], [100, 100]),
        ([70, 80, 80], [100, 50, 50]),
        ([70, 70, 80, 80], [100, 100, 34, 34]),
    ],
)
def test_1_100_shared_minimum_ranking(scores, expected_ranks):
    df = pd.DataFrame(
        {
            "UserID": [str(index + 1) for index in range(len(scores))],
            "Nimi": [f"P{index + 1}" for index in range(len(scores))],
            "Kisa": scores,
            "Tila: Kisa": ["FINISHED"] * len(scores),
        }
    )
    result = metrix_fgsmh.laske_vuoden_2027_pisteet(
        df,
        ["Kisa"],
    ).set_index("UserID")
    assert [
        int(result.loc[str(index + 1), "UudetPisteet: Kisa"])
        for index in range(len(scores))
    ] == expected_ranks


def test_1_100_dns_dsq_excluded_and_multiple_dnfs_share_last_rank():
    df = pd.DataFrame(
        {
            "UserID": ["1", "2", "3", "4", "5", "6"],
            "Nimi": ["A", "B", "C", "D", "DNS", "DSQ"],
            "Kisa": [40, 50, 60, 0, 0, 60],
            "Tila: Kisa": ["FINISHED", "FINISHED", "FINISHED", "DNF", "DNS", "DSQ"],
        }
    )
    result = metrix_fgsmh.laske_vuoden_2027_pisteet(
        df,
        ["Kisa"],
    ).set_index("UserID")

    assert result.loc["1", "UudetPisteet: Kisa"] == 100
    assert result.loc["3", "UudetPisteet: Kisa"] == 34
    assert result.loc["4", "UudetPisteet: Kisa"] == 1
    assert result.loc["5", "Osallistumiset_yht"] == 0
    assert result.loc["6", "Osallistumiset_yht"] == 0
    assert result.loc["4", "Osallistumiset_yht"] == 1


def test_1_100_participation_bonus_and_top_eight_limit():
    df = pd.DataFrame(
        {
            "UserID": ["1", "2"],
            "Nimi": ["A", "B"],
        }
    )
    for event in [f"K{i}" for i in range(1, 13)]:
        df[event] = [50, 50]
    df.loc[df["Nimi"] == "B", "K12"] = pd.NA

    result = metrix_fgsmh.laske_vuoden_2027_pisteet(
        df,
        [f"K{i}" for i in range(1, 13)],
    ).set_index("UserID")

    assert result.loc["1", "Osallistumiset_yht"] == 12
    assert result.loc["2", "Osallistumiset_yht"] == 11
    assert result.loc["1", "Sijoituspisteet_8_parasta"] == 800
    assert result.loc["1", "Kokonaispisteet"] == 812
    assert result.loc["2", "Sijoituspisteet_8_parasta"] == 800
    assert result.loc["2", "Kokonaispisteet"] == 811


def test_rule_versions_are_explicit_and_pro_tour_points_remain_unified():
    df = pd.DataFrame(
        {
            "UserID": ["1", "2"],
            "Nimi": ["A", "B"],
            "Kisa": [40, 50],
        }
    )
    old = metrix_fgsmh.laske_viikkopisteet_sääntöversiolla(
        df,
        ["Kisa"],
        metrix_fgsmh.WEEKLY_RULE_2026_101_1,
    )
    new = metrix_fgsmh.laske_viikkopisteet_sääntöversiolla(
        df,
        ["Kisa"],
        metrix_fgsmh.WEEKLY_RULE_2027_1_100,
    )

    assert metrix_fgsmh.laske_pro_tour_pisteet(
        1,
        metrix_fgsmh.lue_pistekonfiguraatio(
            Path(__file__).resolve().parents[1] / "templates" / "scoring_2027.json"
        ),
    ) == 1000
    assert old.set_index("UserID").loc["1", "Pisteet: Kisa"] == 101
    assert new.set_index("UserID").loc["1", "UudetPisteet: Kisa"] == 100
