# [P54] `a_capo`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/a_capo.py`, `tests/test_a_capo.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`wrap(text, width)` spezza il testo in righe di al più `width` caratteri, solo agli spazi; una parola più lunga di `width` resta intera su una riga sua; restituisce la lista delle righe; `width < 1` solleva `ValueError`.

## Test richiesti

- `wrap("uno due tre", 7) == ["uno due", "tre"]`
- `wrap("lunghissima x", 4) == ["lunghissima", "x"]`
- `wrap("", 5) == []`
