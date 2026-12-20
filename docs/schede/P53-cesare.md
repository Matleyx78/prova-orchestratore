# [P53] `cesare`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/cesare.py`, `tests/test_cesare.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`caesar(text, shift)` sposta le lettere `a`–`z` e `A`–`Z` di `shift` posizioni (anche negativo o maggiore di 26), lasciando invariato il resto.

## Test richiesti

- `caesar("Ciao, Zeta!", 1) == "Djbp, Afub!"`
- `caesar(caesar("abc", 30), -30) == "abc"`
