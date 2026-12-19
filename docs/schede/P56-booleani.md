# [P56] `booleani`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/booleani.py`, `tests/test_booleani.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`parse_bool(s)` riconosce, senza badare a maiuscole e spazi ai lati, `sì si yes true 1 on` (vero) e `no false 0 off` (falso); altrimenti `ValueError`.

## Test richiesti

- `parse_bool(" Sì ")` vero, `parse_bool("OFF")` falso
- `parse_bool("forse")` solleva `ValueError`
