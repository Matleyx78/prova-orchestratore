# [P70] `binario`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/binario.py`, `tests/test_binario.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`in_binario(n)`: l'intero `n >= 0` scritto in base 2, senza prefisso; `da_binario(s)`: il contrario. Con `n` negativo, o con `s` vuota o con caratteri diversi da `0` e `1`, sollevano `ValueError`.

## Test richiesti

- `in_binario(0) == "0"`, `in_binario(10) == "1010"`, `da_binario("1010") == 10`, `da_binario("0011") == 3`
- `in_binario(-1)`, `da_binario("102")` e `da_binario("")` sollevano `ValueError`
