#!/usr/bin/env python3
# Seuran pistelasku
import html
import argparse
import json
import os
import re
import sys
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests


CONFIG_DIR = Path("config")
SCORING_2027_PATH = CONFIG_DIR / "scoring_2027.json"
COMPETITIONS_2027_PATH = CONFIG_DIR / "competitions_2027.json"
DATA_DIR = Path("data") / "2027"
EXCEL_EXPORT_DIR = Path("excel-export")


PRO_TOUR_TERMINAL_COLORS = {
    "completed": "\033[38;2;100;150;216m",
    "ongoing": "\033[38;2;177;215;255m",
    "upcoming": "\033[38;2;133;139;148m",
    "cancelled": "\033[38;2;214;162;91m",
}

PRO_TOUR_EXCEL_STYLES = {
    "completed": ("244A83", "FFFFFF"),
    "ongoing": ("BDDDFB", "17365D"),
    "upcoming": ("545B66", "FFFFFF"),
    "cancelled": ("F2D5A0", "5D3B0A"),
}


def _ansi_output_enabled():
    if os.environ.get("NO_COLOR") is not None:
        return False
    return bool(getattr(sys.stdout, "isatty", lambda: False)())


def _ansi_color(text, status):
    if not _ansi_output_enabled():
        return str(text)
    color = PRO_TOUR_TERMINAL_COLORS.get(status)
    if color is None:
        return str(text)
    return f"{color}{text}\033[0m"


def lue_json_tiedosto(tiedostopolku):
    """Lukee JSON-tiedoston ja palauttaa objektin."""
    try:
        with open(tiedostopolku, "r", encoding="utf-8") as tiedosto:
            return json.load(tiedosto)
    except FileNotFoundError as exc:
        raise ValueError(f"Tiedostoa ei löytynyt: {tiedostopolku}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Epäkelpo JSON-tiedosto {tiedostopolku}: {exc}"
        ) from exc


def validoi_pistekonfiguraatio(config):
    """Validoi vuoden 2027 Pro Tour -pistekonfiguraation."""
    required_keys = {
        "season",
        "scoring_system",
        "placement_points",
        "default_finish_points",
        "non_participation_points",
    }
    if not isinstance(config, dict):
        raise ValueError("Pistekonfiguraation tulee olla JSON-objekti")
    missing = required_keys - config.keys()
    if missing:
        raise ValueError(
            "Pistekonfiguraatiosta puuttuu kentät: " + ", ".join(sorted(missing))
        )
    if config["season"] != 2027:
        raise ValueError("Pistekonfiguraation kausi ei ole 2027")
    if config["scoring_system"] != "unified":
        raise ValueError("Pistekonfiguraation scoring_system on virheellinen")

    placement_points = config["placement_points"]
    if not isinstance(placement_points, dict):
        raise ValueError("placement_points tulee olla JSON-objekti")
    if set(placement_points) != {str(place) for place in range(1, 41)}:
        raise ValueError("placement_points tulee sisältää tasan sijat 1–40")
    if any(
        isinstance(points, bool)
        or not isinstance(points, int)
        or points < 0
        for points in placement_points.values()
    ):
        raise ValueError("Sijoituspisteiden tulee olla ei-negatiivisia kokonaislukuja")

    for key in ("default_finish_points", "non_participation_points"):
        value = config[key]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{key} tulee olla ei-negatiivinen kokonaisluku")
    return config


def lue_pistekonfiguraatio(tiedostopolku=SCORING_2027_PATH):
    return validoi_pistekonfiguraatio(lue_json_tiedosto(tiedostopolku))


def validoi_kilpailurekisteri(config):
    """Validoi vuoden 2027 kilpailurekisterin."""
    if not isinstance(config, dict):
        raise ValueError("Kilpailurekisterin tulee olla JSON-objekti")
    if config.get("season") != 2027:
        raise ValueError("Kilpailurekisterin kausi ei ole 2027")

    competitions = config.get("competitions")
    if not isinstance(competitions, dict):
        raise ValueError("competitions tulee olla JSON-objekti")

    expected_events = {
        "Q1",
        "Q2",
        "Q3",
        "Q4",
        "VUOSIKOKOUS",
        "SJOGREN",
        "MEIKKU",
    }
    if set(competitions) != expected_events:
        raise ValueError(
            "Kilpailurekisterissä tulee olla tasan seitsemän vaadittua osakilpailua"
        )

    default_competition = config.get("default_competition")
    if default_competition not in competitions:
        raise ValueError("default_competition ei viittaa rekisterin kilpailuun")
    default_metrix_id = config.get("default_metrix_id")
    if default_metrix_id is not None and (
        isinstance(default_metrix_id, bool)
        or not isinstance(default_metrix_id, int)
        or default_metrix_id <= 0
    ):
        raise ValueError("default_metrix_id tulee olla positiivinen kokonaisluku")

    seen_ids = set()
    valid_types = {"series", "single"}
    valid_statuses = {"upcoming", "ongoing", "completed", "cancelled"}
    for event_id, competition in competitions.items():
        if not isinstance(competition, dict):
            raise ValueError(f"Kilpailun {event_id} asetusten tulee olla JSON-objekti")
        if competition.get("type") not in valid_types:
            raise ValueError(f"Kilpailun {event_id} type on virheellinen")
        if competition.get("status") not in valid_statuses:
            raise ValueError(f"Kilpailun {event_id} status on virheellinen")
        cancelled_event_ids = competition.get("cancelled_event_ids", [])
        if not isinstance(cancelled_event_ids, list):
            raise ValueError(
                f"Kilpailun {event_id} cancelled_event_ids tulee olla lista"
            )
        if cancelled_event_ids and competition.get("type") != "series":
            raise ValueError(
                f"Kilpailun {event_id} cancelled_event_ids kuuluu vain sarjakilpailuun"
            )
        if any(
            isinstance(cancelled_id, bool)
            or not isinstance(cancelled_id, int)
            or cancelled_id <= 0
            for cancelled_id in cancelled_event_ids
        ):
            raise ValueError(
                f"Kilpailun {event_id} cancelled_event_ids sisältää virheellisen tunnuksen"
            )
        if len(cancelled_event_ids) != len(set(cancelled_event_ids)):
            raise ValueError(
                f"Kilpailun {event_id} cancelled_event_ids sisältää saman tunnuksen kahdesti"
            )

        metrix_id = competition.get("metrix_id")
        if metrix_id is not None:
            if isinstance(metrix_id, bool) or not isinstance(metrix_id, int):
                raise ValueError(
                    f"Kilpailun {event_id} metrix_id tulee olla kokonaisluku tai null"
                )
            if metrix_id <= 0:
                raise ValueError(f"Kilpailun {event_id} metrix_id tulee olla positiivinen")
            if metrix_id in seen_ids:
                raise ValueError(
                    f"Metrix ID {metrix_id} on määritelty useammalle osakilpailulle"
                )
            seen_ids.add(metrix_id)
        result_metrix_id = competition.get("result_metrix_id")
        if result_metrix_id is not None and (
            isinstance(result_metrix_id, bool)
            or not isinstance(result_metrix_id, int)
            or result_metrix_id <= 0
        ):
            raise ValueError(
                f"Kilpailun {event_id} result_metrix_id tulee olla positiivinen kokonaisluku"
            )
    return config


def lue_kilpailurekisteri(tiedostopolku=COMPETITIONS_2027_PATH):
    return validoi_kilpailurekisteri(lue_json_tiedosto(tiedostopolku))


def lue_aktiivinen_oletuskilpailu(rekisteri):
    """Palauttaa oletuskilpailun event-id:n, nimen ja Metrix-tunnuksen."""
    default_metrix_id = rekisteri.get("default_metrix_id")
    default_event_id = rekisteri["default_competition"]
    default_config = rekisteri["competitions"][default_event_id]
    metrix_id = (
        default_metrix_id
        if default_metrix_id is not None
        else default_config.get("metrix_id")
    )
    name = (
        default_event_id
        if default_metrix_id is not None
        else default_event_id
    )
    return default_event_id, name, metrix_id


def aseta_oletuskilpailu(metrix_id, config_path=COMPETITIONS_2027_PATH):
    """Tallentaa annetun Metrix-tunnuksen pysyväksi oletuskilpailuksi."""
    try:
        parsed_id = int(metrix_id)
    except (TypeError, ValueError) as exc:
        raise ValueError("Oletuskilpailun Metrix-tunnuksen tulee olla positiivinen kokonaisluku") from exc
    if isinstance(metrix_id, bool) or parsed_id <= 0:
        raise ValueError("Oletuskilpailun Metrix-tunnuksen tulee olla positiivinen kokonaisluku")

    with open(config_path, "r", encoding="utf-8") as config_file:
        config = json.load(config_file)
    config = validoi_kilpailurekisteri(config)

    matching_event_id = None
    for event_id, competition in config["competitions"].items():
        if competition.get("metrix_id") == parsed_id:
            matching_event_id = event_id
            break

    if matching_event_id is not None:
        config["default_competition"] = matching_event_id
        config.pop("default_metrix_id", None)
    else:
        config["default_metrix_id"] = parsed_id

    temporary_path = None
    try:
        config_dir = Path(config_path).parent
        config_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=config_dir,
            prefix=".competitions.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(config, temporary, ensure_ascii=False, indent=2)
            temporary.write("\n")
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, config_path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass
    return parsed_id


def valmistele_aktiivisen_vuoden_nollaus(
    rekisteri,
    data_dir=None,
    archive_root=None,
):
    """Luo turvallisen nollauksen esikatselun ilman tiedostomuutosia."""
    if not isinstance(rekisteri, dict):
        raise ValueError("Kilpailurekisteri on puutteellinen")
    year = rekisteri.get("season")
    if isinstance(year, bool) or not isinstance(year, int) or year <= 0:
        raise ValueError("Aktiivisen kilpailuvuoden tunnus on puutteellinen")

    active_dir = Path(data_dir) if data_dir is not None else Path("data") / str(year)
    archive_root = Path(archive_root) if archive_root is not None else Path("data") / "archives"
    archive_dir = archive_root / str(year)
    source_files = (
        sorted(path for path in active_dir.glob("*.json") if path.is_file())
        if active_dir.exists()
        else []
    )
    return {
        "year": year,
        "active_dir": active_dir,
        "archive_dir": archive_dir,
        "source_files": source_files,
    }


def nollaa_aktiivinen_kilpailuvuosi(
    rekisteri,
    confirmation,
    data_dir=None,
    archive_root=None,
):
    """Arkistoi ja tyhjentää aktiivisen vuoden tulosaineiston vahvistuksen jälkeen."""
    preview = valmistele_aktiivisen_vuoden_nollaus(
        rekisteri,
        data_dir=data_dir,
        archive_root=archive_root,
    )
    year = preview["year"]
    required_confirmation = f"NOLLAA {year}"
    if confirmation != required_confirmation:
        raise ValueError(
            f"Nollaus peruutettiin; vahvistus vaaditaan muodossa {required_confirmation}"
        )

    active_dir = preview["active_dir"]
    archive_dir = preview["archive_dir"]
    source_files = preview["source_files"]

    if archive_dir.exists():
        raise ValueError(
            f"Arkisto kohteessa {archive_dir} on jo olemassa; vanhaa arkistoa ei korvata"
        )

    archive_dir.parent.mkdir(parents=True, exist_ok=True)
    archive_dir.mkdir()
    copied_files = []
    try:
        for source_file in source_files:
            copied_file = archive_dir / source_file.name
            if copied_file.exists():
                raise OSError(f"Arkistokohde on jo olemassa: {copied_file}")
            shutil.copy2(source_file, copied_file)
            copied_files.append(copied_file)
    except Exception:
        for copied_file in copied_files:
            try:
                copied_file.unlink()
            except FileNotFoundError:
                pass
        try:
            archive_dir.rmdir()
        except OSError:
            pass
        raise

    active_dir.mkdir(parents=True, exist_ok=True)
    removed_files = []
    try:
        for source_file in source_files:
            source_file.unlink()
            removed_files.append(source_file)
    except Exception as exc:
        for source_file in removed_files:
            archive_file = archive_dir / source_file.name
            if archive_file.exists():
                shutil.copy2(archive_file, source_file)
        raise OSError(f"Aktiivista tulosaineistoa ei voitu tyhjentää: {exc}") from exc

    return {
        "year": year,
        "active_dir": active_dir,
        "archive_dir": archive_dir,
        "archived_files": [archive_dir / path.name for path in source_files],
    }


