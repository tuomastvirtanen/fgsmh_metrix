from unittest.mock import Mock, patch

import pytest

import metrix_fgsmh


def test_api_fetch_uses_requested_competition_id():
    response = Mock()
    response.json.return_value = {"Competition": {"ID": 3683995, "Results": []}}

    with patch("metrix_fgsmh.requests.get", return_value=response) as get:
        data = metrix_fgsmh.hae_metrix_data("3683995")

    assert data == {"Competition": {"ID": 3683995, "Results": []}}
    get.assert_called_once_with(
        "https://discgolfmetrix.com/api.php?content=result&id=3683995",
        timeout=10,
    )
    response.raise_for_status.assert_called_once_with()


def test_api_fetch_returns_none_on_request_failure():
    with patch("metrix_fgsmh.requests.get", side_effect=RuntimeError("network failure")):
        data = metrix_fgsmh.hae_metrix_data("3683995")

    assert data is None


def test_single_competition_parser_uses_metrix_user_id():
    competition = {
        "Name": "Testikisa",
        "Results": [
            {
                "UserID": "24630",
                "Name": "Pelaaja",
                "CountryCode": "FI",
                "Place": 2,
                "Sum": 58,
                "DNF": None,
            }
        ],
    }

    df, event_names, competition_name = metrix_fgsmh.parsi_yksittainen_kisa(
        competition
    )

    assert competition_name == "Testikisa"
    assert event_names == ["Testikisa"]
    assert df.loc[0, "UserID"] == "24630"
    assert df.loc[0, "Testikisa"] == 58


def test_series_parser_uses_user_id_and_event_columns():
    competition = {
        "Name": "Testisarja",
        "Events": [{"Name": "Q1"}, {"Name": "Q2"}],
        "TourResults": [
            {
                "UserID": "123",
                "Name": "Pelaaja",
                "CountryCode": "FI",
                "EventResults": [50, None],
            }
        ],
    }
    json_data = {"Competition": competition}

    df, event_names, competition_name = metrix_fgsmh.parsi_perustulokset(json_data)

    assert competition_name == "Testisarja"
    assert event_names == ["Q1", "Q2"]
    assert df.loc[0, "UserID"] == "123"
    assert df.loc[0, "Q1"] == 50


def test_explicit_null_differs_from_missing_status_field():
    assert metrix_fgsmh._metrix_kilpailutila({"DNF": None}) == (
        "FINISHED",
        None,
    )
    assert metrix_fgsmh._metrix_kilpailutila({}) == ("UNKNOWN", None)


def test_series_parser_skips_rows_without_user_id():
    competition = {
        "Name": "Sjögren Tour",
        "Events": [{"Name": "Main"}, {"Name": "Doubles"}],
        "TourResults": [
            {
                "UserID": "101",
                "Name": "A",
                "CountryCode": "FI",
                "EventResults": [50, 60],
            },
            {
                "UserID": None,
                "Name": "Team A",
                "CountryCode": None,
                "EventResults": [45, None],
            },
        ],
    }

    df, event_names, competition_name = metrix_fgsmh.parsi_perustulokset(
        {"Competition": competition}
    )

    assert competition_name == "Sjögren Tour"
    assert len(df) == 1
    assert df.loc[0, "UserID"] == "101"
    assert "Team A" not in df["Nimi"].tolist()


@pytest.mark.parametrize(
    "json_data",
    [
        None,
        {},
        {"Competition": None},
        {"Competition": []},
    ],
)
def test_invalid_metrix_response_is_rejected(json_data):
    with pytest.raises(ValueError, match="Metrix"):
        metrix_fgsmh.parsi_perustulokset(json_data)


def test_subcompetition_results_are_aggregated_by_user_id():
    competition = {
        "Name": "Meikku Challenge",
        "Results": [],
        "SubCompetitions": [
            {
                "Results": [
                    {"UserID": "101", "Name": "A", "Sum": 39, "Place": 1, "DNF": None},
                    {"UserID": "202", "Name": "B", "Sum": 40, "Place": 2, "DNF": None},
                ]
            },
            {
                "Results": [
                    {"UserID": "101", "Name": "A", "Sum": 45, "Place": 3, "DNF": None},
                    {"UserID": "202", "Name": "B", "Sum": 43, "Place": 1, "DNF": None},
                ]
            },
        ],
    }

    df, event_names, competition_name = metrix_fgsmh.parsi_yksittainen_kisa(
        competition
    )

    assert competition_name == "Meikku Challenge"
    assert event_names == ["Meikku Challenge"]
    assert df.set_index("UserID").loc["101", "Meikku Challenge"] == 84
    assert df.set_index("UserID").loc["202", "Meikku Challenge"] == 83


