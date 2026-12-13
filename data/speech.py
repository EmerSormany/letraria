"""Falas do jogo, divididas em trechos.

Uma fala é uma string com trechos separados por " | ". O áudio toca um trecho
por vez, com uma pausa curta entre eles. O nome da vogal, letra, sílaba ou
palavra pedida sempre fica sozinho num trecho e termina em ponto. Emendado na
frase, o sintetizador lê "a letra e" como a conjunção ("i"); sozinho, "é."
sai aberto e a criança percebe que aquele é o som pedido.

Os trechos fixos ficam nas constantes em MAIÚSCULAS deste módulo: o catálogo
de voz lê todas elas, então nenhum pedido fica sem MP3 offline.
"""

from __future__ import annotations

from datetime import datetime

from data.pedagogical_db import LETTER_NAME, VOWEL_PLAIN, say_syllable

SEP = " | "

# Artigos e palavras curtas da frase, lidos como na fala corrida.
_TILE_SOUND = {"O": "u.", "É": "é.", "E": "i."}


def say(*parts: str) -> str:
    return SEP.join(part.strip() for part in parts if part and part.strip())


def segments(text: str) -> list[str]:
    return [" ".join(part.split()) for part in str(text).split("|") if part.strip()]


# Saudação do horário + convite ao jogo.
WELCOME_LINE = "Vamos resgatar as letras."
GREETING_MORNING = say("Bom dia!", WELCOME_LINE)
GREETING_AFTERNOON = say("Boa tarde!", WELCOME_LINE)
GREETING_EVENING = say("Boa noite!", WELCOME_LINE)
GREETING_LATE = say("Boa madrugada!", WELCOME_LINE)


def leo_greeting(when: datetime | None = None) -> str:
    """Cumprimento pela hora + boas-vindas ao jogo."""
    hour = (when or datetime.now()).hour
    if 5 <= hour < 12:
        return GREETING_MORNING
    if 12 <= hour < 18:
        return GREETING_AFTERNOON
    if 18 <= hour <= 23:
        return GREETING_EVENING
    return GREETING_LATE


def letter(char: str) -> str:
    plain = VOWEL_PLAIN.get(str(char).upper(), str(char).upper())
    return f"{LETTER_NAME.get(plain, plain.lower())}."


def syllable(text: str) -> str:
    return f"{say_syllable(text)}."


def word(item: dict) -> str:
    return f"{item['spoken']}."


def sentence(item: dict) -> str:
    text = item["spoken"]
    return text[:1].lower() + text[1:]


def tile(text: str) -> str:
    return _TILE_SOUND.get(text, f"{text.lower()}.")


def encounter(pair: str) -> str:
    return f"{pair.lower()}."


# ---------------------------------------------------------------- vogais
CARRY_VOWEL = (
    ("Pegue a vogal", "Leve até a caixinha da vogal"),
    ("Encontre a bolinha da vogal", "Coloque na caixinha da vogal"),
    ("Busque a vogal", "Leve para a caixinha da vogal"),
)
CARRY_VOWEL_HINT = "A bolinha certa é a vogal"
ASK_FIRST_VOWEL = "Com qual vogal começa"
CARRY_PICTURE_TO_BASKET = "Leve a resposta até a caixinha certa."
HINT_WORD = "A palavra"
HINT_STARTS_VOWEL = "começa com a vogal"
SAME_SOUND = "O que começa com o mesmo som de"
HINT_LISTEN_START = "Escute o comecinho:"
PICK_VOWEL = "Qual figura começa com a vogal"
HINT_RIGHT_PICTURE = "A figura certa é"
TRACE_VOWEL = "Vamos traçar a vogal"
TRACE_HINT_VOWEL = "Siga as estrelas da vogal"
PLATFORM_VOWELS = "Pegue as vogais da palavra"
IN_ORDER = "na ordem."
HINT_VOWELS_OF = "As vogais de"
HINT_ARE = "são"
FORGE_VOWELS = "Junte duas vogais e forme"
HINT_LISTEN = "Escute:"
HINT_FIRST = "Primeiro"
HINT_THEN = "depois"
RHYTHM_VOWELS = "Pule na cama elástica uma vez para cada vogal de"
ORDER_VOWELS = "Coloque as vogais na ordem do alfabeto."
HINT_ORDER = "A ordem é"
CASE_LOWER_VOWEL = "Encontre a letra minúscula da vogal"
CASE_UPPER_VOWEL = "Encontre a letra maiúscula da vogal"
HINT_THIS_VOWEL = "Encontre a vogal"
LISTEN_VOWEL = "Escute e escolha a vogal"

# ------------------------------------------------------------ consoantes
CARRY_CONSONANT = (
    ("Pegue a letra", "Leve até a caixinha da letra"),
    ("Encontre a bolinha da letra", "Coloque na caixinha da letra"),
    ("Busque a letra", "Leve para a caixinha da letra"),
)
CARRY_CONSONANT_HINT = "A bolinha certa é a letra"
ASK_FIRST_LETTER = "Com qual letra começa"
HINT_STARTS_LETTER = "começa com a letra"
PICK_CONSONANT = "Qual figura começa com a letra"
TRACE_CONSONANT = "Vamos traçar a letra"
TRACE_HINT_LETTER = "Siga as estrelas da letra"
PLATFORM_CONSONANTS = "Pegue as consoantes da palavra"
HINT_CONSONANTS_OF = "As consoantes de"
FORGE_CLUSTER = "Vamos completar a palavra"
FORGE_CLUSTER_ASK = "Escolha as duas letras que faltam."
HINT_JOIN_LETTER = "Junte a letra"
HINT_WITH_LETTER = "com a letra"
RHYTHM_CONSONANTS = "Pule na cama elástica uma vez para cada consoante de"
ORDER_CONSONANTS = "Coloque as consoantes na ordem do alfabeto."
CASE_LOWER_LETTER = "Encontre a letra minúscula de"
CASE_UPPER_LETTER = "Encontre a letra maiúscula de"
HINT_THIS_LETTER = "Encontre a letra"
LISTEN_LETTER = "Escute e escolha a letra"

