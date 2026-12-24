# [P86] `piu_vicino`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/piu_vicino.py`, `tests/test_piu_vicino.py`, sottomodulo `third_party/solid-space`
- **Prova della macchina:** tecnigrafo#1174, G19 (dipendenza da [PS1] di solid-space-prova)

## Che cosa

`piu_vicino(punto, candidati)`: l'elemento di `candidati` (sequenze di coordinate) più vicino a `punto`; a parità di distanza, il primo. Con `candidati` vuoto solleva `ValueError`.

Le distanze si calcolano con `distanza` di `solid.distanza`, nel sottomodulo (AGENTS.md, «Sottomodulo»): non riscriverla.

## Test richiesti

- `piu_vicino((0, 0), [(3, 4), (1, 1), (2, 0)]) == (1, 1)`
- `piu_vicino((0, 0), [(0, 2), (2, 0)]) == (0, 2)` (a parità, il primo)
- `piu_vicino((0, 0), [])` e `piu_vicino((0, 0), [(1, 1, 1)])` sollevano `ValueError`
