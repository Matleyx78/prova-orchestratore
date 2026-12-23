# [P75] `orari`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/orari.py`, `tests/test_orari.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`somma_orari(a, b)`: la somma di due orari `"HH:MM"` (sempre due cifre, ore da 00 a 23, minuti da 00 a 59), come `"HH:MM"` e modulo 24 ore; un orario in un altro formato solleva `ValueError`.

## Test richiesti

- `somma_orari("01:30", "00:45") == "02:15"`, `somma_orari("23:30", "01:00") == "00:30"`, `somma_orari("12:00", "12:00") == "00:00"`
- `somma_orari("1:30", "00:10")`, `somma_orari("10:60", "00:00")` e `somma_orari("24:00", "00:00")` sollevano `ValueError`
