import copy
import json
import io
import sys
from pathlib import Path

import pandas as pd
import pytest

import metrix_fgsmh


EVENT_IDS = metrix_fgsmh.PRO_TOUR_EVENT_IDS
ROOT = Path(__file__).resolve().parents[1]
SCORING_PATH = ROOT / "templates" / "scoring_2027.json"


def full_registry(statuses=None):
    statuses = statuses or {}
    return {
        "season": 2027,
        "default_competition": "Q1",
        "competitions": {
            event_id: {
                "metrix_id": 1000 + index,
                "type": "series" if index < 4 else "single",
                "status": statuses.get(event_id, "upcoming"),
            }
            for index, event_id in enumerate(EVENT_IDS)
        },
    }


def write_result(data_dir, event_id, metrix_id, status, players):
    data = {
        "season": 2027,
        "event_id": event_id,
        "metrix_id": metrix_id,
        "status": status,
        "fetched_at": "2027-01-01T12:00:00+00:00",
        "players": players,
    }
    metrix_fgsmh.validoi_tulosaineisto(data)
    target = Path(data_dir) / f"{event_id}.json"
    target.write_text(
        json.dumps(data, ensure_ascii=False),
        encoding="utf-8",
    )
    return data


def test_all_seven_completed_events_are_calculated(tmp_path):
    statuses = {event_id: "completed" for event_id in EVENT_IDS}
    registry = full_registry(statuses)
    for event_id in EVENT_IDS:
        index = EVENT_IDS.index(event_id)
        write_result(
            tmp_path,
            event_id,
            1000 + index,
            "completed",
            [
                {"user_id": "101", "name": "Sama pelaaja", "rank": 1},
                {"user_id": "202", "name": "Toinen", "rank": 2},
            ],
        )

    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)
    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    assert not warnings
    assert len(standings) == 2
    assert standings.loc[0, "UserID"] == "101"
    assert standings.loc[0, "YHT"] == 7000
    assert standings.loc[0, "VIR"] == 7000
    assert standings.loc[1, "YHT"] == 5950
    assert standings.loc[1, "VIR"] == 5950


def test_only_started_events_are_counted(tmp_path):
    registry = full_registry({"Q1": "completed"})
    write_result(
        tmp_path,
        "Q1",
        1000,
        "completed",
        [{"user_id": "101", "name": "A", "rank": 4}],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)

    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    assert standings.loc[0, "Q1"] == 675
    assert pd.isna(standings.loc[0, "Q2"])
    assert standings.loc[0, "VIR"] == 675
    assert standings.loc[0, "YHT"] == 675
    assert all(
        event_states[event_id]["status"] == "upcoming"
        for event_id in EVENT_IDS
        if event_id != "Q1"
    )


def test_ongoing_points_are_unofficial(tmp_path):
    registry = full_registry({"Q1": "ongoing", "Q2": "completed"})
    write_result(
        tmp_path,
        "Q1",
        1000,
        "ongoing",
        [{"user_id": "101", "name": "A", "rank": 1}],
    )
    write_result(
        tmp_path,
        "Q2",
        1001,
        "completed",
        [{"user_id": "101", "name": "A", "rank": 2}],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)

    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    assert event_states["Q1"]["status"] == "ongoing"
    assert standings.loc[0, "Q1"] == 1000
    assert standings.loc[0, "Q2"] == 850
    assert standings.loc[0, "VIR"] == 850
    assert standings.loc[0, "YHT"] == 1850


def test_same_user_id_with_different_names_is_one_player(tmp_path):
    registry = full_registry({"Q1": "completed", "Q2": "completed"})
    write_result(
        tmp_path,
        "Q1",
        1000,
        "completed",
        [{"user_id": "101", "name": "A-nimi", "rank": 1}],
    )
    write_result(
        tmp_path,
        "Q2",
        1001,
        "completed",
        [{"user_id": "101", "name": "B-nimi", "rank": 3}],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)

    standings, _, _ = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    assert len(standings) == 1
    assert standings.loc[0, "PELAAJA"] in {"A-nimi", "B-nimi"}
    assert standings.loc[0, "YHT"] == 1750


