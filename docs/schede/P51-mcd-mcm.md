# [P51] `mcd_mcm`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/mcd_mcm.py`, `tests/test_mcd_mcm.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`gcd(a, b)` e `lcm(a, b)` per interi (anche negativi, risultato non negativo); `gcd(0, 0) == 0`, `lcm(0, x) == 0`. Senza usare `math.gcd`.

## Test richiesti

- `gcd(12, 18) == 6`, `gcd(-4, 6) == 2`, `gcd(0, 0) == 0`
- `lcm(4, 6) == 12`, `lcm(0, 5) == 0`