def test_events_order_is_aligned_by_week_number_not_events_list_index():
    competition = {
        "Name": "Q2",
        "Events": [
            {"ID": 12, "Name": "5. Talma"},
            {"ID": 11, "Name": "4. Vols"},
            {"ID": 10, "Name": "3. PopUp"},
        ],
        "TourResults": [
            {
                "UserID": "101",
                "Name": "A",
                "EventResults": [40, 41, 42, 43, 44],
            }
        ],
    }
    individual = {
        "12": {
            "ID": 12,
            "Results": [
                {"UserID": "101", "Name": "A", "Sum": 44, "Place": 1, "DNF": None}
            ],
        }
    }

    df, event_names, _, warnings = metrix_fgsmh.parsi_perustulokset(
        {"Competition": competition},
        individual_competitions=individual,
        return_warnings=True,
    )

    assert event_names == ["3. PopUp", "4. Vols", "5. Talma"]
    assert df.loc[0, "5. Talma"] == 44
    assert df.loc[0, "Tila: 5. Talma"] == "FINISHED"
    assert not warnings


def test_aggregate_only_player_is_marked_unknown_and_not_scored():
    competition = {
        "Name": "Q",
        "Events": [{"ID": 10, "Name": "1. Tali"}],
        "TourResults": [
            {"UserID": "24630", "Name": "Aggregate Only", "EventResults": [61]}
        ],
    }
    individual = {
        "10": {
            "ID": 10,
            "Results": [],
        }
    }

    df, _, _, warnings = metrix_fgsmh.parsi_perustulokset(
        {"Competition": competition},
        individual_competitions=individual,
        return_warnings=True,
    )

    assert df.loc[0, "Tila: 1. Tali"] == "UNKNOWN"
    assert any("vain kvartaalin aggregaatissa" in warning for warning in warnings)
    with pytest.raises(ValueError, match="tuntematon"):
        metrix_fgsmh.laske_uudet_pisteet(df, ["1. Tali"])


def test_tourresults_fallback_resolves_parent_talvi_tali_style_results():
    competition = {
        "Name": "Talvi-Tali",
        "Results": [],
        "SubCompetitions": [],
        "TourResults": [
            {
                "UserID": "54978",
                "Name": "Tero Hämäläinen",
                "Place": 1,
                "EventResults": [37, 16],
                "Total": 53,
            },
            {
                "UserID": "42450",
                "Name": "Oskari Karttunen",
                "Place": 2,
                "EventResults": [39, 15],
                "Total": 54,
            },
        ],
    }

    players = metrix_fgsmh._poimi_viikkokisan_yksittaiset_pelaajat(
        competition
    )

    assert players["54978"]["status"] == "FINISHED"
    assert players["54978"]["sum"] == 53
    assert players["42450"]["sum"] == 54


def test_subcompetition_results_are_used_when_direct_results_are_empty():
    competition = {
        "Name": "Q2",
        "Events": [{"ID": 10, "Name": "3. PopUp"}],
        "TourResults": [
            {"UserID": "101", "Name": "A", "EventResults": [0, 0, 73]},
            {"UserID": "202", "Name": "B", "EventResults": [0, 0, 81]},
        ],
    }
    individual = {
        "10": {
            "ID": 10,
            "Results": [],
            "SubCompetitions": [
                {
                    "ID": 101,
                    "Results": [
                        {"UserID": "101", "Name": "A", "Sum": 23, "DNF": None},
                        {"UserID": "202", "Name": "B", "Sum": 27, "DNF": None},
                    ],
                },
                {
                    "ID": 102,
                    "Results": [
                        {"UserID": "101", "Name": "A", "Sum": 24, "DNF": None},
                        {"UserID": "202", "Name": "B", "Sum": 26, "DNF": None},
                    ],
                },
                {
                    "ID": 103,
                    "Results": [
                        {"UserID": "101", "Name": "A", "Sum": 26, "DNF": None},
                        {"UserID": "202", "Name": "B", "Sum": 28, "DNF": None},
                    ],
                },
            ],
        }
    }

    df, event_names, _, warnings = metrix_fgsmh.parsi_perustulokset(
        {"Competition": competition},
        individual_competitions=individual,
        return_warnings=True,
    )
    statuses = df.set_index("UserID")[f"Tila: {event_names[0]}"]

    assert statuses.to_dict() == {"101": "FINISHED", "202": "FINISHED"}
    assert df.set_index("UserID").loc["101", "3. PopUp"] == 73
    assert not warnings