# --------------------------------------------------------------- sílabas
CARRY_SYLLABLE = (
    ("Pegue a sílaba", "Leve até a caixinha da sílaba"),
    ("Encontre a bolinha da sílaba", "Coloque na caixinha da sílaba"),
)
CARRY_SYLLABLE_HINT = "A bolinha certa é a sílaba"
ASK_FIRST_SYLLABLE = "Qual é a primeira sílaba de"
HINT_STARTS_SYLLABLE = "começa com a sílaba"
SAME_SYLLABLE = "O que começa com a mesma sílaba de"
PICK_SYLLABLE = "Qual figura começa com a sílaba"
TRACE_SYLLABLE = "Escreva a sílaba"
TRACE_HINT_SYLLABLE = "Siga as estrelas da sílaba"
PLATFORM_SYLLABLES = "Junte as sílabas da palavra"
HINT_SYLLABLES_ARE = "As sílabas são"
FORGE_SYLLABLE = "Forme a sílaba"
HINT_WITH_VOWEL = "com a vogal"
RHYTHM_SYLLABLES = "Pule na cama elástica uma vez para cada sílaba de"
ORDER_SYLLABLES = "Olhe a figura e coloque as sílabas na ordem."
HINT_WORD_IS = "A palavra é"
DICTATION_SYLLABLE = "Qual destas é a sílaba"
PICTURE_FIRST_SYLLABLE = "Olhe a figura. Com qual sílaba ela começa?"
HINT_PICTURE_IS = "A figura é"
HINT_STARTS_WITH = "Começa com"

# -------------------------------------------------------------- palavras
CARRY_WORD = (
    ("Pegue a palavra", "Leve até a figura dela."),
    ("Encontre a palavra", "Coloque junto da figura certa."),
)
CARRY_WORD_HINT = "Encontre a palavra escrita"
RHYME_ASK = "O que rima com"
PICK_WORD = "Leia a palavra da placa e escolha a figura certa."
HINT_SIGN_SAYS = "A placa diz"
TRACE_WORD = "Escreva a palavra"
TRACE_HINT_WORD = "Siga as estrelas, uma letra de cada vez:"
PLATFORM_LETTERS = "Junte as letras da palavra"
HINT_SPELL = "Soletre comigo:"
FORGE_WORD = "Junte as sílabas e forme a palavra"
RHYTHM_LETTERS = "Pule na cama elástica uma vez para cada letra de"
ORDER_LETTERS = "Olhe a figura e monte a palavra com as letras."
MARKET_WRITE = "Olhe a figura. Qual é a palavra dela?"
MARKET_READ = "Leia a palavra e encontre a figura certa."

# ---------------------------------------------------------------- frases
CARRY_SENTENCE = "Qual palavra completa a frase? Leve a palavra até a cesta da frase."
HINT_SENTENCE = "Escute a frase:"
BUBBLE_SENTENCE = "Escute a frase e estoure a bolha da figura certa:"
LISTEN_SENTENCE_PICK = "Escute a frase e escolha a figura certa:"
HINT_AGAIN = "Escute de novo:"
PICK_SENTENCE = "Leia a frase da placa e escolha a figura certa."
TRACE_SENTENCE = "Toda frase começa com letra maiúscula e termina com ponto. Agora, vamos traçar a letra"
TRACE_SENTENCE_DOT = "e depois o ponto final."
PLATFORM_SENTENCE = "Junte as palavras na ordem da frase."
FORGE_SENTENCE = "Monte a frase da figura. Escolha quem é e o que faz."
RHYTHM_SENTENCE = "Escute a frase e pule na cama elástica uma vez para cada palavra:"
ORDER_SENTENCE = "Olhe a figura e coloque as palavras na ordem da frase."
MARKET_SENTENCE = "Olhe a figura. Qual frase combina com ela?"
HINT_RIGHT_SENTENCE = "A frase certa é:"
CLOZE_SENTENCE = "Qual palavra completa a frase?"

# ------------------------------------------------------------ retornos
MISS_SOFT = "Quase! Vamos tentar de novo."
MISS_TRY = "Ainda não. Tente de novo."
NO_HINTS = "No modo difícil não tem dica. Você consegue!"
ONE_HINT = "Já usamos a dica desta rodada. Agora é com você!"
PRAISE = ("Muito bem!", "Isso mesmo!", "Arrasou!", "Você conseguiu!", "Mandou bem!", "Perfeito!")
RESULT_STARS = (
    "Vamos treinar mais um pouquinho?",
    "Uma estrela! Dá para conseguir mais.",
    "Duas estrelas! Muito bom!",
    "Três estrelas! Você foi demais!",
)
MAP_PICK = "Escolha uma fase no mapa."
MAP_NEXT = "Muito bem! A próxima fase está aberta."
PROFILE_RESET = "Progresso da última aventura apagado."
RANKING_RESET = "Ranking apagado."
RANKING_PROMPT = "Digite suas iniciais!"
RANKING_SAVED = "Seu nome entrou no ranking!"
PROGRESS_EMPTY = "Ainda não há uma aventura para consultar."
