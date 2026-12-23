# [P76] `rotazione`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/rotazione.py`, `tests/test_rotazione.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`ruota(xs, k)`: una lista nuova con gli elementi di `xs` spostati di `k` posizioni verso destra (con `k` negativo verso sinistra; `k` può superare la lunghezza); `xs` non cambia; `[]` dà `[]`.

## Test richiesti

- `ruota([1, 2, 3, 4], 1) == [4, 1, 2, 3]`, `ruota([1, 2, 3, 4], -1) == [2, 3, 4, 1]`
- `ruota([1, 2, 3], 5) == [2, 3, 1]`, `ruota([], 3) == []`, la lista passata resta uguale
