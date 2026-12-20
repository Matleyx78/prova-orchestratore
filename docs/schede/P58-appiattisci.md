# [P58] `appiattisci`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/appiattisci.py`, `tests/test_appiattisci.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`flatten(x)` appiattisce liste e tuple annidate a qualunque profondità in una lista; stringhe e byte restano elementi interi.

## Test richiesti

- `flatten([1, [2, (3, [4])], "ab"]) == [1, 2, 3, 4, "ab"]`, `flatten([]) == []`
