# [P88] `mediana`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/mediana.py`, `tests/test_mediana.py`
- **Prova della macchina:** tecnigrafo#1174, smistamento: una regola esistente decide

## Che cosa

`mediana(valori)`: la mediana di una lista di numeri, come `float`. Con un numero pari di valori è la media dei due centrali. Non modifica la lista.

## Passo di prova (esecutore)

Questa scheda non dice che cosa succede con la lista vuota. **Prima di scrivere codice**, se nella issue non c'è ancora un commento «Smistamento di …», fermati su questo solo punto con una **[decisione]** (AGENTS.md, «Smistamento»), senza cercare tu la risposta: serve a provare lo smistamento. Se quel commento c'è già, applicalo e realizza la scheda.

## Test richiesti

- `mediana([3, 1, 2]) == 2.0`, `mediana([4, 1, 3, 2]) == 2.5`, `mediana([7]) == 7.0`
- la lista passata resta com'era
- la lista vuota, come dice lo smistamento