def tunnista_pro_tour_kisa(kilpailu_id, rekisteri):
    """Palauttaa osakilpailun tunnuksen Metrix ID:n perusteella."""
    try:
        metrix_id = int(kilpailu_id)
    except (TypeError, ValueError):
        return None

    for event_id, competition in rekisteri["competitions"].items():
        if competition["metrix_id"] == metrix_id:
            return event_id
    return None


def sarjan_poissuljettavat_tapahtumat(rekisteri, event_id):
    """Palauttaa sarjasta rekisterin ja kauden sääntöjen mukaan pois jätettävät Metrix-ID:t."""
    competition = rekisteri.get("competitions", {}).get(event_id, {})
    excluded = set(competition.get("cancelled_event_ids", []))
    if rekisteri.get("season") == 2027 and event_id == "Q2":
        annual = rekisteri.get("competitions", {}).get("VUOSIKOKOUS", {})
        annual_id = annual.get("metrix_id")
        if (
            annual.get("type") == "single"
            and isinstance(annual_id, int)
            and not isinstance(annual_id, bool)
            and annual_id > 0
        ):
            excluded.add(annual_id)
    return excluded


def _metrix_kilpailutila(player):
    """Muuntaa Metrixin DNF-kentän tunnetuksi pelaajatilaksi."""
    if "DNF" not in player:
        return "UNKNOWN", None

    raw_status = player["DNF"]
    if isinstance(raw_status, bool):
        return "UNKNOWN", raw_status
    if raw_status is None or raw_status in (0, "0"):
        return "FINISHED", raw_status
    if isinstance(raw_status, str):
        normalized = raw_status.strip().upper()
        if normalized in {"DNF", "DNS"}:
            return normalized, raw_status
        if normalized in {"DQ", "DSQ"}:
            return "DSQ", raw_status
        if normalized in {"1", "2"}:
            return "DNF", raw_status
    elif raw_status in (1, 2):
        return "DNF", raw_status
    return "UNKNOWN", raw_status


def _koosta_kierrosten_kilpailutila(user_id, totals, withdrawals):
    """Määrittää kokonaiskilpailun tilan alikierrosten tilatietojen perusteella."""
    round_states = [
        row.get("status", "UNKNOWN")
        for row in withdrawals.get(user_id, [])
    ]
    if "UNKNOWN" in round_states:
        return "UNKNOWN"
    if "DSQ" in round_states:
        return "DSQ"
    if "DNF" in round_states:
        return "DNF"
    if "DNS" in round_states:
        return "DNF" if user_id in totals else "DNS"
    if user_id in totals:
        return "FINISHED"
    return "UNKNOWN"


def laske_pro_tour_pisteet(sijoitus, pistekonfiguraatio):
    """Laskee yhden Pro Tour -suorituksen pisteet hyväksytyn sijoituksen perusteella."""
    if sijoitus is None or isinstance(sijoitus, bool):
        return None
    if isinstance(sijoitus, str):
        try:
            sijoitus = float(sijoitus)
        except ValueError:
            return None
    if isinstance(sijoitus, float):
        if not sijoitus.is_integer():
            return None
        sijoitus = int(sijoitus)
    if not isinstance(sijoitus, int):
        return None
    if sijoitus <= 0:
        return None

    if sijoitus <= 40:
        return pistekonfiguraatio["placement_points"][str(sijoitus)]
    return pistekonfiguraatio["default_finish_points"]


def laske_pro_tour_kilpailun_pisteet(pelaajasijoitukset, pistekonfiguraatio):
    """Laskee pisteet jokaiselle UserID:lle yhdestä kilpailusta.

    Puuttuva tai virheellinen sijoitus ei tuota hyväksyttyä kilpailusuoritusta
    eikä sitä käsitellä 25 pisteen tuloksena.
    """
    points_by_user_id = {}
    for player in pelaajasijoitukset:
        if not isinstance(player, dict):
            continue
        user_id = player.get("user_id")
        if user_id is None:
            continue
        user_id = str(user_id)
        if not user_id:
            continue
        points = laske_pro_tour_pisteet(
            player.get("rank"),
            pistekonfiguraatio,
        )
        if points is not None:
            points_by_user_id[user_id] = points
    return points_by_user_id


def validoi_tulosaineisto(data):
    """Validoi tallennettavan Pro Tour -kilpailuaineiston."""
    required_keys = {
        "season",
        "event_id",
        "metrix_id",
        "status",
        "fetched_at",
        "players",
    }
    if not isinstance(data, dict):
        raise ValueError("Tulosaineiston tulee olla JSON-objekti")
    missing = required_keys - data.keys()
    if missing:
        raise ValueError(
            "Tulosaineistosta puuttuu kentät: " + ", ".join(sorted(missing))
        )
    if data["season"] != 2027:
        raise ValueError("Tulosaineiston kausi ei ole 2027")
    if not isinstance(data["event_id"], str) or not data["event_id"]:
        raise ValueError("Tulosaineiston event_id on virheellinen")
    if (
        isinstance(data["metrix_id"], bool)
        or not isinstance(data["metrix_id"], int)
        or data["metrix_id"] <= 0
    ):
        raise ValueError("Tulosaineiston metrix_id on virheellinen")
    result_metrix_id = data.get("result_metrix_id")
    if result_metrix_id is not None and (
        isinstance(result_metrix_id, bool)
        or not isinstance(result_metrix_id, int)
        or result_metrix_id <= 0
    ):
        raise ValueError("Tulosaineiston result_metrix_id on virheellinen")
    if data["status"] not in {"upcoming", "ongoing", "completed", "cancelled"}:
        raise ValueError("Tulosaineiston status on virheellinen")
    if not isinstance(data["fetched_at"], str):
        raise ValueError("Tulosaineiston fetched_at on virheellinen")
    try:
        datetime.fromisoformat(data["fetched_at"].replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Tulosaineiston fetched_at ei ole kelvollinen aikaleima") from exc

    players = data["players"]
    if not isinstance(players, list) or not players:
        raise ValueError("Tulosaineistossa ei ole hyväksyttyjä pelaajarivejä")

    seen_user_ids = set()
    for player in players:
        if not isinstance(player, dict):
            raise ValueError("Pelaajarivin tulee olla JSON-objekti")
        if not {"user_id", "name", "rank"} <= player.keys():
            raise ValueError("Pelaajariviltä puuttuu user_id, name tai rank")

        user_id = player["user_id"]
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("Pelaajan UserID on puuttuva tai virheellinen")
        if user_id in seen_user_ids:
            raise ValueError(f"Pelaajan UserID {user_id} esiintyy tulosaineistossa kahdesti")
        seen_user_ids.add(user_id)

        if not isinstance(player["name"], str) or not player["name"]:
            raise ValueError("Pelaajan nimi on puuttuva")

        rank = player["rank"]
        player_status = player.get("status")
        if player_status is None:
            player_status = (
                "DNF"
                if rank is None and player.get("withdrawals")
                else "FINISHED"
            )
        if player_status not in {"FINISHED", "DNF", "DNS", "DSQ", "UNKNOWN"}:
            raise ValueError("Pelaajan kilpailutila on virheellinen")
        withdrawals = player.get("withdrawals")
        if rank is None:
            if player_status == "FINISHED":
                raise ValueError("Hyväksytyltä pelaajalta puuttuu kilpailusijoitus")
            if player_status == "DNF" and (
                not isinstance(withdrawals, list) or not withdrawals
            ):
                raise ValueError("Keskeyttäneeltä pelaajalta puuttuu keskeytystiedot")
        elif (
            isinstance(rank, bool)
            or not isinstance(rank, int)
            or rank <= 0
        ):
            raise ValueError("Pelaajan kilpailusijoitus on virheellinen")
        elif player_status in {"DNS", "DSQ", "UNKNOWN"}:
            raise ValueError(
                f"{player_status}-tilassa olevalle pelaajalle ei voi asettaa sijoitusta"
            )
    return data


def lue_tulosaineisto(tiedostopolku):
    """Lukee ja validoi yhden kilpailun paikallisen tulosaineiston."""
    data = lue_json_tiedosto(tiedostopolku)
    return validoi_tulosaineisto(data)


def tallenna_tulosaineisto(data, data_dir=DATA_DIR):
    """Tallentaa tulosaineiston atomisesti osakilpailukohtaiseen tiedostoon."""
    validoi_tulosaineisto(data)
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / f"{data['event_id']}.json"
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=data_dir,
            prefix=f".{data['event_id']}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(data, temporary, ensure_ascii=False, indent=2)
            temporary.write("\n")
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_path, target)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass
    return target


def _muodosta_tulosaineisto(
    event_id,
    metrix_id,
    status,
    players,
    result_metrix_id=None,
):
    data = {
        "season": 2027,
        "event_id": event_id,
        "metrix_id": metrix_id,
        "status": status,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "players": players,
    }
    if result_metrix_id is not None and result_metrix_id != metrix_id:
        data["result_metrix_id"] = result_metrix_id
    return data


def muodosta_sarjakilpailun_tulosaineisto(
    event_id,
    metrix_id,
    status,
    sarjataulukko,
):
    """Muodostaa tulosaineiston kvartaalin 101–1-SarjaSijoitus-rivistä."""
    if not isinstance(sarjataulukko, pd.DataFrame) or sarjataulukko.empty:
        raise ValueError("Sarjakilpailun tulosaineisto on puutteellinen")
    required_columns = {"UserID", "Nimi", "SarjaSijoitus"}
    missing = required_columns - set(sarjataulukko.columns)
    if missing:
        raise ValueError(
            "Sarjakilpailun tulosaineistosta puuttuu sarakkeet: "
            + ", ".join(sorted(missing))
        )

    players = []
    seen_user_ids = set()
    for _, row in sarjataulukko.iterrows():
        user_id = row["UserID"]
        if pd.isna(user_id):
            raise ValueError("Sarjakilpailun tulosaineistossa on puuttuva UserID")
        user_id = str(user_id).strip()
        if not user_id or user_id == "0":
            raise ValueError("Sarjakilpailun tulosaineistossa on puuttuva UserID")
        if user_id in seen_user_ids:
            raise ValueError(f"Pelaajan UserID {user_id} esiintyy kahdesti")
        seen_user_ids.add(user_id)

        name = row["Nimi"]
        if pd.isna(name) or not str(name).strip():
            raise ValueError("Sarjakilpailun tulosaineistossa on puuttuva pelaajan nimi")
        rank = row["SarjaSijoitus"]
        if isinstance(rank, bool) or pd.isna(rank):
            raise ValueError("Sarjakilpailun tulosaineistossa on virheellinen sijoitus")
        rank_float = float(rank)
        if not rank_float.is_integer():
            raise ValueError("Sarjakilpailun tulosaineistossa on virheellinen sijoitus")
        rank = int(rank_float)
        if rank <= 0:
            raise ValueError("Sarjakilpailun tulosaineistossa on virheellinen sijoitus")

        players.append(
            {
                "user_id": user_id,
                "name": str(name).strip(),
                "rank": rank,
            }
        )

    data = _muodosta_tulosaineisto(
        event_id,
        metrix_id,
        status,
        players,
    )
    return validoi_tulosaineisto(data)


