# [P57] `blocchi`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/blocchi.py`, `tests/test_blocchi.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`chunked(seq, n)` divide una sequenza in liste di `n` elementi (l'ultima può essere più corta); `n < 1` solleva `ValueError`.

## Test richiesti

- `chunked([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]`, `chunked([], 3) == []`
- `chunked([1], 0)` solleva `ValueError`
