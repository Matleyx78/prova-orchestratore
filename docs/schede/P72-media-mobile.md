# [P72] `media_mobile`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/media_mobile.py`, `tests/test_media_mobile.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`media_mobile(xs, k)`: la lista delle medie di ogni finestra di `k` elementi consecutivi di `xs`, nell'ordine; con `k < 1` solleva `ValueError`, con `k > len(xs)` restituisce `[]`.

## Test richiesti

- `media_mobile([1, 2, 3, 4], 2) == [1.5, 2.5, 3.5]`, `media_mobile([5], 1) == [5]`
- `media_mobile([1, 2], 3) == []`, `media_mobile([1, 2, 3], 0)` solleva `ValueError`