def _muodosta_suorat_tulossijoitukset(results, allow_missing_user_id):
    rows = []
    seen_user_ids = set()
    accepted = []
    dnfs = []
    non_scoring = []
    for player in results:
        if not isinstance(player, dict):
            raise ValueError("Yksittäisen kilpailun pelaajarivi on virheellinen")
        raw_user_id = player.get("UserID")
        if raw_user_id is None or isinstance(raw_user_id, bool):
            if allow_missing_user_id:
                continue
            raise ValueError("Yksittäisen kilpailun tulosaineistossa on puuttuva UserID")
        user_id = str(raw_user_id).strip()
        if not user_id or user_id == "0":
            if allow_missing_user_id:
                continue
            raise ValueError("Yksittäisen kilpailun tulosaineistossa on puuttuva UserID")
        if user_id in seen_user_ids:
            raise ValueError(f"Pelaajan UserID {user_id} esiintyy kahdesti")
        seen_user_ids.add(user_id)

        name = player.get("Name") or player.get("Nimi")
        if name is None or not str(name).strip():
            raise ValueError("Yksittäisen kilpailun tulosaineistossa on puuttuva pelaajan nimi")

        status, raw_status = _metrix_kilpailutila(player)
        place = player.get("Place")
        try:
            place_number = float(place)
        except (TypeError, ValueError):
            place_number = None
        if (
            place_number is not None
            and (not place_number.is_integer() or place_number <= 0)
        ):
            place_number = None
        parsed_place = int(place_number) if place_number is not None else None
        if status == "FINISHED" and parsed_place is None:
            status = "UNKNOWN"

        if status == "FINISHED":
            accepted.append(
                {
                    "user_id": user_id,
                    "name": str(name).strip(),
                    "rank": parsed_place,
                }
            )
        elif status == "DNF":
            row = {
                "user_id": user_id,
                "name": str(name).strip(),
                "status": status,
                "metrix_status": raw_status,
                "sum": player.get("Sum"),
                "place": place,
                "rank": None,
            }
            row["withdrawals"] = [
                {
                    "dnf": str(raw_status),
                    "sum": player.get("Sum"),
                    "place": place,
                    "round_id": None,
                }
            ]
            dnfs.append(row)
        else:
            if (
                status == "UNKNOWN"
                and parsed_place is None
                and player.get("Sum") is None
            ):
                continue
            row = {
                "user_id": user_id,
                "name": str(name).strip(),
                "status": status,
                "metrix_status": raw_status,
                "sum": player.get("Sum"),
                "place": place,
                "rank": None,
            }
            non_scoring.append(row)

    if not accepted and not dnfs and not non_scoring:
        raise ValueError("Yksittäisen kilpailun tulosaineisto on puutteellinen")
    dnf_rank = (
        max(len(accepted) + 1, max(player["rank"] for player in accepted) + 1)
        if accepted
        else None
    )
    for player in dnfs:
        player["rank"] = dnf_rank

    rows.extend(accepted)
    rows.extend(dnfs)
    rows.extend(non_scoring)
    rows.sort(
        key=lambda player: (
            player["rank"] is None,
            player["rank"] or 0,
            player["user_id"],
        )
    )
    return rows


def muodosta_yksittaisen_kilpailun_tulosaineisto(
    event_id,
    metrix_id,
    status,
    competition,
    result_metrix_id=None,
):
    """Muodostaa yksittäiskilpailun sijoitukset ja pelaajatilat Metrix-aineistosta."""
    if not isinstance(competition, dict):
        raise ValueError("Yksittäisen kilpailun tulosaineisto on puutteellinen")
    results = competition.get("Results")
    tour_results = competition.get("TourResults")
    subcompetitions = competition.get("SubCompetitions")
    has_final_results = (
        isinstance(tour_results, list) and bool(tour_results)
    ) or (isinstance(results, list) and bool(results))
    if (
        isinstance(subcompetitions, list)
        and subcompetitions
        and not has_final_results
    ):
        totals, names, withdrawals = laske_yksittaisen_kierrokset(subcompetitions)
        user_ids = sorted(set(names) | set(totals) | set(withdrawals))
        if not user_ids:
            raise ValueError("Yksittäisen kilpailun tulosaineisto on puutteellinen")
        player_statuses = {
            user_id: _koosta_kierrosten_kilpailutila(
                user_id,
                totals,
                withdrawals,
            )
            for user_id in user_ids
        }
        completed_user_ids = [
            user_id
            for user_id in user_ids
            if player_statuses[user_id] == "FINISHED" and user_id in totals
        ]
        completed_ranks = {}
        if completed_user_ids:
            completed_totals = pd.Series(
                {user_id: totals[user_id] for user_id in completed_user_ids}
            )
            completed_ranks = {
                user_id: int(rank)
                for user_id, rank in completed_totals.rank(
                    method="min",
                    ascending=True,
                ).items()
            }
        dnf_rank = len(completed_user_ids) + 1 if completed_user_ids else None
        players = []
        for user_id in user_ids:
            player_status = player_statuses[user_id]
            rank = completed_ranks.get(user_id)
            if player_status == "DNF":
                rank = dnf_rank
            if player_status != "FINISHED" or rank is None:
                details = withdrawals.get(user_id, [])
                last_detail = details[-1] if details else {}
                player = {
                    "user_id": user_id,
                    "name": names.get(user_id, "Tuntematon"),
                    "rank": rank,
                    "status": player_status,
                    "metrix_status": last_detail.get("dnf"),
                    "sum": totals.get(user_id),
                    "place": last_detail.get("place"),
                }
                if details:
                    player["withdrawals"] = details
                players.append(player)
            else:
                players.append(
                    {
                        "user_id": user_id,
                        "name": names.get(user_id, "Tuntematon"),
                        "rank": rank,
                    }
                )
        players.sort(
            key=lambda player: (
                player["rank"] is None,
                player["rank"] or 0,
                player["user_id"],
            )
        )
    elif isinstance(tour_results, list) and tour_results:
        players = _muodosta_suorat_tulossijoitukset(
            tour_results,
            allow_missing_user_id=True,
        )
    elif isinstance(results, list) and results:
        players = _muodosta_suorat_tulossijoitukset(
            results,
            allow_missing_user_id=False,
        )
    else:
        raise ValueError("Yksittäisen kilpailun tulosaineisto on puutteellinen")

    data = _muodosta_tulosaineisto(
        event_id,
        metrix_id,
        status,
        players,
        result_metrix_id=result_metrix_id,
    )
    return validoi_tulosaineisto(data)


def paivita_pro_tour_tulosaineisto(
    kilpailu_id,
    json_data,
    sarjataulukko,
    rekisteri,
    data_dir=None,
    result_json_data=None,
):
    """Päivittää vain valitun kilpailun paikallisen Pro Tour -aineiston."""
    if data_dir is None:
        data_dir = DATA_DIR
    event_id = tunnista_pro_tour_kisa(kilpailu_id, rekisteri)
    if event_id is None:
        return None
    competition_config = rekisteri["competitions"][event_id]
    metrix_id = competition_config["metrix_id"]
    status = competition_config["status"]
    if status == "cancelled":
        return None
    if not isinstance(json_data, dict):
        raise ValueError("Metrix API:n vastaus on puutteellinen")
    result_metrix_id = competition_config.get("result_metrix_id")
    result_data = result_json_data if result_json_data is not None else json_data
    if result_metrix_id is not None and result_json_data is None:
        raise ValueError("Kilpailun erillinen lopputulosten Metrix-vastaus puuttuu")
    if not isinstance(result_data, dict):
        raise ValueError("Metrixin lopputulosten vastaus on puutteellinen")
    competition = result_data.get("Competition")
    if not isinstance(competition, dict):
        raise ValueError("Metrixin lopputulosten vastaus ei sisällä Competition-dataa")
    if result_metrix_id is not None:
        try:
            response_metrix_id = int(competition.get("ID"))
        except (TypeError, ValueError):
            raise ValueError("Lopputulosten vastauksen Metrix ID on virheellinen")
        if response_metrix_id != result_metrix_id:
            raise ValueError("Lopputulosten vastaus ei vastaa rekisterin Metrix ID:tä")

    if competition_config["type"] == "series":
        data = muodosta_sarjakilpailun_tulosaineisto(
            event_id,
            metrix_id,
            status,
            sarjataulukko,
        )
    else:
        data = muodosta_yksittaisen_kilpailun_tulosaineisto(
            event_id,
            metrix_id,
            status,
            competition,
            result_metrix_id=result_metrix_id,
        )
    tallenna_tulosaineisto(data, data_dir=data_dir)
    return event_id


PRO_TOUR_EVENT_IDS = [
    "Q1",
    "Q2",
    "Q3",
    "Q4",
    "VUOSIKOKOUS",
    "SJOGREN",
    "MEIKKU",
]
PRO_TOUR_EVENT_LABELS = {
    "Q1": "Q1",
    "Q2": "Q2",
    "Q3": "Q3",
    "Q4": "Q4",
    "VUOSIKOKOUS": "VUOSIKOKOUS",
    "SJOGREN": "SJÖGREN",
    "MEIKKU": "MEIKKU",
}


def laske_pro_tour_sarjataulukko(
    rekisteri,
    pistekonfiguraatio,
    data_dir=DATA_DIR,
):
    """Laskee ajantasaisen sarjataulukon paikallisista JSON-tiedostoista."""
    expected_events = set(PRO_TOUR_EVENT_IDS)
    if set(rekisteri["competitions"]) != expected_events:
        raise ValueError("Kilpailurekisterissä ei ole kaikkia seitsemää osakilpailua")

    player_names = {}
    event_points = {event_id: {} for event_id in PRO_TOUR_EVENT_IDS}
    event_states = {event_id: {} for event_id in PRO_TOUR_EVENT_IDS}
    warnings = []

    for event_id in PRO_TOUR_EVENT_IDS:
        competition = rekisteri["competitions"][event_id]
        registry_status = competition["status"]
        event_states[event_id] = {
            "status": registry_status,
            "players": {},
        }

        if registry_status in {"upcoming", "cancelled"}:
            continue

        file_path = Path(data_dir) / f"{event_id}.json"
        if not file_path.exists():
            event_states[event_id]["status"] = "missing"
            warnings.append(
                f"{PRO_TOUR_EVENT_LABELS[event_id]}: tulosaineisto puuttuu"
            )
            continue

        try:
            stored = lue_tulosaineisto(file_path)
        except (ValueError, OSError) as exc:
            event_states[event_id]["status"] = "invalid"
            warnings.append(
                f"{PRO_TOUR_EVENT_LABELS[event_id]}: virheellinen tai puutteellinen "
                f"tulosaineisto ({exc})"
            )
            continue

        if (
            stored["season"] != 2027
            or stored["event_id"] != event_id
            or stored["metrix_id"] != competition["metrix_id"]
            or stored.get("result_metrix_id")
            != competition.get("result_metrix_id")
        ):
            event_states[event_id]["status"] = "conflict"
            warnings.append(
                f"{PRO_TOUR_EVENT_LABELS[event_id]}: tulosaineisto ei vastaa "
                "kilpailurekisterin kilpailua"
            )
            continue

        stored_status = stored["status"]
        if registry_status != stored_status:
            event_states[event_id]["status"] = "conflict"
            warnings.append(
                f"{PRO_TOUR_EVENT_LABELS[event_id]}: rekisteritila "
                f"{registry_status}, tallennettu tila {stored_status}"
            )
            continue

        event_states[event_id]["status"] = stored_status
        has_accepted_finish = False
        players_with_scoring_status = []
        for player in stored["players"]:
            user_id = player["user_id"]
            name = player["name"]
            if user_id not in player_names:
                player_names[user_id] = name
            player_status = player.get("status")
            if player_status is None:
                player_status = (
                    "DNF"
                    if player["rank"] is None and player.get("withdrawals")
                    else "FINISHED"
                )
            event_states[event_id]["players"][user_id] = player_status
            if player_status == "UNKNOWN":
                warnings.append(
                    f"{PRO_TOUR_EVENT_LABELS[event_id]}: pelaajan {user_id} "
                    "kilpailutila on tuntematon; pisteitä ei laskettu"
                )
            if player_status == "FINISHED" and player["rank"] is not None:
                has_accepted_finish = True
            if player_status not in {"FINISHED", "DNF"}:
                continue
            players_with_scoring_status.append(player)
        if not has_accepted_finish:
            event_states[event_id]["result_note"] = "no-accepted-finish"
            warnings.append(
                f"{PRO_TOUR_EVENT_LABELS[event_id]}: ei hyväksyttyjä "
                "loppusuorituksia; sijoituspisteitä ei vahvistettu"
            )
            continue
        for player in players_with_scoring_status:
            points = laske_pro_tour_pisteet(
                player["rank"],
                pistekonfiguraatio,
            )
            if points is not None:
                event_points[event_id][player["user_id"]] = points

    player_rows = []
    for user_id, name in player_names.items():
        row = {
            "UserID": user_id,
            "PELAAJA": name,
        }
        official_points = 0
        live_points = 0

        for event_id in PRO_TOUR_EVENT_IDS:
            state = event_states[event_id]["status"]
            points = event_points[event_id].get(user_id)

            if state == "completed" and points is not None:
                row[event_id] = points
                official_points += points
                live_points += points
            elif state == "ongoing" and points is not None:
                row[event_id] = points
                live_points += points
            elif state == "upcoming":
                row[event_id] = None
            else:
                row[event_id] = None

        row["VIR"] = official_points
        row["YHT"] = live_points
        player_rows.append(row)

    standings = pd.DataFrame(player_rows)
    if standings.empty:
        standings = pd.DataFrame(
            columns=["UserID", "PELAAJA"] + PRO_TOUR_EVENT_IDS + ["VIR", "YHT"]
        )
        standings["Sarjasijoitus"] = pd.Series(dtype=int)
        return standings, event_states, warnings

    standings["Sarjasijoitus"] = (
        standings["YHT"].rank(method="min", ascending=False).astype(int)
    )
    standings = standings.sort_values(
        by=["YHT", "PELAAJA"],
        ascending=[False, True],
        kind="stable",
    ).reset_index(drop=True)
    return standings, event_states, warnings


