# [P63] `base36`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/base36.py`, `tests/test_base36.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`to_base36(n)` e `from_base36(s)` per interi non negativi, cifre `0-9a-z` (in lettura anche maiuscole); un negativo o un carattere estraneo: `ValueError`.

## Test richiesti

- `to_base36(0) == "0"`, `to_base36(35) == "z"`, `to_base36(36) == "10"`
- `from_base36("ZZ") == 1295`; `from_base36("-1")` solleva `ValueError`
