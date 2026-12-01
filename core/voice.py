"""Vozes neurais em português do Brasil, com cache local de MP3.

Cada personagem tem um perfil (voz, velocidade e tom). As falas chegam
divididas em trechos (veja data/speech.py) e cada trecho vira um MP3 próprio
na pasta voice/. O catálogo lista todos os trechos que o jogo pode falar,
para que tudo fique salvo e o jogo funcione completamente offline.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import threading
from pathlib import Path

log = logging.getLogger("letraria.voice")
_MISSING_LOGGED = False

PROFILES = {
    "narradora": ("pt-BR-FranciscaNeural", "-6%", "+0Hz"),
    "leo": ("pt-BR-AntonioNeural", "+5%", "+28Hz"),
    "papaletras": ("pt-BR-AntonioNeural", "-8%", "-18Hz"),
}
SPEAKER_ALIAS = {"jogador": "narradora"}
DEFAULT_SPEAKER = "narradora"
STAMP = "letraria-v3|" + "|".join(f"{who}={','.join(values)}" for who, values in sorted(PROFILES.items()))

_PREPARED: set[str] = set()
_SSML_LOCKED = False
PROJECT_ROOT = Path(__file__).resolve().parents[1]
STORY_PATH = PROJECT_ROOT / "content" / "story.json"


def speaker(who: str | None) -> str:
    who = SPEAKER_ALIAS.get(who or "", who or DEFAULT_SPEAKER)
    return who if who in PROFILES else DEFAULT_SPEAKER


def voice_root() -> Path:
    override = os.environ.get("LETRARIA_VOICE_DIR")
    if override:
        return Path(override)
    return PROJECT_ROOT / "voice"


def cache_dir(root: Path | None = None) -> Path:
    folder = Path(root or voice_root())
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def prepare_cache(root: Path | None = None) -> Path:
    """Apaga os MP3 de outra versão das vozes antes de gerar de novo."""
    folder = cache_dir(root)
    key = str(folder.resolve())
    if key in _PREPARED:
        return folder
    stamp = folder / "voz.txt"
    previous = stamp.read_text(encoding="utf-8").strip() if stamp.exists() else ""
    if previous != STAMP:
        for path in folder.glob("*.mp3"):
            path.unlink(missing_ok=True)
        stamp.write_text(STAMP + "\n", encoding="utf-8")
    _PREPARED.add(key)
    return folder


def _clean(text: str) -> str:
    return " ".join(str(text).split())


def cache_path(root: Path, text: str, who: str | None = None) -> Path:
    digest = hashlib.sha1(f"{STAMP}|{speaker(who)}|{_clean(text)}".encode()).hexdigest()
    return prepare_cache(root) / f"{digest}.mp3"


def is_cached(root: Path, text: str, who: str | None = None) -> bool:
    path = cache_path(root, text, who)
    return path.exists() and path.stat().st_size > 80


def _lock_portuguese() -> None:
    """O edge-tts marca o SSML como inglês; aqui o idioma fica preso em pt-BR."""
    global _SSML_LOCKED
    if _SSML_LOCKED:
        return
    from edge_tts import communicate

    original = communicate.mkssml

    def mkssml(tc, escaped_text):
        ssml = original(tc, escaped_text)
        return ssml.replace("xml:lang='en-US'", "xml:lang='pt-BR'", 1)

    communicate.mkssml = mkssml
    _SSML_LOCKED = True


def _edge_available() -> bool:
    global _MISSING_LOGGED
    if os.environ.get("LETRARIA_OFFLINE") == "1":
        return False
    try:
        import edge_tts  # noqa: F401
    except ImportError:
        if not _MISSING_LOGGED:
            log.info("edge-tts não está neste Python. Use o python do .venv para instalar.")
            _MISSING_LOGGED = True
        return False
    return True


async def save_async(text: str, dest: Path, who: str | None = None) -> bool:
    import edge_tts

    _lock_portuguese()
    voice, rate, pitch = PROFILES[speaker(who)]
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f"{dest.stem}.{threading.get_ident()}.{id(text)}.part")
    try:
        talk = edge_tts.Communicate(_clean(text), voice, rate=rate, pitch=pitch)
        await talk.save(str(tmp))
        tmp.replace(dest)
        return dest.exists() and dest.stat().st_size > 80
    except Exception as exc:  # noqa: BLE001
        log.info("Voz neural indisponível: %s", exc)
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def synthesize(text: str, dest: Path, who: str | None = None) -> bool:
    if not _edge_available():
        return False
    try:
        return asyncio.run(save_async(text, dest, who))
    except Exception as exc:  # noqa: BLE001
        log.info("Voz neural indisponível: %s", exc)
        return False


def load_story() -> dict:
    try:
        return json.loads(STORY_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def story_lines(story: dict | None = None) -> list[tuple[str, str]]:
    """Falas da história, na ordem em que aparecem (o prólogo vem primeiro)."""
    from data.speech import segments

    story = story if story is not None else load_story()
    panels = list(story.get("prologue", []))
    for world in sorted(story.get("arrivals", {}), key=int):
        panels.extend(story["arrivals"][world])
    for world in sorted(story.get("transitions", {}), key=int):
        panels.extend(story["transitions"][world].get("panels", []))
    panels.extend(story.get("ending", []))
    lines: list[tuple[str, str]] = []
    for panel in panels:
        for part in segments(panel.get("text", "")):
            lines.append((speaker(panel.get("who")), part))
    for text in story.get("ui", {}).values():
        lines.extend(("leo", part) for part in segments(text))
    return lines


def _speech_constants() -> list[str]:
    from data import speech

    found: list[str] = []

    def walk(value) -> None:
        if isinstance(value, str):
            found.extend(speech.segments(value))
        elif isinstance(value, (tuple, list)):
            for item in value:
                walk(item)

    for name in dir(speech):
        if name.isupper() and name != "SEP":
            walk(getattr(speech, name))
    return found


def game_lines() -> list[str]:
    """Todos os trechos que as fases e menus podem falar."""
    from data import speech as S
    from data.pedagogical_db import LETTER_NAME, SENTENCES, SYLLABLE_FAMILIES, WORDS
    from data.worlds import CLUSTERS, CV_SYLLABLES, DIFFICULTY_NOTE, ENCOUNTERS, WORLDS

    lines = _speech_constants()
    letters = set(LETTER_NAME)
    for item in WORDS:
        letters.update(char for char in item["upper"] if char.isalpha())
        lines.append(S.word(item))
        lines.extend(S.syllable(piece) for piece in item["syllables"])
    lines.extend(S.letter(char) for char in sorted(letters))
    for family in SYLLABLE_FAMILIES.values():
        lines.extend(S.syllable(piece) for piece in family)
    lines.extend(S.syllable(piece) for piece in CV_SYLLABLES)
    lines.extend(S.encounter(pair) for pair in ENCOUNTERS)
    for cluster in CLUSTERS:
        lines.extend(S.letter(char) for char in cluster)
    for item in SENTENCES:
        lines.append(S.sentence(item))
        lines.extend(S.tile(tile) for tile in item.get("tiles", []))
        lines.extend(S.tile(tile) for tile in item.get("distractors", []))
    for info in WORLDS.values():
        lines.append(info["name"] + ".")
        lines.extend(title + "." for title in info["titles"])
    lines.extend(DIFFICULTY_NOTE.values())
    return lines


def catalog_lines() -> list[tuple[str, str]]:
    """Pares (personagem, trecho) sem repetição, com a história primeiro."""
    entries = story_lines() + [(DEFAULT_SPEAKER, line) for line in game_lines()]
    unique: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for who, text in entries:
        key = (speaker(who), _clean(text))
        if key[1] and key not in seen:
            seen.add(key)
            unique.append(key)
    return unique


def priority_lines() -> list[tuple[str, str]]:
    seen = set()
    result = []
    for entry in story_lines():
        if entry not in seen:
            seen.add(entry)
            result.append(entry)
    return result


def missing_lines(root: Path, lines: list[tuple[str, str]] | None = None) -> list[tuple[str, str]]:
    prepare_cache(root)
    return [(who, text) for who, text in (lines or catalog_lines()) if not is_cached(root, text, who)]


def missing_count(root: Path) -> tuple[int, int]:
    lines = catalog_lines()
    return len(missing_lines(root, lines)), len(lines)


async def _generate(root: Path, lines, workers: int, stop, progress) -> int:
    gate = asyncio.Semaphore(workers)
    done = 0
    saved = 0
    total = len(lines)

    async def one(who: str, text: str) -> None:
        nonlocal done, saved
        if stop is not None and stop.is_set():
            return
        async with gate:
            if stop is not None and stop.is_set():
                return
            ok = False
            for _attempt in range(3):
                ok = await save_async(text, cache_path(root, text, who), who)
                if ok:
                    break
                await asyncio.sleep(0.6)
            saved += int(ok)
            done += 1
            if progress is not None:
                progress(done, total)

    await asyncio.gather(*(one(who, text) for who, text in lines))
    return saved


def preload_catalog(root: Path, stop=None, progress=None, workers: int = 6, lines=None) -> int:
    """Gera os MP3 que ainda faltam; vários ao mesmo tempo."""
    pending = missing_lines(root, lines)
    if not pending or not _edge_available():
        return 0
    try:
        return asyncio.run(_generate(root, pending, workers, stop, progress))
    except Exception as exc:  # noqa: BLE001
        log.info("Pré-carga da voz parou: %s", exc)
        return 0