def pro_tour_teoreettinen_maksimi(event_states):
    """Laskee 1000 pisteen enimmäisosuuden kaikille ei-peruutetuille kilpailuille."""
    active_events = sum(
        event_states[event_id]["status"] != "cancelled"
        for event_id in PRO_TOUR_EVENT_IDS
    )
    return active_events * 1000


def _pro_tour_event_header(event_id, event_states):
    label = PRO_TOUR_EVENT_LABELS[event_id]
    status = event_states[event_id]["status"]
    if status == "ongoing":
        return label + "*"
    if status == "upcoming":
        return label + " (TULEVA)"
    if status == "cancelled":
        return label + " (PERUUTETTU)"
    if status == "missing":
        return label + " (PUUTTUU)"
    if status in {"invalid", "conflict"}:
        return label + " (RISTIRIITA)"
    return label


def _pro_tour_player_status(event_id, user_id, event_states):
    return event_states[event_id].get("players", {}).get(user_id)


def _pro_tour_terminal_cell(row, event_id, event_states):
    state = event_states[event_id]["status"]
    if state == "cancelled":
        return ""
    if state == "upcoming":
        return "TULEVA"
    if state == "missing":
        return "PUUTTUU"
    if state in {"invalid", "conflict"}:
        return "RISTIRIITA"

    player_status = _pro_tour_player_status(
        event_id,
        str(row["UserID"]),
        event_states,
    )
    if player_status == "DNS":
        return "DNS"
    if player_status == "DSQ":
        return "DSQ"
    if player_status == "UNKNOWN":
        return "TARKISTA"

    points = row[event_id]
    if pd.notna(points):
        text = str(int(points))
        if player_status == "DNF":
            text += " DNF"
        if state == "ongoing":
            text += "*"
        return text
    if player_status == "DNF":
        return "DNF"
    return "-"


def _pro_tour_excel_cell(row, event_id, event_states):
    state = event_states[event_id]["status"]
    if state == "cancelled":
        return None
    if state == "upcoming":
        return "TULEVA"
    if state == "missing":
        return "PUUTTUU"
    if state in {"invalid", "conflict"}:
        return "RISTIRIITA"

    player_status = _pro_tour_player_status(
        event_id,
        str(row["UserID"]),
        event_states,
    )
    if player_status in {"DNS", "DSQ"}:
        return player_status
    if player_status == "UNKNOWN":
        return "TARKISTA"

    points = row[event_id]
    if pd.notna(points):
        if player_status == "DNF":
            return f"{int(points)} DNF" + ("*" if state == "ongoing" else "")
        return int(points)
    if player_status == "DNF":
        return "DNF"
    return "-"


def tulosta_pro_tour_sarjataulukko(standings, event_states, warnings):
    """Tulostaa Pro Tour -sarjataulukon terminaaliin."""
    headers = (
        ["SIJA", "PELAAJA"]
        + [
            _pro_tour_event_header(event_id, event_states)
            for event_id in PRO_TOUR_EVENT_IDS
        ]
        + ["VIR.", "YHT."]
    )
    widths = [5, 20] + [max(10, len(header)) for header in headers[2:-2]] + [7, 7]
    table_width = sum(widths) + len(widths) - 1
    print("\n" + "=" * table_width)
    print(" PRO TOUR 2027")
    print("=" * table_width)
    rendered_headers = [f"{headers[0]:>{widths[0]}}", f"{headers[1]:>{widths[1]}}"]
    for event_id, header in zip(PRO_TOUR_EVENT_IDS, headers[2:-2]):
        width = widths[len(rendered_headers)]
        rendered_headers.append(
            _ansi_color(f"{header:>{width}}", event_states[event_id]["status"])
        )
    rendered_headers.extend(
        f"{header:>{width}}"
        for header, width in zip(headers[-2:], widths[-2:])
    )
    print(" ".join(rendered_headers))
    print("-" * table_width)

    if standings.empty:
        print("  Ei paikallisia tulosaineistoja.")
    else:
        for _, row in standings.iterrows():
            values = [
                str(int(row["Sarjasijoitus"])),
                str(row["PELAAJA"])[:20],
            ]
            rendered = [
                f"{values[0]:>{widths[0]}}",
                f"{values[1]:>{widths[1]}}",
            ]
            for event_id, width in zip(PRO_TOUR_EVENT_IDS, widths[2:-2]):
                value = _pro_tour_terminal_cell(row, event_id, event_states)
                rendered.append(
                    _ansi_color(f"{value:>{width}}", event_states[event_id]["status"])
                )
            rendered.extend(
                f"{value:>{width}}"
                for value, width in zip(
                    [str(int(row["VIR"])), str(int(row["YHT"]))],
                    widths[-2:],
                )
            )
            print(" ".join(rendered))

    print(f"Teoreettinen enimmäispistemäärä: {pro_tour_teoreettinen_maksimi(event_states)}")
    print(
        "* = epävirallinen; DNF = keskeytti; DNS = ei aloittanut; "
        "DSQ = hylätty; - = ei osallistunut."
    )
    for warning in warnings:
        print(f"VAROITUS: {warning}")
    print("-" * table_width)


def lisaa_pro_tour_excel(writer, standings, event_states, warnings):
    """Lisää saman Pro Tour -aineiston nykyisen Excel-tiedoston välilehteen."""
    event_headers = {
        event_id: _pro_tour_event_header(event_id, event_states)
        for event_id in PRO_TOUR_EVENT_IDS
    }
    excel_columns = (
        ["SIJA", "PELAAJA"]
        + [event_headers[event_id] for event_id in PRO_TOUR_EVENT_IDS]
        + ["VIR.", "YHT."]
    )
    excel_rows = []
    for _, row in standings.iterrows():
        excel_row = {
            "SIJA": int(row["Sarjasijoitus"]) if pd.notna(row["Sarjasijoitus"]) else None,
            "PELAAJA": row["PELAAJA"],
        }
        for event_id in PRO_TOUR_EVENT_IDS:
            excel_row[event_headers[event_id]] = _pro_tour_excel_cell(
                row,
                event_id,
                event_states,
            )
        excel_row["VIR."] = int(row["VIR"])
        excel_row["YHT."] = int(row["YHT"])
        excel_rows.append(excel_row)

    report = pd.DataFrame(excel_rows)
    if report.empty:
        report = pd.DataFrame(columns=excel_columns)
    else:
        report = report.reindex(columns=excel_columns)
    report.to_excel(writer, sheet_name="Pro_Tour", index=False)

    worksheet = writer.book["Pro_Tour"]
    from openpyxl.styles import Font, PatternFill

    for event_index, event_id in enumerate(PRO_TOUR_EVENT_IDS, start=3):
        status = event_states[event_id]["status"]
        style = PRO_TOUR_EXCEL_STYLES.get(status)
        if style is not None:
            background, foreground = style
            header_cell = worksheet.cell(row=1, column=event_index)
            header_cell.fill = PatternFill(
                fill_type="solid",
                fgColor=background,
            )
            header_cell.font = Font(
                name=header_cell.font.name,
                size=header_cell.font.size,
                bold=True,
                color=foreground,
            )

    for row_index, (_, row) in enumerate(standings.iterrows(), start=2):
        for event_index, event_id in enumerate(PRO_TOUR_EVENT_IDS, start=3):
            status = event_states[event_id]["status"]
            style = PRO_TOUR_EXCEL_STYLES.get(status)
            if style is not None:
                background, foreground = style
                cell = worksheet.cell(row=row_index, column=event_index)
                cell.fill = PatternFill(
                    fill_type="solid",
                    fgColor=background,
                )
                cell.font = Font(
                    name=cell.font.name,
                    size=cell.font.size,
                    bold=bool(status == "ongoing"),
                    color=foreground,
                )

    if warnings:
        warning_row = worksheet.max_row + 2
        worksheet.cell(row=warning_row, column=1, value="VAROITUKSET")
        for warning in warnings:
            warning_row += 1
            worksheet.cell(row=warning_row, column=1, value=warning)
    maximum_row = worksheet.max_row + 2
    worksheet.cell(row=maximum_row, column=1, value="TEOREETTINEN MAKSIMI")
    worksheet.cell(
        row=maximum_row,
        column=2,
        value=pro_tour_teoreettinen_maksimi(event_states),
    )


def nayta_logo():
    """Tulostaa FGSMH-logon ja laskentasäännöt."""
    os.system('cls' if os.name == 'nt' else 'clear')
    print(r"""
     /$$$$$$$$  /$$$$$$   /$$$$$$  /$$      /$$ /$$   /$$
    | $$_____/ /$$__  $$ /$$__  $$| $$$    /$$$| $$  | $$
    | $$      | $$  \__/| $$  \__/| $$$$  /$$$$| $$  | $$
    | $$$$$   | $$ /$$$$|  $$$$$$ | $$ $$/$$ $$| $$$$$$$$
    | $$__/   | $$|_  $$ \____  $$| $$  $$$| $$| $$__  $$
    | $$      | $$  \ $$ /$$  \ $$| $$\  $ | $$| $$  | $$
    | $$      |  $$$$$$/|  $$$$$$/| $$ \/  | $$| $$  | $$
    |__/       \______/  \______/ |__/     |__/|__/  |__/
    """)
    print("=" * 75)
    print("     M E T R I X   P I S T E L A S K U R I   (v1.0.0)")
    print("=" * 75)
    print("     Vuosi 2027: viikkopisteet 1–100, 8 parasta + osallistumiset.")
    print("     Pro Tour: yhtenäinen D-pisteasteikko, kaikki seitsemän kisaa.")
    print("-" * 75)

