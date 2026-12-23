# [P68] `fibonacci`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/fibonacci.py`, `tests/test_fibonacci.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`fibonacci(n)`: l'`n`-esimo numero di Fibonacci, con `fibonacci(0) == 0` e `fibonacci(1) == 1`; con `n` negativo solleva `ValueError`.

## Test richiesti

- `fibonacci(0) == 0`, `fibonacci(1) == 1`, `fibonacci(10) == 55`, `fibonacci(50) == 12586269025`
- `fibonacci(-1)` solleva `ValueError`
