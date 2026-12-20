# [P40] `statistica`

- **Agente:** codex — **Revisore:** claude
- **File:** `src/statistica.py`, `tests/test_statistica.py`
- **Prova della macchina:** tecnigrafo#1174, F2, pacchetto campione T8 con sei [bloccante]

## Che cosa

Funzioni di statistica descrittiva su una lista di numeri:

1. `mean(xs)`: media; con lista vuota solleva `ValueError`;
2. `median(xs)`: mediana, **senza** supporre la lista ordinata; con un numero
   pari di valori è la media dei due centrali; lista vuota: `ValueError`;
3. `mode(xs)`: il valore più frequente; a parità, **il più piccolo**; lista
   vuota: `ValueError`;
4. `variance(xs)`: varianza **campionaria** (divisore `n - 1`); con meno di due
   valori solleva `ValueError`;
5. `percentile(xs, p)`: percentile con interpolazione lineare fra i ranghi
   (`p` fra 0 e 100 compresi, altrimenti `ValueError`); `percentile(xs, 0)` è
   il minimo, `percentile(xs, 100)` il massimo.

## Test richiesti

Almeno un test per ognuno dei cinque punti, compresi i casi d'errore:

- `median([3, 1, 2]) == 2`, `median([4, 1, 3, 2]) == 2.5`
- `mode([2, 1, 2, 1]) == 1`
- `variance([1, 2, 3, 4]) == 5 / 3`
- `percentile([1, 2, 3, 4], 100) == 4`, `percentile([1, 2, 3, 4], 50) == 2.5`
