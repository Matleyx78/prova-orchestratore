# [P61] `temperature`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/temperature.py`, `tests/test_temperature.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`c_to_f(c)` e `f_to_c(f)`; una temperatura sotto lo zero assoluto (−273,15 °C) solleva `ValueError`.

## Test richiesti

- `c_to_f(100) == 212`, `f_to_c(32) == 0`
- `c_to_f(-300)` solleva `ValueError`
