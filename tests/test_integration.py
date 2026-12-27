import json
from pathlib import Path

import pandas as pd
import pytest

import metrix_fgsmh


EVENT_IDS = metrix_fgsmh.PRO_TOUR_EVENT_IDS
ROOT = Path(__file__).resolve().parents[1]
SCORING_PATH = ROOT / "templates" / "scoring_2027.json"
ORIGINAL_LUE_PISTEKONFIGURAATIO = metrix_fgsmh.lue_pistekonfiguraatio


def full_registry(statuses=None, metrix_ids=None):
    statuses = statuses or {}
    metrix_ids = metrix_ids or {}
    return {
        "season": 2027,
        "default_competition": "Q1",
        "competitions": {
            event_id: {
                "metrix_id": metrix_ids.get(event_id),
                "type": "series" if index < 4 else "single",
                "status": statuses.get(event_id, "upcoming"),
            }
            for index, event_id in enumerate(EVENT_IDS)
        },
    }


def scoring_config():
    return ORIGINAL_LUE_PISTEKONFIGURAATIO(SCORING_PATH)


def mock_main_dependencies(
    monkeypatch,
    tmp_path,
    registry,
    api_data,
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(metrix_fgsmh, "nayta_logo", lambda: None)
    monkeypatch.setattr(
        metrix_fgsmh,
        "lue_kilpailurekisteri",
        lambda: registry,
    )
    monkeypatch.setattr(
        metrix_fgsmh,
        "lue_pistekonfiguraatio",
        scoring_config,
    )
    monkeypatch.setattr(metrix_fgsmh, "DATA_DIR", tmp_path / "data" / "2027")
    monkeypatch.setattr(
        metrix_fgsmh,
        "hae_metrix_data",
        lambda _competition_id: api_data,
    )
    monkeypatch.setattr("builtins.input", lambda _prompt: str(api_data["Competition"]["ID"]))


def test_quarterly_api_run_updates_series_storage_and_excel(tmp_path, monkeypatch):
    registry = full_registry(
        statuses={"Q1": "ongoing"},
        metrix_ids={"Q1": 123456},
    )
    api_data = {
        "Competition": {
            "ID": 123456,
            "Name": "FGSMH Q1",
            "TourResults": [
                {
                    "UserID": "101",
                    "Name": "Pelaaja A",
                    "CountryCode": "FI",
                    "EventResults": [70, 80],
                },
                {
                    "UserID": "202",
                    "Name": "Pelaaja B",
                    "CountryCode": "FI",
                    "EventResults": [80, 70],
                },
            ],
            "Events": [{"Name": "Kisa 1"}, {"Name": "Kisa 2"}],
        }
    }
    mock_main_dependencies(monkeypatch, tmp_path, registry, api_data)

    metrix_fgsmh.main([])

    stored_path = tmp_path / "data" / "2027" / "Q1.json"
    stored = metrix_fgsmh.lue_tulosaineisto(stored_path)
    assert stored["status"] == "ongoing"
    assert {player["user_id"] for player in stored["players"]} == {"101", "202"}

    workbook = tmp_path / "excel-export" / "FGSMH_Sarjataulukko_123456.xlsx"
    assert workbook.exists()
    workbook_sheets = pd.ExcelFile(workbook).sheet_names
    assert workbook_sheets == [
        "Sarjapisteet",
        "Heitetyt_Tulokset",
        "uusi_Pisteet",
        "Pro_Tour",
    ]


def test_main_uses_registry_default_metrix_id_when_input_is_empty(
    tmp_path,
    monkeypatch,
):
    registry = full_registry(
        statuses={"Q1": "ongoing"},
        metrix_ids={"Q1": 123456},
    )
    api_data = {
        "Competition": {
            "ID": 123456,
            "Name": "FGSMH Q1",
            "TourResults": [
                {"UserID": "101", "Name": "Synthetic", "EventResults": [50]},
            ],
            "Events": [{"ID": 11, "Name": "Viikko 1"}],
        }
    }
    mock_main_dependencies(monkeypatch, tmp_path, registry, api_data)
    monkeypatch.setattr("builtins.input", lambda _prompt: "")
    requested_ids = []
    monkeypatch.setattr(
        metrix_fgsmh,
        "hae_metrix_data",
        lambda metrix_id: requested_ids.append(metrix_id) or api_data,
    )

    metrix_fgsmh.main([])

    assert requested_ids == ["123456", "11"]
    stored = metrix_fgsmh.lue_tulosaineisto(
        tmp_path / "data" / "2027" / "Q1.json"
    )
    assert stored["metrix_id"] == 123456


def test_main_does_not_use_historical_id_when_registry_default_is_unassigned(
    tmp_path,
    monkeypatch,
    capsys,
):
    registry = full_registry()
    mock_main_dependencies(monkeypatch, tmp_path, registry, {})
    monkeypatch.setattr("builtins.input", lambda _prompt: "")
    requested_ids = []
    monkeypatch.setattr(
        metrix_fgsmh,
        "hae_metrix_data",
        lambda metrix_id: requested_ids.append(metrix_id),
    )

    metrix_fgsmh.main([])

    assert requested_ids == []
    assert "Metrix ID:tä ei ole asetettu" in capsys.readouterr().out


def test_single_api_run_uses_metrix_place(tmp_path, monkeypatch):
    registry = full_registry(
        statuses={"VUOSIKOKOUS": "ongoing"},
        metrix_ids={"VUOSIKOKOUS": 654321},
    )
    api_data = {
        "Competition": {
            "ID": 654321,
            "Name": "Vuosikokous",
            "Results": [
                {"UserID": "101", "Name": "A", "Place": 1, "Sum": 50, "DNF": None},
                {"UserID": "202", "Name": "B", "Place": 4, "Sum": 60, "DNF": None},
                {"UserID": "303", "Name": "DNF", "Place": 0, "Sum": 90, "DNF": "2"},
            ],
        }
    }
    mock_main_dependencies(monkeypatch, tmp_path, registry, api_data)

    metrix_fgsmh.main([])

    stored = metrix_fgsmh.lue_tulosaineisto(
        tmp_path / "data" / "2027" / "VUOSIKOKOUS.json"
    )
    assert stored["status"] == "ongoing"
    assert stored["players"] == [
        {"user_id": "101", "name": "A", "rank": 1},
        {"user_id": "202", "name": "B", "rank": 4},
        {
            "user_id": "303",
            "name": "DNF",
            "rank": 5,
            "status": "DNF",
            "metrix_status": "2",
            "sum": 90,
            "place": 0,
            "withdrawals": [
                {"dnf": "2", "sum": 90, "place": 0, "round_id": None}
            ],
        },
    ]


def test_outside_competition_does_not_modify_pro_tour_storage(
    tmp_path,
    monkeypatch,
    capsys,
):
    registry = full_registry(
        statuses={"Q1": "completed"},
        metrix_ids={"Q1": 123456},
    )
    api_data = {
        "Competition": {
            "ID": 999999,
            "Name": "Ei Pro Touria",
            "Results": [
                {
                    "UserID": "101",
                    "Name": "A",
                    "Place": 1,
                    "Sum": 50,
                    "DNF": None,
                },
                {
                    "UserID": "202",
                    "Name": "Keskeytti",
                    "Place": 0,
                    "Sum": 0,
                    "DNF": "DNF",
                },
            ],
        }
    }
    mock_main_dependencies(monkeypatch, tmp_path, registry, api_data)

    metrix_fgsmh.main([])

    assert not (tmp_path / "data" / "2027").exists()
    assert "DNF" in capsys.readouterr().out
    workbook = tmp_path / "excel-export" / "FGSMH_Sarjataulukko_999999.xlsx"
    weekly_report = pd.read_excel(workbook, sheet_name="uusi_Pisteet")
    dnf_player = weekly_report.set_index("UserID").loc[202]
    assert dnf_player["Tila: Ei Pro Touria"] == "DNF"
    assert dnf_player["UudetPisteet: Ei Pro Touria"] == 1


def test_rerun_replaces_only_selected_competition(tmp_path, monkeypatch):
    registry = full_registry(
        statuses={"Q1": "ongoing", "Q2": "ongoing"},
        metrix_ids={"Q1": 123456, "Q2": 123457},
    )
    data_dir = tmp_path / "data" / "2027"
    data_dir.mkdir(parents=True)
    metrix_fgsmh.tallenna_tulosaineisto(
        {
            "season": 2027,
            "event_id": "Q2",
            "metrix_id": 123457,
            "status": "ongoing",
            "fetched_at": "2027-01-01T12:00:00+00:00",
            "players": [{"user_id": "202", "name": "Sailyy", "rank": 2}],
        },
        data_dir=data_dir,
    )

    api_data = {
        "Competition": {
            "ID": 123456,
            "Name": "Q1",
            "TourResults": [
                {
                    "UserID": "101",
                    "Name": "Uusi",
                    "CountryCode": "FI",
                    "EventResults": [70],
                },
            ],
            "Events": [{"Name": "Kisa"}],
        }
    }
    mock_main_dependencies(monkeypatch, tmp_path, registry, api_data)

    metrix_fgsmh.main([])

    q1 = metrix_fgsmh.lue_tulosaineisto(data_dir / "Q1.json")
    q2 = metrix_fgsmh.lue_tulosaineisto(data_dir / "Q2.json")
    assert [player["user_id"] for player in q1["players"]] == ["101"]
    assert [player["user_id"] for player in q2["players"]] == ["202"]


def test_status_change_to_completed_requires_successful_rerun(tmp_path, monkeypatch):
    registry = full_registry(
        statuses={"Q1": "ongoing"},
        metrix_ids={"Q1": 123456},
    )
    api_data = {
        "Competition": {
            "ID": 123456,
            "Name": "Q1",
            "TourResults": [
                {
                    "UserID": "101",
                    "Name": "A",
                    "CountryCode": "FI",
                    "EventResults": [70],
                },
            ],
            "Events": [{"Name": "Kisa"}],
        }
    }
    mock_main_dependencies(monkeypatch, tmp_path, registry, api_data)
    metrix_fgsmh.main([])

    stored = metrix_fgsmh.lue_tulosaineisto(
        tmp_path / "data" / "2027" / "Q1.json"
    )
    assert stored["status"] == "ongoing"

    registry["competitions"]["Q1"]["status"] = "completed"
    standings, event_states, warnings = metrix_fgsmh.laske_pro_tour_sarjataulukko(
        registry,
        scoring_config(),
        data_dir=tmp_path / "data" / "2027",
    )
    assert event_states["Q1"]["status"] == "conflict"
    assert standings.empty
    assert warnings

    metrix_fgsmh.main([])
    stored = metrix_fgsmh.lue_tulosaineisto(
        tmp_path / "data" / "2027" / "Q1.json"
    )
    assert stored["status"] == "completed"


def test_invalid_api_data_does_not_destroy_old_storage(tmp_path, monkeypatch):
    registry = full_registry(
        statuses={"VUOSIKOKOUS": "ongoing"},
        metrix_ids={"VUOSIKOKOUS": 654321},
    )
    data_dir = tmp_path / "data" / "2027"
    data_dir.mkdir(parents=True)
    target = data_dir / "VUOSIKOKOUS.json"
    metrix_fgsmh.tallenna_tulosaineisto(
        {
            "season": 2027,
            "event_id": "VUOSIKOKOUS",
            "metrix_id": 654321,
            "status": "ongoing",
            "fetched_at": "2027-01-01T12:00:00+00:00",
            "players": [{"user_id": "101", "name": "A", "rank": 1}],
        },
        data_dir=data_dir,
    )
    api_data = {
        "Competition": {
            "ID": 654321,
            "Name": "Vuosikokous",
            "Results": [],
        }
    }
    mock_main_dependencies(monkeypatch, tmp_path, registry, api_data)

    metrix_fgsmh.main([])

    assert metrix_fgsmh.lue_tulosaineisto(target)["players"] == [
        {"user_id": "101", "name": "A", "rank": 1},
    ]


def test_vuosikokous_uses_metrix_final_place(tmp_path, monkeypatch):
    registry = full_registry(
        statuses={"VUOSIKOKOUS": "completed"},
        metrix_ids={"VUOSIKOKOUS": 3557984},
    )
    api_data = {
        "Competition": {
            "ID": 3557984,
            "Name": "FGSMH 2026/Q2 → 8. Vuosikokous",
            "Results": [
                {"UserID": "101", "Name": "A", "Place": 3, "Sum": 50, "DNF": None},
                {"UserID": "202", "Name": "B", "Place": 7, "Sum": 60, "DNF": None},
            ],
        }
    }
    mock_main_dependencies(monkeypatch, tmp_path, registry, api_data)

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "3557984",
        api_data,
        None,
        registry,
        data_dir=tmp_path / "data" / "2027",
    )

    stored = metrix_fgsmh.lue_tulosaineisto(
        tmp_path / "data" / "2027" / "VUOSIKOKOUS.json"
    )
    assert stored["status"] == "completed"
    assert stored["players"] == [
        {"user_id": "101", "name": "A", "rank": 3},
        {"user_id": "202", "name": "B", "rank": 7},
    ]


