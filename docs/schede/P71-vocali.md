# [P71] `vocali`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/vocali.py`, `tests/test_vocali.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`conta_vocali(s)`: quante vocali ci sono in `s`: a, e, i, o, u, maiuscole o minuscole, anche accentate (à, è, é, ì, ò, ù e le loro maiuscole).

## Test richiesti

- `conta_vocali("Perché no?") == 3`, `conta_vocali("città") == 2`, `conta_vocali("È così") == 3`
- `conta_vocali("AEIOU xyz") == 5`, `conta_vocali("") == 0`
