# [P81] `resto`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/resto.py`, `tests/test_resto.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`resto_minimo(importo, monete)`: il numero minimo di monete che sommano esattamente `importo`, usando i tagli di `monete` (interi positivi, ognuno quante volte serve); `None` se non si può; `importo == 0` dà `0`. Con `importo` negativo o un taglio minore o uguale a zero solleva `ValueError`.

## Test richiesti

- `resto_minimo(11, [1, 2, 5]) == 3`, `resto_minimo(6, [1, 3, 4]) == 2` (il metodo «prima la moneta più grande» darebbe 3)
- `resto_minimo(3, [2]) is None`, `resto_minimo(0, [1]) == 0`
- `resto_minimo(-1, [1])` e `resto_minimo(5, [0, 1])` sollevano `ValueError`