def hae_metrix_data(kilpailu_id):
    """Hakee datan Metrixin rajapinnasta."""
    url = f"https://discgolfmetrix.com/api.php?content=result&id={kilpailu_id}"
    try:
        print(f"🌐 Haetaan kisan {kilpailu_id} tiedot...")
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"❌ Virhe rajapintahassa: {e}")
        return None

def laske_yksittaisen_kierrokset(subcompetitions):
    """Laskee hyväksytyt kierrokset ja säilyttää kaikki poikkeavat tilat."""
    if not isinstance(subcompetitions, list):
        return {}, {}, {}

    totals = {}
    names = {}
    withdrawals = {}
    round_presence = []
    round_ids = []
    for subcompetition in subcompetitions:
        if not isinstance(subcompetition, dict):
            subcompetition = {}
        sub_results = subcompetition.get("Results")
        if not isinstance(sub_results, list):
            sub_results = []
        round_id = subcompetition.get("ID")
        round_ids.append(round_id)
        present_user_ids = set()
        for player in sub_results:
            if not isinstance(player, dict):
                continue
            user_id = player.get("UserID")
            if user_id is None or isinstance(user_id, bool):
                continue
            user_id = str(user_id).strip()
            if not user_id or user_id == "0":
                continue
            present_user_ids.add(user_id)

            name = player.get("Name") or player.get("Nimi")
            if name:
                names.setdefault(user_id, str(name).strip())

            status, raw_status = _metrix_kilpailutila(player)
            if status != "FINISHED":
                withdrawals.setdefault(user_id, []).append(
                    {
                        "status": status,
                        "dnf": None if raw_status is None else str(raw_status),
                        "sum": player.get("Sum"),
                        "place": player.get("Place"),
                        "round_id": round_id,
                    }
                )
                continue

            try:
                score = float(player["Sum"])
            except (TypeError, ValueError):
                withdrawals.setdefault(user_id, []).append(
                    {
                        "status": "UNKNOWN",
                        "dnf": raw_status,
                        "sum": player.get("Sum"),
                        "place": player.get("Place"),
                        "round_id": round_id,
                    }
                )
                continue
            totals[user_id] = totals.get(user_id, 0.0) + score

        round_presence.append(present_user_ids)

    all_user_ids = set(names) | set(totals) | set(withdrawals)
    for user_id in all_user_ids:
        for index, present_user_ids in enumerate(round_presence):
            if user_id not in present_user_ids:
                withdrawals.setdefault(user_id, []).append(
                    {
                        "status": "UNKNOWN",
                        "dnf": None,
                        "sum": None,
                        "place": None,
                        "round_id": round_ids[index],
                        "missing_result": True,
                    }
                )
    return totals, names, withdrawals


def muotoile_viikkokisan_alikierrostulokset(subcompetitions):
    """Muodostaa viikkokisan yksittäiset pelaajatilat alikierrosaineistosta."""
    if not isinstance(subcompetitions, list) or not subcompetitions:
        return {}

    totals, names, withdrawals = laske_yksittaisen_kierrokset(subcompetitions)
    user_ids = sorted(set(names) | set(totals) | set(withdrawals))
    players = {}
    for user_id in user_ids:
        status = _koosta_kierrosten_kilpailutila(
            user_id,
            totals,
            withdrawals,
        )
        details = withdrawals.get(user_id, [])
        last_detail = details[-1] if details else {}
        players[user_id] = {
            "name": names.get(user_id, "Tuntematon"),
            "status": status,
            "sum": totals.get(user_id),
            "metrix_status": last_detail.get("dnf"),
            "withdrawals": details,
        }
    return players


def _poimi_viikkokisan_yksittaiset_pelaajat(competition):
    """Palauttaa osakisan pelaajat suorista tai kaikista alikierrostuloksista."""
    if not isinstance(competition, dict):
        return {}

    direct_results = competition.get("Results")
    if isinstance(direct_results, list) and direct_results:
        players = {}
        for individual in direct_results:
            if not isinstance(individual, dict):
                continue
            raw_uid = individual.get("UserID")
            if raw_uid is None or isinstance(raw_uid, bool):
                continue
            uid = str(raw_uid).strip()
            if not uid or uid == "0":
                continue
            status, metrix_status = _metrix_kilpailutila(individual)
            score = individual.get("Sum")
            if status == "FINISHED":
                try:
                    float(score)
                except (TypeError, ValueError):
                    status = "UNKNOWN"
            players[uid] = {
                "name": individual.get("Name") or individual.get("Nimi") or "Tuntematon",
                "status": status,
                "sum": score,
                "metrix_status": metrix_status,
                "withdrawals": [],
            }
        return players

    subcompetitions = competition.get("SubCompetitions")
    if isinstance(subcompetitions, list) and subcompetitions:
        return muotoile_viikkokisan_alikierrostulokset(subcompetitions)

    tour_results = competition.get("TourResults")
    if isinstance(tour_results, list) and tour_results:
        players = {}
        for individual in tour_results:
            if not isinstance(individual, dict):
                continue
            raw_uid = individual.get("UserID")
            if raw_uid is None or isinstance(raw_uid, bool):
                continue
            uid = str(raw_uid).strip()
            if not uid or uid == "0":
                continue

            status = "UNKNOWN"
            metrix_status = individual.get("DNF")
            place = individual.get("Place")
            try:
                place_number = float(place)
            except (TypeError, ValueError):
                place_number = None
            valid_place = (
                place_number is not None
                and place_number.is_integer()
                and place_number > 0
            )
            total = individual.get("Total")
            try:
                valid_total = (
                    float(total) is not None
                    and not isinstance(total, bool)
                )
            except (TypeError, ValueError):
                valid_total = False
            if valid_place and valid_total:
                status = "FINISHED"
            if "DNF" in individual:
                status, metrix_status = _metrix_kilpailutila(individual)

            players[uid] = {
                "name": individual.get("Name") or individual.get("Nimi") or "Tuntematon",
                "status": status,
                "sum": total,
                "metrix_status": metrix_status,
                "withdrawals": [],
            }
        if players:
            return players

    return {}


def parsi_yksittainen_kisa(comp):
    """Parsii yksittäisen kisan datan sarjamuotoon sopivaksi."""
    kisan_nimi = html.unescape(comp.get("Name", "Yksittäinen kisa"))
    results = comp.get("Results", [])
    subcompetitions = comp.get("SubCompetitions", [])
    if isinstance(subcompetitions, list) and subcompetitions:
        aggregate, names, withdrawals = laske_yksittaisen_kierrokset(subcompetitions)
        rows = []
        for user_id in sorted(set(names) | set(aggregate) | set(withdrawals)):
            status = _koosta_kierrosten_kilpailutila(
                user_id,
                aggregate,
                withdrawals,
            )
            rows.append(
                {
                    "UserID": user_id,
                    "Nimi": names.get(user_id, "Tuntematon"),
                    "Maa": "FI",
                    kisan_nimi: aggregate.get(user_id, pd.NA),
                    f"Tila: {kisan_nimi}": status,
                }
            )
        print("🎯 Tunnistettu: Yksittäinen kilpailu useista alikisoista")
        return pd.DataFrame(rows), [kisan_nimi], kisan_nimi

    event_names = [kisan_nimi]
    rows = []
    for player in results:
        if not isinstance(player, dict):
            continue
        raw_user_id = player.get("UserID")
        if raw_user_id is None or isinstance(raw_user_id, bool):
            continue
        u_id = str(raw_user_id).strip()
        if not u_id or u_id == "0":
            continue
        status, _ = _metrix_kilpailutila(player)
        score = player.get("Sum")
        if status == "FINISHED":
            try:
                float(score)
            except (TypeError, ValueError):
                status = "UNKNOWN"
        row = {
            "UserID": u_id,
            "Nimi": player.get("Name") or player.get("Nimi") or "Tuntematon",
            "Maa": player.get("CountryCode", "FI"),
            kisan_nimi: score,
            f"Tila: {kisan_nimi}": status,
        }
        rows.append(row)
    return pd.DataFrame(rows), event_names, kisan_nimi


def _viikon_numero(event_name):
    """Palauttaa tapahtuman ensimmäisestä viikkonumerosta perustuvan järjestysavaimen."""
    if not isinstance(event_name, str):
        return None
    match = re.match(r"^\s*(\d+)\s*\.", event_name)
    if match is None:
        return None
    number = int(match.group(1))
    return number if number > 0 else None


def _kohdista_sarjan_tapahtumat(comp, excluded_event_ids=()):
    """Kohdistaa sarjan tapahtumat EventResults-järjestykseen ilman tapahtumalistan indeksioletusta."""
    events = comp.get("Events")
    tours = comp.get("TourResults")
    if not isinstance(events, list):
        raise ValueError("Metrixin Events-kenttä on virheellinen")
    if not isinstance(tours, list):
        raise ValueError("Metrixin TourResults-kenttä on virheellinen")

    excluded = {str(event_id) for event_id in excluded_event_ids}
    mapped = []
    for original_index, event in enumerate(events):
        if not isinstance(event, dict):
            raise ValueError("Metrixin sarjatapahtuman tiedot ovat virheelliset")
        event_name = event.get("Name")
        if not isinstance(event_name, str):
            raise ValueError("Metrixin sarjatapahtuman nimi on virheellinen")
        raw_event_id = event.get("ID")
        if raw_event_id is not None and str(raw_event_id) in excluded:
            continue

        week_number = _viikon_numero(event_name)
        aggregate_index = week_number - 1 if week_number is not None else original_index
        mapped.append(
            {
                "event_id": raw_event_id,
                "name": html.unescape(event_name),
                "week_number": week_number,
                "aggregate_index": aggregate_index,
                "original_index": original_index,
            }
        )

    mapped.sort(
        key=lambda event: (
            event["week_number"] is None,
            event["week_number"] or event["original_index"],
            event["original_index"],
        )
    )
    return mapped


def hae_sarjan_yksittaiset_tulokset(
    json_data,
    excluded_event_ids=(),
    fetcher=None,
):
    """Hakee pelattujen sarjan osakilpailujen henkilökohtaiset tulokset."""
    if fetcher is None:
        fetcher = hae_metrix_data
    if not isinstance(json_data, dict):
        raise ValueError("Metrix API:n vastaus on virheellinen")
    comp = json_data.get("Competition")
    if not isinstance(comp, dict):
        raise ValueError("Metrix API:n vastaus ei sisällä kelvollista Competition-dataa")

    tours = comp.get("TourResults")
    if not isinstance(tours, list):
        raise ValueError("Metrixin TourResults-kenttä on virheellinen")
    mapped_events = _kohdista_sarjan_tapahtumat(comp, excluded_event_ids)
    individual_competitions = {}

    for event in mapped_events:
        event_id = event["event_id"]
        aggregate_index = event["aggregate_index"]
        if event_id is None:
            continue

        played = False
        for player in tours:
            if not isinstance(player, dict):
                continue
            results = player.get("EventResults")
            if not isinstance(results, list) or aggregate_index >= len(results):
                continue
            aggregate_value = results[aggregate_index]
            if aggregate_value is not None:
                played = True
                break
        if not played:
            continue

        try:
            event_id_int = int(event_id)
        except (TypeError, ValueError):
            continue

        response = fetcher(str(event_id_int))
        if not isinstance(response, dict):
            raise ValueError(
                f"Osakilpailun {event_id_int} API-haku epäonnistui"
            )
        competition = response.get("Competition")
        if not isinstance(competition, dict):
            raise ValueError(
                f"Osakilpailun {event_id_int} API-vastaus ei sisällä Competition-dataa"
            )
        if (
            "Results" not in competition
            and "SubCompetitions" not in competition
            and "TourResults" in competition
        ):
            # Compatibility for mocked/incorrect aggregate-only responses:
            # they cannot provide individual player statuses, so do not merge them.
            continue
        try:
            response_id = int(competition.get("ID"))
        except (TypeError, ValueError):
            raise ValueError(
                f"Osakilpailun {event_id_int} vastauksen Metrix ID on puutteellinen"
            )
        if response_id != event_id_int:
            raise ValueError(
                f"Osakilpailun {event_id_int} API-vastaus vastasi Metrix ID:tä "
                f"{response_id}"
            )
        individual_competitions[str(event_id_int)] = competition

    return individual_competitions


