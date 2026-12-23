# [P79] `spirale`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/spirale.py`, `tests/test_spirale.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`spirale(m)`: gli elementi della matrice `m` (lista di righe) letti a spirale, in senso orario a partire dall'angolo in alto a sinistra; `[]` dà `[]`; con righe di lunghezza diversa solleva `ValueError`.

## Test richiesti

- `spirale([[1, 2, 3], [4, 5, 6], [7, 8, 9]]) == [1, 2, 3, 6, 9, 8, 7, 4, 5]`
- `spirale([[1, 2, 3, 4], [5, 6, 7, 8]]) == [1, 2, 3, 4, 8, 7, 6, 5]`, `spirale([[1], [2], [3]]) == [1, 2, 3]`
- `spirale([]) == []`, `spirale([[1, 2], [3]])` solleva `ValueError`
