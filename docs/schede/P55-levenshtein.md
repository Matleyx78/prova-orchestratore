# [P55] `levenshtein`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/levenshtein.py`, `tests/test_levenshtein.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`levenshtein(a, b)`: numero minimo di inserimenti, cancellazioni e sostituzioni di un carattere per passare da `a` a `b`.

## Test richiesti

- `levenshtein("gatto", "matto") == 1`, `levenshtein("", "abc") == 3`
- `levenshtein("kitten", "sitting") == 3`