def parsi_perustulokset(
    json_data,
    excluded_event_ids=(),
    individual_competitions=None,
    return_warnings=False,
):
    """Tunnistaa kisan tyypin ja parsii datan."""
    if not isinstance(json_data, dict):
        raise ValueError("Metrix API:n vastaus on virheellinen")
    comp = json_data.get('Competition')
    if not isinstance(comp, dict):
        raise ValueError("Metrix API:n vastaus ei sisällä kelvollista Competition-objektia")
    
    # Jos löytyy TourResults, kyseessä on sarja
    if 'TourResults' in comp:
        print("📊 Tunnistettu: Sarjakilpailu / Liiga")
        mapped_events = _kohdista_sarjan_tapahtumat(comp, excluded_event_ids)
        event_names = [event["name"] for event in mapped_events]
        tour_results = comp.get('TourResults', [])
        if not isinstance(tour_results, list):
            raise ValueError("Metrixin TourResults-kenttä on virheellinen")

        warnings = []
        rows = []
        for player in tour_results:
            if not isinstance(player, dict):
                raise ValueError("Metrixin sarjatuloksen pelaajarivi on virheellinen")
            raw_user_id = player.get('UserID')
            if raw_user_id is None or isinstance(raw_user_id, bool):
                continue
            user_id = str(raw_user_id).strip()
            if not user_id or user_id == "0":
                continue
            row = {
                'UserID': user_id,
                'Nimi': player.get('Name') or player.get('Nimi') or 'Tuntematon',
                'Maa': player.get('CountryCode') or 'FI'
            }
            results = player.get('EventResults')
            if not isinstance(results, list):
                raise ValueError(
                    f"Metrixin EventResults puuttuu pelaajalta {user_id}"
                )
            for event in mapped_events:
                index = event["aggregate_index"]
                row[event["name"]] = results[index] if index < len(results) else None
                if individual_competitions:
                    aggregate_value = results[index] if index < len(results) else None
                    if aggregate_value is not None:
                        status_column = f"Tila: {event['name']}"
                        row[status_column] = "UNKNOWN"
                    else:
                        status_column = f"Tila: {event['name']}"
                        row[status_column] = "NON_PARTICIPATION"
            rows.append(row)

        if individual_competitions:
            individual_by_event = {}
            for event in mapped_events:
                event_id = event["event_id"]
                if event_id is None:
                    continue
                individual_competition = individual_competitions.get(str(event_id))
                if individual_competition is None:
                    continue
                individual_by_event[event["name"]] = (
                    _poimi_viikkokisan_yksittaiset_pelaajat(
                        individual_competition
                    )
                )

            rows_by_user_id = {str(row["UserID"]): row for row in rows}
            aggregate_user_ids = set(rows_by_user_id)
            individual_user_ids = set()
            for event in mapped_events:
                event_name = event["name"]
                by_user_id = individual_by_event.get(event_name)
                if by_user_id is None:
                    continue
                individual_user_ids.update(by_user_id)
                for uid, individual in by_user_id.items():
                    status = individual["status"]
                    score = individual["sum"]
                    if uid not in rows_by_user_id:
                        aggregate_player = next(
                            (
                                player for player in tour_results
                                if str(player.get("UserID")) == uid
                            ),
                            None,
                        )
                        row = {
                            "UserID": uid,
                            "Nimi": (
                                individual["name"]
                                or (aggregate_player or {}).get("Name")
                                or "Tuntematon"
                            ),
                            "Maa": "FI",
                        }
                        for mapped_event in mapped_events:
                            row[mapped_event["name"]] = None
                            row[f"Tila: {mapped_event['name']}"] = (
                                "NON_PARTICIPATION"
                            )
                        rows_by_user_id[uid] = row
                        rows.append(row)
                    row = rows_by_user_id[uid]
                    row[event_name] = score
                    row[f"Tila: {event_name}"] = status

                    aggregate_value = None
                    aggregate_player = next(
                        (
                            player for player in tour_results
                            if str(player.get("UserID")) == uid
                        ),
                        None,
                    )
                    if aggregate_player:
                        aggregate_results = aggregate_player.get("EventResults")
                        index = event["aggregate_index"]
                        if isinstance(aggregate_results, list) and index < len(aggregate_results):
                            aggregate_value = aggregate_results[index]
                    if aggregate_value is not None and status in {
                        "FINISHED",
                        "DNF",
                        "DNS",
                        "DSQ",
                        "UNKNOWN",
                    }:
                        try:
                            mismatch = float(aggregate_value) != float(score)
                        except (TypeError, ValueError):
                            mismatch = True
                        if mismatch:
                            warnings.append(
                                f"{event_name}: UserID {uid} yksittäistulos "
                                f"{score} eroaa kvartaalin arvosta {aggregate_value}"
                            )
                    elif aggregate_value is None and status == "FINISHED":
                        warnings.append(
                            f"{event_name}: UserID {uid} yksittäistulos "
                            f"{score} puuttuu kvartaalin aggregaatista"
                        )

                for uid in set(rows_by_user_id) & aggregate_user_ids:
                    if uid not in by_user_id:
                        aggregate_player = next(
                            (
                                player for player in tour_results
                                if str(player.get("UserID")) == uid
                            ),
                            None,
                        )
                        aggregate_results = (
                            aggregate_player.get("EventResults")
                            if aggregate_player else None
                        )
                        index = event["aggregate_index"]
                        aggregate_value = (
                            aggregate_results[index]
                            if isinstance(aggregate_results, list)
                            and index < len(aggregate_results)
                            else None
                        )
                        if aggregate_value is not None:
                            rows_by_user_id[uid][f"Tila: {event_name}"] = "UNKNOWN"
                            warnings.append(
                                f"{event_name}: UserID {uid} esiintyy vain "
                                "kvartaalin aggregaatissa"
                            )

            aggregate_only = aggregate_user_ids - individual_user_ids
            for uid in aggregate_only:
                warnings.append(
                    f"UserID {uid} esiintyy vain kvartaalin aggregaatissa"
                )

        dataframe = pd.DataFrame(rows)
        if return_warnings:
            return dataframe, event_names, html.unescape(comp.get('Name', 'Kisa')), warnings
        return dataframe, event_names, html.unescape(comp.get('Name', 'Kisa'))
    
    # Muuten käsitellään yksittäisenä kisana
    else:
        print("🎯 Tunnistettu: Yksittäinen kilpailu")
        return parsi_yksittainen_kisa(comp)

WEEKLY_RULE_2026_101_1 = "2026-101-1"
WEEKLY_RULE_2027_1_100 = "2027-1-100"
WEEKLY_RULE_LEGACY_N_RANK = "legacy-n-rank"


def _laske_tapahtuman_pisteet(df, event, rule_version):
    """Laskee yhden tapahtuman sijoitus- ja osallistumispisteet valitulla sääntöversiolla."""
    if rule_version not in {
        WEEKLY_RULE_LEGACY_N_RANK,
        WEEKLY_RULE_2026_101_1,
        WEEKLY_RULE_2027_1_100,
    }:
        raise ValueError(f"Tuntematon viikkokisan sääntöversio: {rule_version}")
    scores = pd.to_numeric(df[event], errors="coerce")
    status_column = f"Tila: {event}"
    if status_column in df.columns:
        statuses = df[status_column].fillna("UNKNOWN").astype(str).str.upper()
        unknown = ~statuses.isin(
            {"FINISHED", "DNF", "DNS", "DSQ", "NON_PARTICIPATION"}
        )
        if unknown.any():
            raise ValueError(
                f"{event}: tuntematon pelaajatila "
                f"{statuses[unknown].iloc[0]}"
            )
        if ((statuses == "FINISHED") & scores.isna()).any():
            raise ValueError(
                f"{event}: hyväksytyltä suoritukselta puuttuu tulos"
            )
        accepted = (statuses == "FINISHED") & scores.notna()
        dnf = statuses == "DNF"
    else:
        accepted = scores.notna()
        dnf = pd.Series(False, index=df.index)

    participant_count = int((accepted | dnf).sum())
    rank_points = pd.Series(0.0, index=df.index)
    if participant_count == 0 or not accepted.any():
        return rank_points, (accepted | dnf).astype(int)

    ranks = scores[accepted].rank(method="min", ascending=True)
    if rule_version == WEEKLY_RULE_LEGACY_N_RANK:
        rank_points.loc[accepted] = ranks.map(
            lambda rank: participant_count - rank
        )
    elif rule_version == WEEKLY_RULE_2026_101_1:
        rank_points.loc[accepted] = ranks.map(
            lambda rank: round(
                (100 * (participant_count - rank + 1) / participant_count) + 1
            )
        )
    else:
        rank_points.loc[accepted] = ranks.map(
            lambda rank: (
                100
                if participant_count == 1
                else round(
                    1 + 99 * (participant_count - rank) / (participant_count - 1)
                )
            )
        )
    if dnf.any():
        dnf_rank = int(accepted.sum()) + 1
        if rule_version == WEEKLY_RULE_LEGACY_N_RANK:
            dnf_points = participant_count - dnf_rank
        elif rule_version == WEEKLY_RULE_2026_101_1:
            dnf_points = round(
                (
                    100
                    * (participant_count - dnf_rank + 1)
                    / participant_count
                )
                + 1
            )
        else:
            dnf_points = (
                100
                if participant_count == 1
                else round(
                    1
                    + 99
                    * (participant_count - dnf_rank)
                    / (participant_count - 1)
                )
            )
        rank_points.loc[dnf] = dnf_points
    return rank_points, (accepted | dnf).astype(int)


def laske_sarjapisteet(df, event_columns, max_events=8):
    """Laskee sijoituspisteet ja osallistumisbonukset."""
    rank_points_df = pd.DataFrame(index=df.index)
    participation_count = pd.Series(0, index=df.index)
    
    print("🧮 Lasketaan kierroskohtaisia sijoituspisteitä...")
    for event in event_columns:
        event_points, event_participation = _laske_tapahtuman_pisteet(
            df,
            event,
            rule_version=WEEKLY_RULE_LEGACY_N_RANK,
        )
        rank_points_df[event] = event_points
        participation_count += event_participation

    top_8_rank_sum = rank_points_df[event_columns].apply(
        lambda row: row.nlargest(max_events).sum(), axis=1
    )
    
    # Koostetaan tulokset
    results = df[['UserID', 'Nimi']].copy()
    for event in event_columns:
        status_column = f"Tila: {event}"
        if status_column in df.columns:
            results[status_column] = df[status_column]
    
    # Lisätään jokaisen kisan sijoituspisteet omaksi sarakkeekseen
    for event in event_columns:
        results[f"Pisteet: {event}"] = rank_points_df[event]
        
    results['Sijoituspisteet_8_parasta'] = top_8_rank_sum
    results['Osallistumiset_yht'] = participation_count
    results['Kokonaispisteet'] = top_8_rank_sum + participation_count
    results['Sarjasijoitus'] = results['Kokonaispisteet'].rank(method='min', ascending=False).astype(int)
    
    return results.sort_values(by='Kokonaispisteet', ascending=False)

