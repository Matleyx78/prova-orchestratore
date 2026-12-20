# Macchina della catena

Il supervisore che porta avanti la catena degli agenti (Claude Code e Codex
CLI, con modello e impegno scelti e verificati) su una VM del responsabile,
guidato da un repository privato con runner self-hosted (tecnigrafo#1174;
gemella solid-space#476).

Nasce in `prova-orchestratore`, dove si prova (fasi F0–F3). Il repository
privato `macchina-catena` ne riceve una copia con
`copia-nel-privato.sh`: lì i workflow stanno in `.github/workflows/`, ed è
l'unico repository con i runner della VM.

- Guida delle prove, accessi, token: `docs/MACCHINA.md` di `prova-orchestratore`.
- Prove di guasto: `docs/macchina/F2-GUASTI.md` di `prova-orchestratore`.
- Test: `python3 -m unittest discover -s tests -t .` da questa cartella.

Il codice che gira sulla VM è la copia di sola lettura in
`/srv/macchina/codice`, messa da `installa`: nessun job esegue il codice di un
ramo.
