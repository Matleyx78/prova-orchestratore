# [P69] `primi`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/primi.py`, `tests/test_primi.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`primi_fino_a(n)`: la lista ordinata dei numeri primi minori o uguali a `n`; con `n < 2` la lista è vuota.

## Test richiesti

- `primi_fino_a(10) == [2, 3, 5, 7]`, `primi_fino_a(2) == [2]`, `primi_fino_a(1) == []`
- `len(primi_fino_a(100)) == 25`
