# [P87] `dal_medio`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/dal_medio.py`, `tests/test_dal_medio.py`, sottomodulo `third_party/solid-space`
- **Prova della macchina:** tecnigrafo#1174, passo 5 di G19 (dipende da [PS2] e [PS3] di solid-space-prova)

## Che cosa

`dal_medio(punto, a, b)`: la distanza euclidea, come `float`, fra `punto` e il punto medio del segmento `a`–`b`. I punti sono sequenze di coordinate; con numeri di coordinate diversi solleva `ValueError`.

Si calcola con `punto_medio` di `solid.punto_medio` e `norma` di `solid.norma`, nel sottomodulo (AGENTS.md, «Sottomodulo»): non riscriverle.

## Test richiesti

- `dal_medio((3, 4), (-1, 0), (1, 0)) == 5.0`
- `dal_medio((1, 1), (0, 0), (2, 2)) == 0.0`
- `dal_medio((0, 0, 0), (0, 0), (2, 2))` e `dal_medio((0, 0), (0, 0), (1, 1, 1))` sollevano `ValueError`
