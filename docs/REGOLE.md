# Regole comuni alle funzioni di `src/`

Valgono per ogni pacchetto, anche quando la sua scheda non le ripete. Chi
smista una [decisione] (AGENTS.md, «Smistamento») le controlla prima di
lasciarla al responsabile.

1. **Raccolta vuota.** Una funzione che calcola un valore da una raccolta di
   numeri (una media, un massimo, un indice) solleva `ValueError` se la raccolta
   è vuota. Non restituisce `None`, `0` o `nan`. Esempio: `media([])` solleva
   `ValueError`.
2. **Ingressi non modificati.** Una funzione non modifica le liste che riceve.
