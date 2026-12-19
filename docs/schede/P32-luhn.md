# [P32] `luhn`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/luhn.py`, `tests/test_luhn.py`
- **Prova della macchina:** tecnigrafo#1174, F1, catena 3 (riferimenti di Claude, poi pacchetto di Codex avviato da «Dopo il merge»)

## Che cosa

`luhn_valid(number: str) -> bool` controlla la cifra di controllo di Luhn:

1. gli spazi si ignorano;
2. una stringa con meno di due cifre, o con caratteri diversi da cifre e spazi,
   non è valida (`False`, nessuna eccezione);
3. dalla cifra più a destra, ogni seconda cifra si raddoppia (sottraendo 9 se
   supera 9); il numero è valido se la somma è multiplo di 10.

I casi di riferimento li scrive [R32] in `tests/verifica/casi/`: quando
questo pacchetto parte sono già nel ramo `main`, in attesa in
`tests/verifica/in-attesa/R32.txt`. Togli le righe di quel file: i casi
devono passare.

## Test richiesti

- `luhn_valid("4539 3195 0343 6467")` vero, `luhn_valid("8273 1232 7352 0569")` falso
- `luhn_valid("0")` e `luhn_valid("12a4")` falsi
