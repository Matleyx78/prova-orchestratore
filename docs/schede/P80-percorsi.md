# [P80] `percorsi`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/percorsi.py`, `tests/test_percorsi.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`normalizza(percorso)`: semplifica un percorso assoluto in stile Unix. Le barre ripetute diventano una, «.» si toglie, «..» risale di una cartella (alla radice resta alla radice), ogni altro nome resta com'è (anche «...»), niente barra finale tranne per `"/"`. Un percorso che non comincia con `/` solleva `ValueError`.

## Test richiesti

- `normalizza("/a/./b/../c/") == "/a/c"`, `normalizza("//x///y") == "/x/y"`, `normalizza("/a/...") == "/a/..."`
- `normalizza("/../..") == "/"`, `normalizza("/") == "/"`, `normalizza("a/b")` solleva `ValueError`