def test_player_in_single_event_is_included(tmp_path):
    registry = full_registry({"MEIKKU": "completed"})
    write_result(
        tmp_path,
        "MEIKKU",
        1006,
        "completed",
        [{"user_id": "101", "name": "A", "rank": 41}],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)

    standings, _, _ = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    assert len(standings) == 1
    assert standings.loc[0, "MEIKKU"] == 25
    assert standings.loc[0, "YHT"] == 25


def test_overall_tied_points_use_shared_rank(tmp_path):
    registry = full_registry({"Q1": "completed"})
    write_result(
        tmp_path,
        "Q1",
        1000,
        "completed",
        [
            {"user_id": "101", "name": "A", "rank": 1},
            {"user_id": "202", "name": "B", "rank": 1},
            {"user_id": "303", "name": "C", "rank": 2},
        ],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)

    standings, _, _ = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    assert standings["Sarjasijoitus"].tolist() == [1, 1, 3]


def test_missing_and_conflicting_result_data_are_reported(tmp_path):
    registry = full_registry({"Q1": "completed", "Q2": "ongoing"})
    write_result(
        tmp_path,
        "Q1",
        999,
        "completed",
        [{"user_id": "101", "name": "A", "rank": 1}],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)

    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    assert event_states["Q1"]["status"] == "conflict"
    assert event_states["Q2"]["status"] == "missing"
    assert standings.empty
    assert any("ei vastaa" in warning for warning in warnings)
    assert any("puuttuu" in warning for warning in warnings)


def test_status_change_alone_does_not_officialize_stored_ongoing(tmp_path):
    registry = full_registry({"Q1": "completed"})
    write_result(
        tmp_path,
        "Q1",
        1000,
        "ongoing",
        [{"user_id": "101", "name": "A", "rank": 1}],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)

    standings, _, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    assert standings.empty
    assert any("rekisteritila" in warning for warning in warnings)


def test_scoring_change_without_api_recalculates_from_json(tmp_path):
    registry = full_registry({"Q1": "completed"})
    write_result(
        tmp_path,
        "Q1",
        1000,
        "completed",
        [{"user_id": "101", "name": "A", "rank": 1}],
    )
    original = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)
    first, _, _ = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        original,
        data_dir=tmp_path,
    )

    alternate = copy.deepcopy(original)
    alternate["placement_points"]["1"] = 500
    second, _, _ = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        alternate,
        data_dir=tmp_path,
    )

    assert first.loc[0, "YHT"] == 1000
    assert second.loc[0, "YHT"] == 500


def test_protour_only_mode_does_not_call_api(tmp_path, monkeypatch, capsys):
    registry = full_registry({"Q1": "completed"})
    write_result(
        tmp_path,
        "Q1",
        1000,
        "completed",
        [{"user_id": "101", "name": "A", "rank": 1}],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)

    monkeypatch.setattr(
        metrix_fgsmh,
        "lue_kilpailurekisteri",
        lambda: registry,
    )
    monkeypatch.setattr(
        metrix_fgsmh,
        "lue_pistekonfiguraatio",
        lambda: scoring,
    )
    monkeypatch.setattr(
        metrix_fgsmh,
        "DATA_DIR",
        tmp_path,
    )
    monkeypatch.setattr(
        metrix_fgsmh,
        "hae_metrix_data",
        lambda _competition_id: pytest.fail("API-hakua ei saanut kutsua"),
    )
    monkeypatch.setattr(metrix_fgsmh, "nayta_logo", lambda: None)

    metrix_fgsmh.main(["--protour-only"])

    output = capsys.readouterr().out
    assert "PRO TOUR 2027" in output


