# [P67] `parentesi`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/parentesi.py`, `tests/test_parentesi.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`bilanciate(s)`: `True` se le parentesi tonde, quadre e graffe di `s` si chiudono tutte, nell'ordine giusto; gli altri caratteri non contano.

## Test richiesti

- `bilanciate("f(a[1]) {x}") is True`, `bilanciate("") is True`
- `bilanciate("([)]") is False`, `bilanciate("((") is False`, `bilanciate(")(") is False`