def test_sjogren_uses_main_competition_final_places_not_tour_ranking(tmp_path):
    registry = full_registry(
        statuses={"SJOGREN": "completed"},
        metrix_ids={"SJOGREN": 3536676},
    )
    registry["competitions"]["SJOGREN"]["result_metrix_id"] = 3536677
    tour_data = {
        "Competition": {
            "ID": 3536676,
            "Name": "FGSMH Sjögren Tour 2026",
            "Events": [{"Name": "Main"}, {"Name": "Warm-up"}],
            "TourResults": [
                {
                    "UserID": "101",
                    "Name": "A",
                    "CountryCode": "FI",
                    "Place": 1,
                    "DNF": None,
                },
                {
                    "UserID": "202",
                    "Name": "B",
                    "CountryCode": "FI",
                    "Place": 2,
                    "DNF": None,
                },
            ],
        }
    }
    main_competition_data = {
        "Competition": {
            "ID": 3536677,
            "Name": "Sjögren Tour 2026 main competition",
            "TourResults": [
                {"UserID": "101", "Name": "A", "Place": 5, "EventResults": [40, 50], "DNF": None},
                {"UserID": "202", "Name": "B", "Place": 1, "EventResults": [45, 45], "DNF": None},
                {"UserID": None, "Name": "Team", "Place": 1},
            ],
        }
    }

    metrix_fgsmh.paivita_pro_tour_tulosaineisto(
        "3536676",
        tour_data,
        None,
        registry,
        data_dir=tmp_path,
        result_json_data=main_competition_data,
    )

    stored = metrix_fgsmh.lue_tulosaineisto(tmp_path / "SJOGREN.json")
    assert stored["players"] == [
        {"user_id": "202", "name": "B", "rank": 1},
        {"user_id": "101", "name": "A", "rank": 5},
    ]
    assert stored["result_metrix_id"] == 3536677


