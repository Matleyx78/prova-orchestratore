# [P64] `intervalli`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/intervalli.py`, `tests/test_intervalli.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`merge_intervals(xs)` unisce gli intervalli chiusi `(a, b)` che si sovrappongono o si toccano, e restituisce la lista ordinata; un intervallo con `a > b` solleva `ValueError`.

## Test richiesti

- `merge_intervals([(5, 6), (1, 3), (2, 4)]) == [(1, 4), (5, 6)]`
- `merge_intervals([(1, 2), (2, 3)]) == [(1, 3)]`, `merge_intervals([]) == []`