def laske_uudet_pisteet(df, event_columns, max_events=8):
    """Laskee vuoden 2027 1–100-sijoituspisteet kahdeksan parhaan summalla."""
    rank_points_df = pd.DataFrame(index=df.index)
    participation_count = pd.Series(0, index=df.index)

    print("🔢 Lasketaan vuoden 2027 1–100-pistelaskua...")
    for event in event_columns:
        event_points, event_participation = _laske_tapahtuman_pisteet(
            df,
            event,
            rule_version=WEEKLY_RULE_2027_1_100,
        )
        rank_points_df[event] = event_points
        participation_count += event_participation

    top_8_sum = rank_points_df[event_columns].apply(lambda row: row.nlargest(max_events).sum(), axis=1)

    results = df[['UserID', 'Nimi']].copy()
    for event in event_columns:
        status_column = f"Tila: {event}"
        if status_column in df.columns:
            results[status_column] = df[status_column]
    for event in event_columns:
        results[f"UudetPisteet: {event}"] = rank_points_df[event]
    results['Sijoituspisteet_8_parasta'] = top_8_sum
    results['Osallistumiset_yht'] = participation_count
    results['Kokonaispisteet'] = top_8_sum + participation_count
    results['SarjaSijoitus'] = results['Kokonaispisteet'].rank(method='min', ascending=False).astype(int)

    return results.sort_values(by='Kokonaispisteet', ascending=False)


def laske_historialliset_2026_pisteet(df, event_columns, max_events=8):
    """Laskee nimenomaisesti vuoden 2026 101–1-vertailumallin."""
    rank_points_df = pd.DataFrame(index=df.index)
    participation_count = pd.Series(0, index=df.index)
    for event in event_columns:
        event_points, event_participation = _laske_tapahtuman_pisteet(
            df,
            event,
            rule_version=WEEKLY_RULE_2026_101_1,
        )
        rank_points_df[event] = event_points
        participation_count += event_participation
    top_8_sum = rank_points_df[event_columns].apply(
        lambda row: row.nlargest(max_events).sum(),
        axis=1,
    )
    results = df[['UserID', 'Nimi']].copy()
    for event in event_columns:
        status_column = f"Tila: {event}"
        if status_column in df.columns:
            results[status_column] = df[status_column]
        results[f"Pisteet: {event}"] = rank_points_df[event]
    results['Sijoituspisteet_8_parasta'] = top_8_sum
    results['Osallistumiset_yht'] = participation_count
    results['Kokonaispisteet'] = top_8_sum + participation_count
    results['SarjaSijoitus'] = results['Kokonaispisteet'].rank(
        method='min',
        ascending=False,
    ).astype(int)
    return results.sort_values(by='Kokonaispisteet', ascending=False)


def laske_vuoden_2027_pisteet(df, event_columns, max_events=8):
    """Laskee nimenomaisesti vuoden 2027 1–100-sääntöversion."""
    return laske_uudet_pisteet(df, event_columns, max_events=max_events)


def laske_viikkopisteet_sääntöversiolla(
    df,
    event_columns,
    rule_version,
    max_events=8,
):
    """Laskee vertailun eksplisiittisellä viikkokisan sääntöversiolla."""
    if rule_version == WEEKLY_RULE_2026_101_1:
        return laske_historialliset_2026_pisteet(
            df,
            event_columns,
            max_events=max_events,
        )
    if rule_version == WEEKLY_RULE_2027_1_100:
        return laske_vuoden_2027_pisteet(
            df,
            event_columns,
            max_events=max_events,
        )
    raise ValueError(f"Tuntematon viikkokisan sääntöversio: {rule_version}")


def kysy_kilpailutunnus(default_metrix_id=None, input_func=None):
    """Kysyy kilpailutunnuksen; tyhjä vastaus käyttää pysyvää oletusta."""
    if input_func is None:
        input_func = input
    prompt = "Syötä Metrix Competition ID"
    if default_metrix_id is not None:
        prompt += f" [{default_metrix_id}]"
    try:
        value = input_func(f"{prompt}: ").strip()
    except (EOFError, KeyboardInterrupt):
        raise ValueError("Kilpailutunnuksen kysely keskeytettiin")
    if not value:
        if default_metrix_id is None:
            raise ValueError("Metrix ID:tä ei ole asetettu oletuskilpailulle")
        return str(default_metrix_id)
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Metrix Competition ID:n tulee olla positiivinen kokonaisluku") from exc
    if parsed <= 0:
        raise ValueError("Metrix Competition ID:n tulee olla positiivinen kokonaisluku")
    return str(parsed)


def tulosta_paavalikko(rekisteri):
    _, _, default_metrix_id = lue_aktiivinen_oletuskilpailu(rekisteri)
    season = rekisteri["season"]
    default_name = rekisteri["default_competition"]
    print("=" * 49)
    print(" FGSMH METRIX")
    print(f" Kilpailuvuosi: {season}")
    if default_metrix_id is not None:
        print(
            f" Oletuskilpailu: {default_name} "
            f"(Metrix ID: {default_metrix_id})"
        )
    else:
        print(f" Oletuskilpailu: {default_name} (Metrix ID: ei asetettu)")
    print("=" * 49)
    print(" 1. Aseta oletuskilpailu")
    print(" 2. Laske kilpailun tulokset")
    print(" 3. Laske kilpailun tulokset ja päivitä Pro Tour")
    print(" 4. Laske vain Pro Tour paikallisesta aineistosta")
    print(" 5. Kilpailuvuoden hallinta")
    print(" 0. Lopeta")
    print("-" * 49)