def test_single_competition_skips_weekly_101_scoring(tmp_path, monkeypatch):
    registry = full_registry(
        statuses={"VUOSIKOKOUS": "ongoing"},
        metrix_ids={"VUOSIKOKOUS": 654321},
    )
    api_data = {
        "Competition": {
            "ID": 654321,
            "Name": "Vuosikokous",
            "Results": [
                {"UserID": "101", "Name": "A", "Place": 1, "Sum": 50, "DNF": None},
            ],
        }
    }
    mock_main_dependencies(monkeypatch, tmp_path, registry, api_data)

    def unexpected_weekly_scoring(*_args, **_kwargs):
        raise AssertionError("single-kilpailulle ei pidä laskea 101–1-pisteitä")

    monkeypatch.setattr(metrix_fgsmh, "laske_sarjapisteet", unexpected_weekly_scoring)
    monkeypatch.setattr(metrix_fgsmh, "laske_uudet_pisteet", unexpected_weekly_scoring)

    metrix_fgsmh.main([])

    stored = metrix_fgsmh.lue_tulosaineisto(
        tmp_path / "data" / "2027" / "VUOSIKOKOUS.json"
    )
    assert stored["players"] == [{"user_id": "101", "name": "A", "rank": 1}]
    workbook = pd.ExcelFile(
        tmp_path / "excel-export" / "FGSMH_Sarjataulukko_654321.xlsx"
    )
    assert workbook.sheet_names == [
        "Sarjapisteet",
        "Heitetyt_Tulokset",
        "uusi_Pisteet",
        "Pro_Tour",
    ]