def test_partial_subcompetition_result_is_not_confirmed_as_finished():
    competition = {
        "Name": "Q",
        "Events": [{"ID": 10, "Name": "1. Testi"}],
        "TourResults": [
            {"UserID": "101", "Name": "A", "EventResults": [50]},
        ],
    }
    individual = {
        "10": {
            "ID": 10,
            "Results": [],
            "SubCompetitions": [
                {
                    "ID": 101,
                    "Results": [
                        {"UserID": "101", "Name": "A", "Sum": 50, "DNF": None},
                    ],
                },
                {"ID": 102, "Results": []},
            ],
        }
    }

    df, _, _, warnings = metrix_fgsmh.parsi_perustulokset(
        {"Competition": competition},
        individual_competitions=individual,
        return_warnings=True,
    )

    assert df.loc[0, "Tila: 1. Testi"] == "UNKNOWN"
    assert df.loc[0, "1. Testi"] is not None
    assert any("aggreg" in warning.lower() for warning in warnings) is False


def test_failed_individual_api_fetch_is_reported(monkeypatch):
    competition = {
        "Name": "Q",
        "Events": [{"ID": 10, "Name": "1. Tali"}],
        "TourResults": [
            {"UserID": "101", "Name": "A", "EventResults": [50]}
        ],
    }

    def failed_fetch(_event_id):
        return None

    with pytest.raises(ValueError, match="API-haku epäonnistui"):
        metrix_fgsmh.hae_sarjan_yksittaiset_tulokset(
            {"Competition": competition},
            fetcher=failed_fetch,
        )


def test_future_cancelled_and_excluded_events_are_not_fetched():
    competition = {
        "Name": "Q",
        "Events": [
            {"ID": 10, "Name": "1. Pelattu"},
            {"ID": 11, "Name": "2. Tuleva"},
            {"ID": 12, "Name": "3. Peruttu"},
        ],
        "TourResults": [
            {"UserID": "101", "Name": "A", "EventResults": [50, None, None]}
        ],
    }
    requested = []

    def fetch(event_id):
        requested.append(event_id)
        return {
            "Competition": {
                "ID": event_id,
                "Results": [
                    {"UserID": "101", "Name": "A", "Sum": 50, "DNF": None}
                ],
            }
        }

    data = metrix_fgsmh.hae_sarjan_yksittaiset_tulokset(
        {"Competition": competition},
        excluded_event_ids={12},
        fetcher=fetch,
    )

    assert requested == ["10"]
    assert set(data) == {"10"}


@pytest.mark.parametrize("raw_status", [1, "1", 2, "2", "DNF"])
def test_dnf_code_variants_increase_participation(raw_status):
    competition = {
        "Name": "Viikkokisa",
        "Results": [
            {"UserID": "101", "Name": "Valmis", "Sum": 50, "Place": 1, "DNF": None},
            {
                "UserID": "202",
                "Name": "Keskeytti",
                "Sum": 0,
                "Place": 2,
                "DNF": raw_status,
            },
        ],
    }

    df, event_names, _ = metrix_fgsmh.parsi_yksittainen_kisa(competition)
    points = metrix_fgsmh.laske_uudet_pisteet(df, event_names).set_index("UserID")

    assert points.loc["202", "Osallistumiset_yht"] == 1


def test_weekly_scoring_distinguishes_dnf_dns_and_dq():
    competition = {
        "Name": "Viikkokisa",
        "Results": [
            {"UserID": "101", "Name": "Valmis", "Sum": 50, "Place": 1, "DNF": None},
            {"UserID": "202", "Name": "Keskeytti", "Sum": 0, "Place": 1, "DNF": "DNF"},
            {"UserID": "303", "Name": "Ei aloittanut", "Sum": 0, "Place": 1, "DNF": "DNS"},
            {"UserID": "404", "Name": "Hylätty", "Sum": 55, "Place": 2, "DNF": "DQ"},
        ],
    }

    df, event_names, _ = metrix_fgsmh.parsi_yksittainen_kisa(competition)
    old_points = metrix_fgsmh.laske_sarjapisteet(df, event_names).set_index("UserID")
    current_points = metrix_fgsmh.laske_uudet_pisteet(df, event_names).set_index("UserID")

    assert df.set_index("UserID")["Tila: Viikkokisa"].to_dict() == {
        "101": "FINISHED",
        "202": "DNF",
        "303": "DNS",
        "404": "DSQ",
    }
    assert current_points.loc["202", "UudetPisteet: Viikkokisa"] == 1
    assert current_points.loc["202", "Osallistumiset_yht"] == 1
    assert current_points.loc["303", "Osallistumiset_yht"] == 0
    assert current_points.loc["404", "Osallistumiset_yht"] == 0
    assert old_points.loc["202", "Osallistumiset_yht"] == 1
    assert old_points.loc["303", "Osallistumiset_yht"] == 0
    assert old_points.loc["404", "Osallistumiset_yht"] == 0


