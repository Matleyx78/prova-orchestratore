# [P84] `isbn13`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/isbn13.py`, `tests/test_isbn13.py`
- **Prova della macchina:** tecnigrafo#1174, catena di prova dei modelli nuovi

## Che cosa

`isbn13_valido(testo)`: `True` se `testo`, tolti spazi e trattini (`-`), è fatto di esattamente 13 cifre ASCII e la cifra di controllo è giusta: la somma delle cifre, moltiplicate a turno per 1 e per 3 a partire dalla prima, è un multiplo di 10. In ogni altro caso `False`, senza sollevare eccezioni. Il prefisso (978, 979) non si controlla.

## Test richiesti

- `isbn13_valido("9780306406157")`, `isbn13_valido("978-0-306-40615-7")` e `isbn13_valido("978 0 306 40615 7")` danno `True`
- `isbn13_valido("9780306406158")` dà `False` (cifra di controllo sbagliata)
- `isbn13_valido("978030640615")`, `isbn13_valido("978030640615X")` e `isbn13_valido("")` danno `False`
- `isbn13_valido("978030640615٧")` dà `False` (l'ultimo carattere è una cifra araba, non ASCII)