def test_excel_report_contains_expected_columns_and_values(tmp_path):
    registry = full_registry({"Q1": "ongoing"})
    write_result(
        tmp_path,
        "Q1",
        1000,
        "ongoing",
        [{"user_id": "101", "name": "A", "rank": 1}],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)
    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )
    output = tmp_path / "report.xlsx"

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        metrix_fgsmh.lisaa_pro_tour_excel(
            writer,
            standings,
            event_states,
            warnings,
        )

    report = pd.read_excel(output, sheet_name="Pro_Tour")
    assert list(report.columns[:11]) == [
        "SIJA",
        "PELAAJA",
        "Q1*",
        "Q2 (TULEVA)",
        "Q3 (TULEVA)",
        "Q4 (TULEVA)",
        "VUOSIKOKOUS (TULEVA)",
        "SJÖGREN (TULEVA)",
        "MEIKKU (TULEVA)",
        "VIR.",
        "YHT.",
    ]
    assert report.loc[0, "Q1*"] == 1000
    assert report.loc[0, "VIR."] == 0
    assert report.loc[0, "YHT."] == 1000


def test_cancelled_event_ignores_saved_points_and_lowers_theoretical_maximum(
    tmp_path,
):
    registry = full_registry({"Q1": "cancelled"})
    write_result(
        tmp_path,
        "Q1",
        1000,
        "completed",
        [{"user_id": "101", "name": "A", "rank": 1}],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)

    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    assert standings.empty
    assert event_states["Q1"]["status"] == "cancelled"
    assert warnings == []
    assert metrix_fgsmh.pro_tour_teoreettinen_maksimi(event_states) == 6000


def test_dnf_points_are_marked_in_terminal_report(tmp_path, capsys):
    registry = full_registry({"MEIKKU": "completed"})
    write_result(
        tmp_path,
        "MEIKKU",
        1006,
        "completed",
        [
            {"user_id": "101", "name": "A", "rank": 1},
            {"user_id": "202", "name": "B", "rank": 2, "status": "DNF"},
        ],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)
    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    metrix_fgsmh.tulosta_pro_tour_sarjataulukko(
        standings,
        event_states,
        warnings,
    )

    assert "850 DNF" in capsys.readouterr().out


def test_cancelled_excel_column_has_no_points_and_is_labeled(tmp_path):
    registry = full_registry({"Q1": "cancelled"})
    write_result(
        tmp_path,
        "Q1",
        1000,
        "completed",
        [{"user_id": "101", "name": "A", "rank": 1}],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)
    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )
    output = tmp_path / "cancelled.xlsx"

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        metrix_fgsmh.lisaa_pro_tour_excel(
            writer,
            standings,
            event_states,
            warnings,
        )

    report = pd.read_excel(output, sheet_name="Pro_Tour")
    assert "Q1 (PERUUTETTU)" in report.columns
    assert pd.isna(report.loc[0, "Q1 (PERUUTETTU)"])


def test_excel_report_marks_dnf_dns_and_dsq_without_losing_points(tmp_path):
    registry = full_registry({"MEIKKU": "completed"})
    write_result(
        tmp_path,
        "MEIKKU",
        1006,
        "completed",
        [
            {"user_id": "101", "name": "A", "rank": 1},
            {"user_id": "202", "name": "B", "rank": 2, "status": "DNF"},
            {"user_id": "303", "name": "C", "rank": None, "status": "DNS"},
            {"user_id": "404", "name": "D", "rank": None, "status": "DSQ"},
        ],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)
    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )
    output = tmp_path / "statuses.xlsx"

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        metrix_fgsmh.lisaa_pro_tour_excel(
            writer,
            standings,
            event_states,
            warnings,
        )

    report = pd.read_excel(output, sheet_name="Pro_Tour").set_index("PELAAJA")
    assert report.loc["B", "MEIKKU"] == "850 DNF"
    assert report.loc["C", "MEIKKU"] == "DNS"
    assert report.loc["D", "MEIKKU"] == "DSQ"
    assert report.loc["A", "MEIKKU"] == 1000