@pytest.mark.parametrize(
    ("raw_status", "expected"),
    [
        (None, "FINISHED"),
        (0, "FINISHED"),
        ("0", "FINISHED"),
        (1, "DNF"),
        ("1", "DNF"),
        (2, "DNF"),
        ("2", "DNF"),
        ("DNF", "DNF"),
        ("DNS", "DNS"),
        ("DQ", "DSQ"),
        ("DSQ", "DSQ"),
        ("UNKNOWN", "UNKNOWN"),
    ],
)
def test_metrix_status_codes(raw_status, expected):
    status, _ = metrix_fgsmh._metrix_kilpailutila(
        {"DNF": raw_status}
    )
    assert status == expected


def test_unknown_metrix_dnf_code_is_not_scored():
    competition = {
        "Name": "Viikkokisa",
        "Results": [
            {"UserID": "101", "Name": "Tulos", "Sum": 50, "Place": 1, "DNF": None},
            {"UserID": "202", "Name": "Tuntematon", "Sum": 0, "Place": 2, "DNF": "9"},
        ],
    }

    df, event_names, _ = metrix_fgsmh.parsi_yksittainen_kisa(competition)

    assert df.set_index("UserID").loc["202", "Tila: Viikkokisa"] == "UNKNOWN"
    with pytest.raises(ValueError, match="tuntematon"):
        metrix_fgsmh.laske_uudet_pisteet(df, event_names)


def test_quarterly_parser_excludes_cancelled_event_ids_and_vuosikokous_for_2027():
    registry = {
        "season": 2027,
        "competitions": {
            "Q2": {"type": "series", "cancelled_event_ids": [77]},
            "VUOSIKOKOUS": {"type": "single", "metrix_id": 88},
        },
    }
    competition = {
        "Name": "Q2",
        "Events": [
            {"ID": 11, "Name": "Viikko 1"},
            {"ID": 77, "Name": "Peruttu viikko"},
            {"ID": 88, "Name": "Vuosikokous"},
        ],
        "TourResults": [
            {"UserID": "101", "Name": "Pelaaja A", "EventResults": [50, 0, 100]},
            {"UserID": "202", "Name": "Pelaaja B", "EventResults": [60, 10, 0]},
        ],
    }

    excluded = metrix_fgsmh.sarjan_poissuljettavat_tapahtumat(registry, "Q2")
    df, event_names, _ = metrix_fgsmh.parsi_perustulokset(
        {"Competition": competition},
        excluded_event_ids=excluded,
    )

    assert event_names == ["Viikko 1"]
    assert df.loc[0, "Viikko 1"] == 50
    points = metrix_fgsmh.laske_uudet_pisteet(df, event_names).set_index("UserID")
    assert points.loc["101", "UudetPisteet: Viikko 1"] == 100
    assert points.loc["202", "UudetPisteet: Viikko 1"] == 1
    assert points["Osallistumiset_yht"].to_dict() == {"101": 1, "202": 1}


def test_2026_q2_vuosikokous_remains_in_historical_event_list():
    registry = {
        "season": 2026,
        "competitions": {
            "Q2": {"type": "series", "cancelled_event_ids": []},
            "VUOSIKOKOUS": {"type": "single", "metrix_id": 3557984},
        },
    }
    competition = {
        "Name": "Q2 2026",
        "Events": [{"ID": 3557984, "Name": "Vuosikokous"}],
        "TourResults": [
            {"UserID": "101", "Name": "Pelaaja", "EventResults": [42]},
        ],
    }

    excluded = metrix_fgsmh.sarjan_poissuljettavat_tapahtumat(registry, "Q2")
    df, event_names, _ = metrix_fgsmh.parsi_perustulokset(
        {"Competition": competition},
        excluded_event_ids=excluded,
    )

    assert event_names == ["Vuosikokous"]
    assert df.loc[0, "Vuosikokous"] == 42


def test_single_competition_uses_all_subcompetition_rounds():
    subcompetitions = [
        {
            "Results": [
                {"UserID": "101", "Name": "A", "Sum": 39, "DNF": None},
                {"UserID": "202", "Name": "B", "Sum": 40, "DNF": None},
            ]
        },
        {
            "Results": [
                {"UserID": "101", "Name": "A", "Sum": 45, "DNF": None},
                {"UserID": "202", "Name": "B", "Sum": 43, "DNF": None},
            ]
        },
        {
            "Results": [
                {"UserID": "101", "Name": "A", "Sum": 42, "DNF": None},
                {"UserID": "202", "Name": "B", "Sum": 44, "DNF": None},
            ]
        },
    ]

    totals, names, withdrawals = metrix_fgsmh.laske_yksittaisen_kierrokset(
        subcompetitions
    )

    assert totals == {"101": 126.0, "202": 127.0}
    assert names == {"101": "A", "202": "B"}
    assert withdrawals == {}
