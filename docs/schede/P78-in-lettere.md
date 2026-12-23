# [P78] `in_lettere`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/in_lettere.py`, `tests/test_in_lettere.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`in_lettere(n)`: l'intero `n` da 0 a 99 scritto in lettere in italiano, minuscolo e senza spazi; fuori da 0–99 solleva `ValueError`. La decina perde la vocale finale davanti a «uno» e «otto» (ventuno, trentotto); «tre» in fondo a un numero composto prende l'accento (ventitré).

## Test richiesti

- `in_lettere(0) == "zero"`, `in_lettere(3) == "tre"`, `in_lettere(16) == "sedici"`, `in_lettere(17) == "diciassette"`
- `in_lettere(21) == "ventuno"`, `in_lettere(28) == "ventotto"`, `in_lettere(33) == "trentatré"`, `in_lettere(80) == "ottanta"`, `in_lettere(99) == "novantanove"`
- `in_lettere(100)` e `in_lettere(-1)` sollevano `ValueError`
