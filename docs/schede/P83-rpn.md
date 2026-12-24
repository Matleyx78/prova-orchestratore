# [P83] `rpn`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/rpn.py`, `tests/test_rpn.py`
- **Prova della macchina:** tecnigrafo#1174, catena di prova dei modelli nuovi

## Che cosa

`valuta_rpn(espressione)`: il valore intero di un'espressione in notazione polacca inversa. Gli elementi sono separati da uno o più spazi e sono numeri interi in cifre ASCII, con un `-` facoltativo davanti, oppure gli operatori `+`, `-` e `*`. Solleva `ValueError` se l'espressione è vuota, se un elemento non è riconosciuto, se a un operatore mancano operandi o se alla fine resta più di un valore. Non usare `eval`.

## Test richiesti

- `valuta_rpn("3 4 + 2 *") == 14`, `valuta_rpn("5 1 2 + 4 * + 3 -") == 14`
- `valuta_rpn("2 5 -") == -3` (conta l'ordine degli operandi), `valuta_rpn("-7") == -7`, `valuta_rpn("  2   3 * ") == 6`
- `valuta_rpn("")`, `valuta_rpn("1 +")`, `valuta_rpn("1 2")`, `valuta_rpn("2 x *")` e `valuta_rpn("1_0")` sollevano `ValueError`
