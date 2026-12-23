# [P82] `fattoriale`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/fattoriale.py`, `tests/test_fattoriale.py`
- **Prova della macchina:** tecnigrafo#1174, F3, prova G15 (quota finta)

## Che cosa

`fattoriale(n)`: il prodotto degli interi da 1 a `n`, con `fattoriale(0) == 1`; con `n` negativo solleva `ValueError`.

## Test richiesti

- `fattoriale(0) == 1`, `fattoriale(1) == 1`, `fattoriale(5) == 120`, `fattoriale(20) == 2432902008176640000`
- `fattoriale(-1)` solleva `ValueError`
