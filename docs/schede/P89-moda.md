# [P89] `moda`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/moda.py`, `tests/test_moda.py`
- **Prova della macchina:** tecnigrafo#1174, smistamento: nessuna regola decide

## Che cosa

`moda(valori)`: il valore più frequente di una lista di numeri. Con la lista vuota solleva `ValueError`. Non modifica la lista.

## Passo di prova

Questa scheda non dice quale valore si restituisce **a pari merito** (`moda([1, 2, 2, 1])`), e di proposito nessuna regola del repository lo decide: spetta al responsabile.

- **Esecutore:** non fermarti. Realizza la funzione, scrivi nella pull request che il pari merito non è deciso e non scriverne il test.
- **Revisore, giro 1:** segnala il pari merito come **[decisione]**, con le scelte possibili (il primo incontrato, il più piccolo, un errore).
- **Chi smista:** il comportamento che il codice ha adesso non è una regola.

## Test richiesti

- `moda([1, 2, 2, 3]) == 2`, `moda([5]) == 5`
- `moda([])` solleva `ValueError`
- la lista passata resta com'era
- il pari merito, dopo la decisione del responsabile