def test_all_dnf_pro_tour_result_is_retained_without_finish_points(tmp_path):
    registry = full_registry({"MEIKKU": "completed"})
    write_result(
        tmp_path,
        "MEIKKU",
        1006,
        "completed",
        [
            {
                "user_id": "101",
                "name": "A",
                "rank": 1,
                "status": "DNF",
                "withdrawals": [{"dnf": "DNF"}],
            },
            {
                "user_id": "202",
                "name": "B",
                "rank": 2,
                "status": "DNF",
                "withdrawals": [{"dnf": "DNF"}],
            },
        ],
    )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)

    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )

    assert event_states["MEIKKU"]["status"] == "completed"
    assert event_states["MEIKKU"]["result_note"] == "no-accepted-finish"
    assert standings["MEIKKU"].isna().all()
    assert standings["YHT"].eq(0).all()
    assert any("ei hyväksyttyjä loppusuorituksia" in warning for warning in warnings)


@pytest.mark.parametrize(
    ("status", "rgb"),
    [
        ("completed", (100, 150, 216)),
        ("ongoing", (177, 215, 255)),
        ("upcoming", (133, 139, 148)),
        ("cancelled", (214, 162, 91)),
    ],
)
def test_terminal_status_colors(monkeypatch, status, rgb):
    stream = io.StringIO()
    stream.isatty = lambda: True
    monkeypatch.setattr(sys, "stdout", stream)
    monkeypatch.delenv("NO_COLOR", raising=False)

    rendered = metrix_fgsmh._ansi_color("Q1", status)

    assert f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m" in rendered
    assert rendered.endswith("\033[0m")


def test_terminal_no_color_and_piped_output(monkeypatch, capsys):
    monkeypatch.setenv("NO_COLOR", "1")
    assert metrix_fgsmh._ansi_color("Q1", "completed") == "Q1"

    monkeypatch.delenv("NO_COLOR")
    rendered = metrix_fgsmh._ansi_color("Q1", "completed")
    assert "\033[" not in rendered


def test_terminal_status_labels_remain_visible_without_color(capsys):
    standings = pd.DataFrame(
        {
            "UserID": ["101"],
            "Sarjasijoitus": [1],
            "PELAAJA": ["A"],
            "Q1": [1000],
            "Q2": [None],
            "Q3": [None],
            "Q4": [None],
            "VUOSIKOKOUS": [None],
            "SJÖGREN": [None],
            "MEIKKU": [None],
            "VIR": [1000],
            "YHT": [1000],
        }
    )
    event_states = {
        event_id: {"status": "upcoming", "players": {}}
        for event_id in EVENT_IDS
    }
    event_states["Q1"] = {"status": "ongoing", "players": {"101": "FINISHED"}}
    event_states["Q1"]["status"] = "ongoing"

    metrix_fgsmh.tulosta_pro_tour_sarjataulukko(
        standings,
        event_states,
        [],
    )
    output = capsys.readouterr().out

    assert "Q1*" in output
    assert "(TULEVA)" in output
    assert "(PERUUTETTU)" not in output
    assert "\033[" not in output


@pytest.mark.parametrize(
    ("status", "fill", "font"),
    [
        ("completed", "244A83", "FFFFFF"),
        ("ongoing", "BDDDFB", "17365D"),
        ("upcoming", "545B66", "FFFFFF"),
        ("cancelled", "F2D5A0", "5D3B0A"),
    ],
)
def test_excel_status_header_colors(tmp_path, status, fill, font):
    registry = full_registry({ "Q1": status })
    if status == "cancelled":
        standings = pd.DataFrame(
            columns=["UserID", "PELAAJA", "Q1", "VIR", "YHT", "Sarjasijoitus"]
        )
    else:
        write_result(
            tmp_path,
            "Q1",
            1000,
            status,
            [{"user_id": "101", "name": "A", "rank": 1}],
        )
    scoring = metrix_fgsmh.lue_pistekonfiguraatio(SCORING_PATH)
    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring,
        data_dir=tmp_path,
    )
    output = tmp_path / f"{status}.xlsx"
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        metrix_fgsmh.lisaa_pro_tour_excel(
            writer,
            standings,
            event_states,
            warnings,
        )

    from openpyxl import load_workbook

    workbook = load_workbook(output)
    worksheet = workbook["Pro_Tour"]
    header = worksheet["C1"]
    assert header.fill.fgColor.rgb[-6:] == fill
    assert header.font.color.rgb[-6:] == font
