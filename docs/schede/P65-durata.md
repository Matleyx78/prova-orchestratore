# [P65] `durata`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/durata.py`, `tests/test_durata.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`format_duration(seconds)` scrive una durata come `"1 h 2 min 3 s"`, omettendo le parti nulle (`0` → `"0 s"`); un negativo solleva `ValueError`.

## Test richiesti

- `format_duration(3723) == "1 h 2 min 3 s"`, `format_duration(60) == "1 min"`, `format_duration(0) == "0 s"`
