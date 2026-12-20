# [P62] `hamming`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/hamming.py`, `tests/test_hamming.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`hamming(a, b)`: numero di posizioni in cui due stringhe della stessa lunghezza differiscono; lunghezze diverse: `ValueError`.

## Test richiesti

- `hamming("karolin", "kathrin") == 3`, `hamming("", "") == 0`
- `hamming("a", "ab")` solleva `ValueError`
