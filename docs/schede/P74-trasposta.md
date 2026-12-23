# [P74] `trasposta`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/trasposta.py`, `tests/test_trasposta.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`trasposta(m)`: la trasposta della matrice `m`, data come lista di righe; con righe di lunghezza diversa solleva `ValueError`; `[]` e una matrice di righe vuote (`[[], []]`) danno `[]`.

## Test richiesti

- `trasposta([[1, 2, 3], [4, 5, 6]]) == [[1, 4], [2, 5], [3, 6]]`, `trasposta([[7]]) == [[7]]`
- `trasposta([]) == []`, `trasposta([[1, 2], [3]])` solleva `ValueError`
