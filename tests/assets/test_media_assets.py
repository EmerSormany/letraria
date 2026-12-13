"""4. Validação de Assets e Integridade de Dados — Imagens, Músicas e Vozes."""

from __future__ import annotations

from pathlib import Path

import pygame
import pytest

from core.audio_engine import MUSIC_DIRS, SCENE_MP3
from core.voice import (
    PROFILES,
    STAMP,
    catalog_lines,
    load_story,
    missing_count,
    voice_root,
)
from data import speech as S
from data.pedagogical_db import WORDS
from data.worlds import SLOTS, WORLD_COUNT
from graphics import art
from graphics.icons import DRAW, icon_file
from graphics.kit import Pen
from scenes.about_scene import ABOUT_FILE, load_about_lines

pytestmark = pytest.mark.assets


def test_cada_palavra_tem_foto_valida_e_carregavel(pygame_headless):
    missing = []
    unreadable = []
    for item in WORDS:
        path = icon_file(item["icon"])
        assert path.suffix == ".png"
        if not path.exists() or path.stat().st_size <= 0:
            missing.append(item["icon"])
            continue
        try:
            img = pygame.image.load(str(path))
            if img.get_width() <= 0 or img.get_height() <= 0:
                unreadable.append(item["icon"])
        except pygame.error:
            unreadable.append(item["icon"])
    assert missing == [], f"Fotos ausentes: {missing}"
    assert unreadable == [], f"Fotos corrompidas: {unreadable}"


def test_icones_vetoriais_de_reserva_desenham_sem_erro(pygame_headless):
    surface = pygame.Surface((96, 96), pygame.SRCALPHA)
    bounds = pygame.Rect(8, 8, 80, 80)
    for draw_fn in DRAW.values():
        surface.fill((0, 0, 0, 0))
        draw_fn(Pen(surface, bounds))


def test_artes_de_fundos_mapas_titulo_e_vilao_carregam(pygame_headless):
    required = [
        "keyart",
        "logo_letraria",
        "papaletras",
        "train_engine",
        "train_wagon",
        "papa_idle",
        "papa_aim",
        "papa_dance",
        "papa_gloat",
        "papa_laugh",
        "papa_meditate",
        "papa_nap",
        "papa_taunt",
        "papa_yawn",
        *(f"papa_walk_{i}" for i in range(4)),
        *(f"papa_fidget_{i}" for i in range(4)),
    ]
    required.extend(f"map_{world}" for world in range(1, WORLD_COUNT + 1))
    required.extend(
        f"bg_{world}_{slot}"
        for world in range(1, WORLD_COUNT + 1)
        for slot in range(1, SLOTS + 1)
    )

    missing = [name for name in required if not art.available(name)]
    assert missing == [], f"Artes ausentes em assets/art: {missing}"

    for name in (
        "keyart",
        "logo_letraria",
        "papaletras",
        "papa_idle",
        "papa_walk_0",
        "train_engine",
        "train_wagon",
        "map_1",
        "bg_1_1",
        "bg_5_10",
    ):
        loaded = art.load(name)
        assert loaded is not None, f"Falha ao carregar arte {name}"
        assert loaded.get_width() > 0 and loaded.get_height() > 0


def test_desenvolvedores_md_existe_e_carrega():
    assert ABOUT_FILE.exists(), "Arquivo desenvolvedores.md ausente."
    rows = load_about_lines()
    assert any(kind == "h1" for kind, _ in rows)
    assert any(kind == "body" and "Letraria" in content for kind, content in rows)


def test_imagens_referenciadas_na_historia_existem(pygame_headless):
    story = load_story()
    image_names: set[str] = set()
    for panel in story.get("prologue", []):
        if panel.get("image"):
            image_names.add(panel["image"])
    for panels in story.get("arrivals", {}).values():
        for panel in panels:
            if panel.get("image"):
                image_names.add(panel["image"])
    for block in story.get("transitions", {}).values():
        if block.get("image"):
            image_names.add(block["image"])
        for panel in block.get("panels", []):
            if panel.get("image"):
                image_names.add(panel["image"])
    for panel in story.get("ending", []):
        if panel.get("image"):
            image_names.add(panel["image"])

    assert image_names
    missing = sorted(name for name in image_names if not art.available(name))
    assert missing == [], f"Imagens da história ausentes: {missing}"


def test_trilhas_mp3_das_cenas_existem_e_nao_estao_vazias():
    stems = sorted(set(SCENE_MP3.values()))
    missing = []
    for stem in stems:
        found = any(
            (folder / f"{stem}.mp3").exists() and (folder / f"{stem}.mp3").stat().st_size > 80
            for folder in MUSIC_DIRS
        )
        if not found:
            missing.append(stem)
    assert missing == [], f"Trilhas MP3 ausentes ou vazias: {missing}"


def test_catalogo_de_voz_completo_e_perfis_pt_br():
    lines = catalog_lines()
    speakers = {who for who, _text in lines}
    assert {"narradora", "leo", "papaletras"} <= speakers
    assert len(lines) > 400
    texts = {text for _who, text in lines}
    assert S.MISS_SOFT in texts
    assert "é." in texts
    assert voice_root().name == "voice"
    for voice_name, *_rest in PROFILES.values():
        assert voice_name.startswith("pt-BR-")
        assert "Multilingual" not in voice_name


def test_vozes_gravadas_offline_integridade_e_stamp():
    root: Path = voice_root()
    stamp_file = root / "voz.txt"
    assert stamp_file.exists(), "Arquivo voice/voz.txt ausente."
    assert stamp_file.read_text(encoding="utf-8").strip() == STAMP

    missing, total = missing_count(root)
    assert total > 400
    assert missing == 0, "Há vozes faltando no cache offline; rode: python tools/gerar_vozes.py"
