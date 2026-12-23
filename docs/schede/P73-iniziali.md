# [P73] `iniziali`

- **Agente:** claude — **Revisore:** codex
- **File:** `src/iniziali.py`, `tests/test_iniziali.py`
- **Prova della macchina:** tecnigrafo#1174, F3, scorta per le notti

## Che cosa

`iniziali(nome)`: le iniziali maiuscole delle parole di `nome` (separate da uno o più spazi), attaccate e senza punti; con una stringa vuota o di soli spazi restituisce `""`.

## Test richiesti

- `iniziali("Mario de Rossi") == "MDR"`, `iniziali("  ada   lovelace ") == "AL"`
- `iniziali("") == ""`