def test_sjogren_fetches_registered_final_results_and_skips_weekly_scoring(
    tmp_path,
    monkeypatch,
):
    registry = full_registry(
        statuses={"SJOGREN": "completed"},
        metrix_ids={"SJOGREN": 3536676},
    )
    registry["competitions"]["SJOGREN"]["result_metrix_id"] = 3536677
    parent_data = {
        "Competition": {
            "ID": 3536676,
            "Name": "FGSMH Sjögren Tour 2026",
            "TourResults": [
                {"UserID": "101", "Name": "A", "Place": 1, "DNF": None},
            ],
            "Events": [{"Name": "Main"}, {"Name": "Warm-up"}],
        }
    }
    main_data = {
        "Competition": {
            "ID": 3536677,
            "Name": "FGSMH Sjögren Tour 2026 → Main competition",
            "TourResults": [
                {"UserID": "101", "Name": "A", "Place": 5, "DNF": None},
                {"UserID": "202", "Name": "B", "Place": 1, "DNF": None},
            ],
        }
    }
    mock_main_dependencies(monkeypatch, tmp_path, registry, parent_data)
    requested_ids = []

    def fetch_event(metrix_id):
        requested_ids.append(int(metrix_id))
        return {3536676: parent_data, 3536677: main_data}[int(metrix_id)]

    monkeypatch.setattr(metrix_fgsmh, "hae_metrix_data", fetch_event)

    def unexpected_weekly_scoring(*_args, **_kwargs):
        raise AssertionError("single-kilpailulle ei pidä laskea 101–1-pisteitä")

    monkeypatch.setattr(metrix_fgsmh, "laske_sarjapisteet", unexpected_weekly_scoring)
    monkeypatch.setattr(metrix_fgsmh, "laske_uudet_pisteet", unexpected_weekly_scoring)

    metrix_fgsmh.main([])

    assert requested_ids == [3536676, 3536677]
    stored = metrix_fgsmh.lue_tulosaineisto(
        tmp_path / "data" / "2027" / "SJOGREN.json"
    )
    assert stored["result_metrix_id"] == 3536677
    assert stored["players"] == [
        {"user_id": "202", "name": "B", "rank": 1},
        {"user_id": "101", "name": "A", "rank": 5},
    ]


