# [P77] `parole_frequenti`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/parole_frequenti.py`, `tests/test_parole_frequenti.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`parole_frequenti(testo, n)`: le `n` parole più frequenti di `testo`, come lista di coppie `(parola, conteggio)`. Una parola è una sequenza di lettere (anche accentate), confrontata in minuscolo; a parità di conteggio vale l'ordine delle stringhe di Python. Con `n < 0` solleva `ValueError`.

## Test richiesti

- `parole_frequenti("Il gatto e il cane, il gatto.", 2) == [("il", 3), ("gatto", 2)]`
- `parole_frequenti("b a b a c", 3) == [("a", 2), ("b", 2), ("c", 1)]`, `parole_frequenti("", 2) == []`, `parole_frequenti("x", 0) == []`
- `parole_frequenti("x", -1)` solleva `ValueError`
