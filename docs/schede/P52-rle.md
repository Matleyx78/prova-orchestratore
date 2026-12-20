# [P52] `rle`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/rle.py`, `tests/test_rle.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`rle_encode(s)` comprime le ripetizioni (`"aaab" → "3a1b"`) e `rle_decode(s)` fa l'inverso; una stringa mal formata in `rle_decode` solleva `ValueError`. Le cifre non compaiono nel testo da comprimere: con cifre `rle_encode` solleva `ValueError`.

## Test richiesti

- `rle_encode("aaab") == "3a1b"`, `rle_encode("") == ""`
- `rle_decode(rle_encode("zzzzzzzzzzzz")) == "zzzzzzzzzzzz"` (12 ripetizioni)
- `rle_decode("3")` e `rle_encode("a1")` sollevano `ValueError`
