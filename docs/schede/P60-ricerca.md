# [P60] `ricerca`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/ricerca.py`, `tests/test_ricerca.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`bisect_left(xs, x)` e `bisect_right(xs, x)` su una lista ordinata, senza usare il modulo `bisect`: posizione d'inserimento a sinistra e a destra dei valori uguali.

## Test richiesti

- `bisect_left([1, 2, 2, 3], 2) == 1`, `bisect_right([1, 2, 2, 3], 2) == 3`, `bisect_left([], 5) == 0`
