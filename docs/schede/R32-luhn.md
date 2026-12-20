# [R32] Riferimenti per `luhn_valid`

- **Agente:** claude — **Revisore:** codex
- **File:** solo `tests/verifica/` (casi e `in-attesa/R32.txt`)
- **Pacchetto:** [P32] (`src/luhn.luhn_valid`)
- **Prova della macchina:** tecnigrafo#1174, F1 catena 3

## Casi

Almeno sei casi, ricavati a mano con l'algoritmo della scheda di [P32] o da
fonti pubbliche (numeri di prova dei circuiti di pagamento), mai eseguendo il
programma: tre validi, due non validi, uno con caratteri non ammessi.
`"funzione": "src.luhn.luhn_valid"`, `"atteso": true|false`.
