# [P66] `anagrammi`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/anagrammi.py`, `tests/test_anagrammi.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`sono_anagrammi(a, b)`: `True` se `a` e `b` contengono le stesse lettere lo stesso numero di volte, senza contare maiuscole, minuscole e spazi.

## Test richiesti

- `sono_anagrammi("Roma", "amor") is True`, `sono_anagrammi("calendario", "locandiera") is True`
- `sono_anagrammi("Dormitory", "dirty room") is True`, `sono_anagrammi("gatto", "gatti") is False`
