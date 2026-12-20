# [P50] `clamp`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/clamp.py`, `tests/test_clamp.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`clamp(x, lo, hi)` riporta `x` nell'intervallo chiuso `[lo, hi]`; con `lo > hi` solleva `ValueError`.

## Test richiesti

- `clamp(5, 0, 3) == 3`, `clamp(-1, 0, 3) == 0`, `clamp(2, 0, 3) == 2`
- `clamp(1, 3, 0)` solleva `ValueError`