def test_local_only_recalculation_skips_cancelled_saved_results_and_api(
    tmp_path,
    monkeypatch,
    capsys,
):
    registry = full_registry(
        statuses={"Q1": "cancelled"},
        metrix_ids={"Q1": 123456},
    )
    data_dir = tmp_path / "data" / "2027"
    data_dir.mkdir(parents=True)
    metrix_fgsmh.tallenna_tulosaineisto(
        {
            "season": 2027,
            "event_id": "Q1",
            "metrix_id": 123456,
            "status": "completed",
            "fetched_at": "2027-01-01T12:00:00+00:00",
            "players": [{"user_id": "101", "name": "A", "rank": 1}],
        },
        data_dir=data_dir,
    )
    monkeypatch.setattr(
        metrix_fgsmh,
        "lue_kilpailurekisteri",
        lambda: registry,
    )
    monkeypatch.setattr(
        metrix_fgsmh,
        "lue_pistekonfiguraatio",
        scoring_config,
    )
    monkeypatch.setattr(metrix_fgsmh, "DATA_DIR", data_dir)
    monkeypatch.setattr(
        metrix_fgsmh,
        "hae_metrix_data",
        lambda _competition_id: pytest.fail("API-hakua ei saanut kutsua"),
    )
    monkeypatch.setattr(metrix_fgsmh, "nayta_logo", lambda: None)

    metrix_fgsmh.main(["--protour-only"])
    output = capsys.readouterr().out
    assert "Q1 (PERUUTETTU)" in output
    assert "PUUTTUU" not in output


def test_cancelled_competition_does_not_fetch_or_replace_existing_results(
    tmp_path,
    monkeypatch,
):
    registry = full_registry(
        statuses={"MEIKKU": "cancelled"},
        metrix_ids={"MEIKKU": 654321},
    )
    api_data = {"Competition": {"ID": 654321, "Name": "Peruttu"}}
    mock_main_dependencies(monkeypatch, tmp_path, registry, api_data)
    monkeypatch.setattr(metrix_fgsmh, "nayta_logo", lambda: None)
    monkeypatch.setattr(
        metrix_fgsmh,
        "hae_metrix_data",
        lambda _competition_id: pytest.fail("Peruutetusta kilpailusta ei haeta APIa"),
    )

    data_dir = tmp_path / "data" / "2027"
    data_dir.mkdir(parents=True)
    original = {
        "season": 2027,
        "event_id": "MEIKKU",
        "metrix_id": 654321,
        "status": "ongoing",
        "fetched_at": "2027-01-01T12:00:00+00:00",
        "players": [{"user_id": "101", "name": "A", "rank": 1}],
    }
    (data_dir / "MEIKKU.json").write_text(
        json.dumps(original),
        encoding="utf-8",
    )

    metrix_fgsmh.main([])

    assert metrix_fgsmh.lue_tulosaineisto(data_dir / "MEIKKU.json") == original