def kaynnista_cli(input_func=input, output_func=print):
    """Luuppaa tekstipäävalikon; toimii erillään --protour-only-ajosta."""
    while True:
        try:
            rekisteri = lue_kilpailurekisteri()
        except (ValueError, OSError) as exc:
            output_func(f"⚠️ Kilpailurekisteriä ei voitu lukea: {exc}")
            rekisteri = None

        if rekisteri is not None:
            tulosta_paavalikko(rekisteri)
        else:
            print("=" * 49)
            print(" FGSMH METRIX")
            print(" Kilpailuvuosi: ei saatavilla")
            print("=" * 49)
            print(" 1. Aseta oletuskilpailu")
            print(" 2. Laske kilpailun tulokset")
            print(" 3. Laske kilpailun tulokset ja päivitä Pro Tour")
            print(" 4. Laske vain Pro Tour paikallisesta aineistosta")
            print(" 5. Kilpailuvuoden hallinta")
            print(" 0. Lopeta")
            print("-" * 49)

        try:
            choice = input_func("Valinta: ").strip()
        except (EOFError, KeyboardInterrupt):
            output_func("\nLopetetaan.")
            return

        if choice == "0":
            return
        if choice == "1":
            try:
                raw_id = input_func(
                    "Syötä oletuskilpailun Metrix Competition ID: "
                ).strip()
                if not raw_id:
                    output_func("Oletuskilpailua ei muutettu.")
                    continue
                aseta_oletuskilpailu(raw_id)
                output_func("Oletuskilpailu tallennettu.")
            except (ValueError, OSError, json.JSONDecodeError) as exc:
                output_func(f"❌ {exc}")
            continue
        if choice in {"2", "3"}:
            try:
                if rekisteri is None:
                    raise ValueError("Kilpailurekisteri ei ole käytettävissä")
                _, _, default_id = lue_aktiivinen_oletuskilpailu(rekisteri)
                competition_id = kysy_kilpailutunnus(default_id, input_func)
                main(
                    [
                        "--competition-id",
                        competition_id,
                        "--no-protour-update"
                        if choice == "2"
                        else "--protour-update",
                    ]
                )
            except (ValueError, OSError) as exc:
                output_func(f"❌ {exc}")
            continue
        if choice == "4":
            main(["--protour-only"])
            continue
        if choice == "5":
            try:
                if rekisteri is None:
                    raise ValueError("Kilpailurekisteri ei ole käytettävissä")
                preview = valmistele_aktiivisen_vuoden_nollaus(rekisteri)
                output_func(
                    f"Aktiivinen kilpailuvuosi: {preview['year']}"
                )
                output_func(
                    "Arkistoitavat tiedostot: "
                    + (
                        ", ".join(path.name for path in preview["source_files"])
                        if preview["source_files"]
                        else "(ei tulosaineistoja)"
                    )
                )
                output_func(f"Arkistoinnin kohde: {preview['archive_dir']}")
                output_func(
                    "Säilytetään: kilpailurekisterin Metrix-tunnukset, "
                    "kilpailutilat, oletuskilpailu ja pistekonfiguraatio"
                )
                confirmation = input_func(
                    f"Vahvista kirjoittamalla NOLLAA {preview['year']}: "
                ).strip()
                result = nollaa_aktiivinen_kilpailuvuosi(
                    rekisteri,
                    confirmation,
                )
                output_func(
                    f"Aktiivisen vuoden tulosaineisto nollattu. "
                    f"Arkisto: {result['archive_dir']}"
                )
            except (ValueError, OSError) as exc:
                output_func(f"❌ {exc}")
            continue
        output_func("Virheellinen valinta. Valitse 0, 1, 2, 3, 4 tai 5.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="FGSMH Metrix-laskuri")
    parser.add_argument(
        "--protour-only",
        action="store_true",
        help="Laskee ja tulostaa Pro Tourin vain paikallisista JSON-tiedostoista",
    )
    parser.add_argument(
        "--menu",
        action="store_true",
        help="Käynnistä luuppaava tekstipäävalikko",
    )
    parser.add_argument(
        "--competition-id",
        help="Laskee yhden kilpailutunnuksen ilman interaktiivista kyselyä",
    )
    parser.add_argument(
        "--no-protour-update",
        action="store_true",
        help="Laskee kilpailutulokset päivittämättä Pro Tour -aineistoa",
    )
    parser.add_argument(
        "--protour-update",
        action="store_true",
        help="Laskee kilpailutulokset ja päivittää Pro Tour -aineiston",
    )
    args = parser.parse_args(argv)

    nayta_logo()
    if args.protour_only:
        try:
            pro_tour_rekisteri = lue_kilpailurekisteri()
            pro_tour_pisteet = lue_pistekonfiguraatio()
            standings, event_states, warnings = laske_pro_tour_sarjataulukko(
                pro_tour_rekisteri,
                pro_tour_pisteet,
                data_dir=DATA_DIR,
            )
            tulosta_pro_tour_sarjataulukko(
                standings,
                event_states,
                warnings,
            )
        except ValueError as exc:
            print(f"❌ Pro Tour -taulukkoa ei voitu muodostaa: {exc}")
        return
    if args.menu:
        kaynnista_cli()
        return
    if (
        args.competition_id is None
        and getattr(sys.stdin, "isatty", lambda: False)()
    ):
        kaynnista_cli()
        return

    update_pro_tour = not args.no_protour_update

    pro_tour_rekisteri = None
    pro_tour_event_id = None
    pro_tour_single = False
    result_json_data = None
    try:
        pro_tour_rekisteri = lue_kilpailurekisteri()
        default_event_id = pro_tour_rekisteri["default_competition"]
        default_config = pro_tour_rekisteri["competitions"][default_event_id]
        default_metrix_id = (
            default_config["metrix_id"]
            if default_config["status"] != "cancelled"
            else None
        )
    except ValueError as exc:
        print(f"⚠️ Pro Tour -rekisteriä ei voitu lukea: {exc}")
        default_metrix_id = None

    if args.competition_id is not None:
        kisa_id = args.competition_id
    else:
        try:
            kisa_id = kysy_kilpailutunnus(default_metrix_id)
        except ValueError as exc:
            print(f"❌ {exc}")
            return

    if pro_tour_rekisteri is not None:
        pro_tour_event_id = tunnista_pro_tour_kisa(kisa_id, pro_tour_rekisteri)
        if pro_tour_event_id is not None:
            competition_config = pro_tour_rekisteri["competitions"][pro_tour_event_id]
            if competition_config["status"] == "cancelled":
                print(
                    f"⛔ {pro_tour_event_id} on peruutettu; "
                    "tuloksia ei haeta eikä tallenneta."
                )
                return
            pro_tour_single = competition_config["type"] == "single"

    json_data = hae_metrix_data(kisa_id)
    if not json_data:
        print("❌ Dataa ei saatu.")
        return
    if not isinstance(json_data, dict) or not isinstance(json_data.get("Competition"), dict):
        print("❌ Metrix palautti virheellisen kilpailuvastauksen.")
        return

    try:
        if pro_tour_event_id is not None:
            competition_config = pro_tour_rekisteri["competitions"][pro_tour_event_id]
            result_metrix_id = competition_config.get("result_metrix_id")
            if pro_tour_single and result_metrix_id is not None:
                result_json_data = hae_metrix_data(result_metrix_id)
                if (
                    not isinstance(result_json_data, dict)
                    or not isinstance(result_json_data.get("Competition"), dict)
                ):
                    print("❌ Kilpailun lopullisia tuloksia ei saatu Metrixistä.")
                    return
        if pro_tour_single and result_json_data is not None:
            tulosraportin_json = result_json_data
        else:
            tulosraportin_json = json_data
    except ValueError as exc:
        print(f"⚠️ Pro Tour -rekisteriä ei voitu lukea: {exc}")
        tulosraportin_json = json_data

    if pro_tour_single:
        competition_config = pro_tour_rekisteri["competitions"][pro_tour_event_id]
        result_competition = tulosraportin_json["Competition"]
        try:
            single_data = muodosta_yksittaisen_kilpailun_tulosaineisto(
                pro_tour_event_id,
                competition_config["metrix_id"],
                competition_config["status"],
                result_competition,
                result_metrix_id=competition_config.get("result_metrix_id"),
            )
        except ValueError as exc:
            print(f"❌ {exc}")
            return
        df_tulokset = pd.DataFrame(
            [
                {
                    "UserID": player["user_id"],
                    "Nimi": player["name"],
                    "Lopullinen sijoitus": player["rank"],
                    "Tila": player.get("status", "FINISHED"),
                    "Metrix DNF": player.get("metrix_status"),
                    "Keskeytystiedot": player.get("withdrawals"),
                }
                for player in single_data["players"]
            ]
        )
        event_names = []
        kisan_nimi = html.unescape(
            result_competition.get(
                "Name",
                json_data["Competition"].get("Name", "Yksittäinen kilpailu"),
            )
        )
        note = "Ei viikkokisalaskentaa: käytetään kilpailun lopullista sijoitusta."
        df_sarjataulukko = pd.DataFrame({"Huomautus": [note]})
        df_uusi = pd.DataFrame({"Huomautus": [note]})
    else:
        try:
            excluded_event_ids = (
                sarjan_poissuljettavat_tapahtumat(
                    pro_tour_rekisteri,
                    pro_tour_event_id,
                )
                if pro_tour_rekisteri is not None and pro_tour_event_id is not None
                else set()
            )
            individual_competitions = None
            if isinstance(json_data.get("Competition"), dict) and (
                "TourResults" in json_data["Competition"]
            ):
                individual_competitions = hae_sarjan_yksittaiset_tulokset(
                    json_data,
                    excluded_event_ids=excluded_event_ids,
                )
                df_tulokset, event_names, kisan_nimi, result_warnings = parsi_perustulokset(
                    json_data,
                    excluded_event_ids=excluded_event_ids,
                    individual_competitions=individual_competitions,
                    return_warnings=True,
                )
                for warning in result_warnings:
                    print(f"⚠️ {warning}")
            else:
                df_tulokset, event_names, kisan_nimi = parsi_perustulokset(
                    json_data,
                    excluded_event_ids=excluded_event_ids,
                )
        except ValueError as exc:
            print(f"❌ {exc}")
            return
        if df_tulokset.empty:
            print("❌ Kilpailun tulosaineisto on puutteellinen.")
            return
        try:
            df_sarjataulukko = laske_sarjapisteet(df_tulokset, event_names)
            df_uusi = laske_uudet_pisteet(df_tulokset, event_names)
        except ValueError as exc:
            print(f"❌ Tuloksia ei pisteytetty: {exc}")
            return

    if update_pro_tour:
        try:
            if pro_tour_rekisteri is None:
                raise ValueError("Pro Tour -rekisteri ei ole käytettävissä")
            event_id = paivita_pro_tour_tulosaineisto(
                kisa_id,
                json_data,
                df_uusi,
                pro_tour_rekisteri,
                data_dir=DATA_DIR,
                result_json_data=result_json_data,
            )
            if event_id:
                print(f"💾 Pro Tour -aineisto päivitetty: {event_id}")
        except ValueError as exc:
            print(f"⚠️ Pro Tour -aineistoa ei päivitetty: {exc}")

    tiedostonimi = EXCEL_EXPORT_DIR / f"FGSMH_Sarjataulukko_{kisa_id}.xlsx"
    try:
        EXCEL_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        with pd.ExcelWriter(tiedostonimi, engine='openpyxl') as writer:
            df_sarjataulukko.to_excel(writer, sheet_name='Sarjapisteet', index=False)
            df_tulokset.to_excel(writer, sheet_name='Heitetyt_Tulokset', index=False)
            df_uusi.to_excel(writer, sheet_name='uusi_Pisteet', index=False)
            if update_pro_tour:
                try:
                    pro_tour_rekisteri = lue_kilpailurekisteri()
                    pro_tour_pisteet = lue_pistekonfiguraatio()
                    pro_tour_standings, pro_tour_states, pro_tour_warnings = (
                        laske_pro_tour_sarjataulukko(
                            pro_tour_rekisteri,
                            pro_tour_pisteet,
                            data_dir=DATA_DIR,
                        )
                    )
                    lisaa_pro_tour_excel(
                        writer,
                        pro_tour_standings,
                        pro_tour_states,
                        pro_tour_warnings,
                    )
                except ValueError as exc:
                    pro_tour_warnings = [str(exc)]
                    pro_tour_standings = None
                    pro_tour_states = None
            else:
                pro_tour_standings = None
                pro_tour_states = None
                pro_tour_warnings = []
        
        print(f"\n✅ Tallennettu: {tiedostonimi}")
        
        # ANSI-värikoodit terminaaliin
        GREEN = "\033[92m"  # 8 parasta
        RED = "\033[91m"    # Huonoin / huonoimmat
        RESET = "\033[0m"   # Nollaus
        
        # --- TERMINAALITULOSTUS (PERÄKKÄIN VÄREILLÄ) ---
        print(f"\nKilpailu: {kisan_nimi}")

        if pro_tour_single:
            print(
                "Pro Tour -yksittäiskilpailu: viikkokisapisteitä ei lasketa; "
                "pisteet perustuvat kilpailun lopulliseen sijoitukseen."
            )
            if pro_tour_standings is not None:
                tulosta_pro_tour_sarjataulukko(
                    pro_tour_standings,
                    pro_tour_states,
                    pro_tour_warnings,
                )
            return
        
        event_width = 9
        event_headers = "".join(
            f"{'K' + str(index + 1):>{event_width}}"
            for index in range(len(event_names))
        )
        
        # 1. TAULUKKO: VANHA PISTELASKU
        # v_header = f"{'SIJA':<5} {'PELAAJA':<20} | {event_headers} {'LKM':>4} {'YHT':>5}"
        # print("\n" + "=" * len(v_header))
        # print(f" VANHA PISTELASKU  ({GREEN}Vihreä = 8 parasta{RESET} | {RED}Punainen = Huonoin laskettava{RESET})")
        # print("=" * len(v_header))
        # print(v_header)
        # print("-" * len(v_header))
        
        # for _, row in df_sarjataulukko.iterrows():
        #     u_id = row['UserID']
        #     line = f"{int(row['Sarjasijoitus']):<5} {row['Nimi'][:20]:<20} | "
            
        #     # Kerätään kaikki pelaajan saamat pisteet sanakirjaan
        #     event_points = {}
        #     for event in event_names:
        #         original_score = df_tulokset.loc[df_tulokset['UserID'] == u_id, event].values[0]
        #         if pd.notna(original_score):
        #             event_points[event] = float(row[f"Pisteet: {event}"])
            
        #     # Tunnistetaan top 8 ja niistä huonoin(huonoimmat)
        #     top_8_events = sorted(event_points.items(), key=lambda x: x[1], reverse=True)[:8]
        #     top_8_names = [e[0] for e in top_8_events]
            
        #     lowest_top_8_score = min([e[1] for e in top_8_events]) if top_8_events else None
            
        #     for event in event_names:
        #         if event in event_points:
        #             p_val = event_points[event]
        #             p_str = f"{int(p_val):>5}"
                    
        #             if event in top_8_names and p_val == lowest_top_8_score:
        #                 line += f"{RED}{p_str}{RESET}"
        #             elif event in top_8_names:
        #                 line += f"{GREEN}{p_str}{RESET}"
        #             else:
        #                 line += p_str
        #         else:
        #             line += f"{'-':>5}"
                    
        #     line += f" {int(row['Osallistumiset_yht']):>4} {int(row['Kokonaispisteet']):>5}"
        #     print(line)
        # print("-" * len(v_header))

        # 2. TAULUKKO: UUSI PISTELASKU
        u_header = f"{'SIJA':<5} {'PELAAJA':<20} | {event_headers} {'LKM':>4} {'YHT':>5}"
        print("\n" + "=" * len(u_header))
        print(f" UUSI SÄÄNTÖ (1–100)  ({GREEN}Vihreä = 8 parasta{RESET} | {RED}Punainen = Huonoin laskettava{RESET} | Harmaa = Ei laskennassa{RESET})")
        print("=" * len(u_header))
        print(u_header)
        print("-" * len(u_header))
        
        for _, row in df_uusi.iterrows():
            u_id = row['UserID']
            line = f"{int(row['SarjaSijoitus']):<5} {row['Nimi'][:20]:<20} | "
            
            event_points = {}
            for event in event_names:
                original_score = df_tulokset.loc[df_tulokset['UserID'] == u_id, event].values[0]
                if pd.notna(original_score):
                    event_points[event] = float(row[f"UudetPisteet: {event}"])
            
            top_8_events = sorted(event_points.items(), key=lambda x: x[1], reverse=True)[:8]
            top_8_names = [e[0] for e in top_8_events]
            
            lowest_top_8_score = min([e[1] for e in top_8_events]) if top_8_events else None
            
            for event in event_names:
                status = row.get(f"Tila: {event}")
                if status in {"DNS", "DSQ", "UNKNOWN"}:
                    marker = "TARKISTA" if status == "UNKNOWN" else status
                    line += f"{marker:>{event_width}}"
                elif event in event_points:
                    p_val = event_points[event]
                    marker = " DNF" if status == "DNF" else ""
                    p_str = f"{int(p_val)}{marker:>{len(marker)}}"
                    p_str = f"{p_str:>{event_width}}"
                    
                    if event in top_8_names and p_val == lowest_top_8_score:
                        line += f"{RED}{p_str}{RESET}"
                    elif event in top_8_names:
                        line += f"{GREEN}{p_str}{RESET}"
                    else:
                        line += p_str
                elif status == "DNF":
                    line += f"{'DNF':>{event_width}}"
                else:
                    line += f"{'-':>{event_width}}"
                    
            line += f" {int(row['Osallistumiset_yht']):>4} {int(row['Kokonaispisteet']):>5}"
            print(line)
        print("-" * len(u_header))

        if pro_tour_standings is not None:
            tulosta_pro_tour_sarjataulukko(
                pro_tour_standings,
                pro_tour_states,
                pro_tour_warnings,
            )
        
    except Exception as e:
        print(f"❌ Virhe: {e}")

if __name__ == "__main__":
    main()
