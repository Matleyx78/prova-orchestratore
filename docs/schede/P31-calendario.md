# [P31] `calendario`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/calendario.py`, `tests/test_calendario.py`
- **Prova della macchina:** tecnigrafo#1174, F1, catena 2 (esecutore Claude)

## Che cosa

Due funzioni del calendario gregoriano:

1. `is_leap(year: int) -> bool`: bisestile se divisibile per 4, tranne i secoli,
   che lo sono solo se divisibili per 400;
2. `days_in_month(year: int, month: int) -> int`: giorni del mese; con `month`
   fuori da 1–12 solleva `ValueError`.

## Test richiesti

- `is_leap(2024)`, `is_leap(2000)` veri; `is_leap(1900)`, `is_leap(2023)` falsi
- `days_in_month(2024, 2) == 29`, `days_in_month(2023, 2) == 28`, `days_in_month(2023, 11) == 30`
- `days_in_month(2023, 13)` e `days_in_month(2023, 0)` sollevano `ValueError`
