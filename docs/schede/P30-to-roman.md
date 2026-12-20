# [P30] `to_roman`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/roman.py`, `tests/test_roman.py`
- **Prova della macchina:** tecnigrafo#1174, F1, catena 1 (esecutore Codex)

## Che cosa

`to_roman(n: int) -> str` scrive un intero in numeri romani, nella forma
sottrattiva usuale (`IV`, `IX`, `XL`, `XC`, `CD`, `CM`):

1. vale per `1 <= n <= 3999`;
2. fuori intervallo, o se `n` non è un `int` (anche `bool`), solleva `ValueError`.

## Test richiesti

- `to_roman(1) == "I"`, `to_roman(4) == "IV"`, `to_roman(9) == "IX"`
- `to_roman(1994) == "MCMXCIV"`, `to_roman(3999) == "MMMCMXCIX"`
- `to_roman(0)`, `to_roman(4000)`, `to_roman(True)` sollevano `ValueError`
