# [P85] `perimetro`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/perimetro.py`, `tests/test_perimetro.py`, sottomodulo `third_party/solid-space`
- **Prova della macchina:** tecnigrafo#1174, G19 (dipendenza da [PS1] di solid-space-prova)

## Che cosa

`perimetro(punti)`: il perimetro del poligono chiuso con i vertici in `punti` (sequenze di coordinate, in ordine), cioè la somma delle distanze fra vertici consecutivi più quella fra l'ultimo e il primo. Con meno di tre vertici solleva `ValueError`.

Le distanze si calcolano con `distanza` di `solid.distanza`, nel sottomodulo (AGENTS.md, «Sottomodulo»): non riscriverla.

## Test richiesti

- `perimetro([(0, 0), (3, 0), (3, 4)]) == 12.0`, `perimetro([(0, 0), (1, 0), (1, 1), (0, 1)]) == 4.0`
- `perimetro([(0, 0), (1, 1)])` e `perimetro([(0, 0), (1, 0), (0, 0, 1)])` sollevano `ValueError`
