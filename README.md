# Letraria — Vale das Descobertas

Jogo educacional 2D, nativo e offline, para apoio ao letramento. O nome, o subtítulo e a série ficam em `config.py` (`GAME_TITLE`, `GAME_SUBTITLE`, `GAME_SERIES`).

A versão 1.0 traz o mundo **Vale das Descobertas**, com dez fases, mapa, progresso, adaptação de apoio, teclado, mouse e joystick USB. A arte e a música são geradas no próprio programa, para caber numa TV Box com pouco armazenamento.

## Começar no computador de desenvolvimento

Requisitos: Python 3.11 ou superior, `pygame-ce` e `numpy`.

```bash
py -3.12 -m pip install -r requirements.txt
py -3.12 main.py
```

No Windows também existe `run.bat`. No Linux, `./run.sh`.

Comandos úteis:

```bash
py -3.12 main.py --check
py -3.12 -m unittest discover -s tests -v
py -3.12 main.py --diagnose
py -3.12 tools/export_content.py
```

`LETRARIA_SEED=42` repete a mesma sequência de desafios. `LETRARIA_DATA_DIR` escolhe a pasta dos saves, útil em testes.

## O que o jogador encontra

- Continuar, nova aventura, mapa, progresso, ajustes e saída.
- Nova aventura começa direto, com o perfil Jogador, sem pedir apelido.
- Mapa com dez fases. A próxima abre quando a anterior é concluída. As anteriores podem ser repetidas.
- Cada fase tem uma música própria. A narração fica em português do Brasil.
- F9 abre o painel da pesquisa. F10 alterna o conforto sensorial. F11 alterna a tela cheia.

O progresso fica em SQLite, em `%LOCALAPPDATA%\letraria` no Windows e em `~/.local/share/letraria` no Linux. Não há conta, e-mail nem diagnóstico clínico.

## Fases do Vale

1. Portal das Vogais — levar a vogal até a cesta.
2. Ecos do Bosque — estourar a bolha com o mesmo som inicial.
3. Trilha das Letras — escolher a figura pela letra inicial.
4. Varinha das Letras — ligar os pontos do traçado.
5. Pontes do Vale — plataforma com pulo assistido e letras em ordem.
6. Oficina das Sílabas — juntar consoante e vogal.
7. Canto do Passarinho — uma batida para cada sílaba.
8. Trem das Sílabas — ordenar os vagões e atravessar.
9. Feira das Palavras — ler a placa, associar a figura e encontrar uma rima.
10. Portal do Leitor — frases e revisão conforme o desempenho.

A instalação na TV Box (SSH/SCP para `unboxing@192.168.0.110`) está em `docs/INSTALL_ARMBIAN.md`. A arquitetura está em `docs/ARCHITECTURE.md`.

## Testes headless (pytest)

A suíte automatizada roda de forma 100% headless (`SDL_VIDEODRIVER=dummy`, `SDL_AUDIODRIVER=dummy` e `LETRARIA_OFFLINE=1` configurados automaticamente em `tests/conftest.py`), sem precisar de janela gráfica, dispositivo de áudio ou acesso à internet.

### Como acionar os testes

Com as dependências instaladas (`pip install -r requirements.txt` ou `pip install -e ".[test]"`):

```bash
# Executar toda a suíte headless
pytest -v

# Ou usando o Python do ambiente virtual
python -m pytest -v

# Executar por categoria (marcador ou pasta)
pytest -m smoke -v        # ou: pytest tests/smoke
pytest -m unit -v         # ou: pytest tests/unit
pytest -m integration -v  # ou: pytest tests/integration
pytest -m assets -v       # ou: pytest tests/assets
```

### O que cada módulo de teste valida

1. **Smoke tests (`tests/smoke/` — marcador `smoke`)**
   Verifica rapidamente a sanidade do ambiente headless: importação de todos os módulos críticos, configuração dos drivers dummy do SDL, inicialização do `GameApp` com renderização básica das cenas principais (`boot`, `title`, `about`, `map`, `progress`, `settings`, `ranking` e `phase`), resiliência a falha no mixer de áudio e funcionamento da entrada sem joystick físico.

2. **Testes Unitários — Lógica Pura (`tests/unit/` — marcador `unit`)**
   Testa regras puras de negócio e cálculos isolados: motor adaptativo (`AdaptiveEngine`, níveis de apoio, dificuldade, `mastery` e `snapshot`/`restore`), estrutura dos 5 mundos e 50 fases, gerador de desafios (`WorldGenerator`, determinismo por semente e variação de rodadas), regras fonéticas e segmentação de falas (`data/speech.py`), mapeamento de teclado/mouse/controle USB (`InputManager`), física dos cinco mundos (`HeroMotion`), paletas/modo conforto/TV Box (`config.py`), widgets (`Menu`, `CardPicker`) e unicidade/separação espectral da síntese musical (`compose_track`).

3. **Testes de Integração e Simulação (`tests/integration/` — marcador `integration`)**
   Simula execuções completas de ponta a ponta sem interface física: fluxo do cliente de jogo (`GameApp` com menus, prólogo sem escolhas, bloqueio de fases trancadas no mapa, dicas e estrelas por dificuldade, desbloqueio e transição entre mundos, encerramento no mundo 5 com ranking de iniciais, cheats do menu, pausa, comandos globais e conclusão com renderização das 50 fases); persistência local em SQLite (`SaveManager`, perfis isolados, tabela de ranking, exportação anonimizada em JSON/CSV e backup/recuperação de banco corrompido ou com schema futuro); e integração headless do `AudioEngine`, reamostragem da narradora, saudações por horário e invalidação do cache de voz (`core.voice`).

4. **Validação de Assets e Integridade de Dados (`tests/assets/` — marcador `assets`)**
   Confere a integridade dos bancos pedagógicos e dos arquivos de mídia do projeto: validação de palavras, frases, sílabas, rimas e geometria dos traçados (`validate_content`, `LETTER_PATHS`, `DOT_PATH`), consistência dos JSONs em `content/` (`activity_rules.json`, `word_bank.json`, `world_01.json` e `story.json`), existência de `desenvolvedores.md`, existência e carregamento headless dos ícones PNG transparentes (`assets/icons/`), desenho dos ícones vetoriais de reserva, existência e carregamento das artes de fases, mapas, história, logo, trem e sprites do Dr. Papaletras (`assets/art/`), trilhas MP3 (`assets/music/`) e completude/selo do catálogo offline de vozes (`voice/` e `voz.txt`).
