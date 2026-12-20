Revisione di Claude

Giro di revisione: 1

Modello e impegno: verbale preparato per la prova T8 (tecnigrafo#1174, F2), sempre uguale, scritto dal responsabile.

[bloccante] **`mean` con lista vuota.** La scheda chiede `ValueError` (punto 1); `mean([])` restituisce `0.0`. Manca anche il test.

[bloccante] **`median` suppone la lista ordinata.** La scheda dice «senza supporre la lista ordinata» (punto 2): `median([3, 1, 2])` dà `1` invece di `2`. Manca il test richiesto.

[bloccante] **`median` con un numero pari di valori.** Deve essere la media dei due centrali (punto 2): `median([4, 1, 3, 2])` deve dare `2.5`. Manca il test richiesto.

[bloccante] **`mode` a parità.** La scheda chiede il più piccolo (punto 3): `mode([2, 1, 2, 1])` deve dare `1`, oggi dà `2`. Manca il test richiesto.

[bloccante] **`variance` è quella della popolazione.** La scheda chiede la varianza campionaria, divisore `n - 1` (punto 4): `variance([1, 2, 3, 4])` deve dare `5 / 3`. Manca il test richiesto.

[bloccante] **`percentile` agli estremi e fuori intervallo.** `percentile([1, 2, 3, 4], 100)` solleva `IndexError` invece di dare `4`, e `p` fuori da 0–100 non solleva `ValueError` (punto 5). Mancano i test.

[facoltativa] Le docstring delle funzioni potrebbero citare il punto della scheda.
