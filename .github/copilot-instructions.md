# Istruzioni per Copilot

Le regole complete sono in `AGENTS.md`: leggilo per primo e seguilo alla
lettera. Qui ci sono solo i punti che il cloud agent di Copilot deve curare in
più (tecnigrafo#1165, prova T9).

## Pull request

- Scrivi la pull request **in italiano**: titolo e descrizione. Codice,
  commenti e messaggi di commit restano in inglese.
- La descrizione contiene `Closes #N`, con il numero della issue che ti è
  stata assegnata o indicata nel prompt.
- Copia nella descrizione le righe che la issue chiede (per esempio
  «Modello e impegno dichiarati: …» e «Inizio del lavoro (UTC): …»).
- Niente commit vuoti come «Initial plan»: ogni commit cambia file e segue
  Conventional Commits, con la riga `Assisted-by: GitHub Copilot`.
- Alla fine, con il lavoro completo, segna la pull request come **pronta per
  la revisione** (non lasciarla in bozza).

## Etichette, commenti e CI

- Se puoi usare `gh` (con un token che lo permette), segui `AGENTS.md`:
  `AA-Presa in carico` all'inizio, `pronta` o il passaggio alla fine, CI
  attesa con `scripts/ci-attendi.sh`.
- Se non puoi (permessi del tuo token, rete), **non fermarti**: fai il
  lavoro, e scrivi in fondo alla descrizione della pull request, sotto
  «Passi di AGENTS.md non eseguiti», che cosa non hai potuto fare e perché.
- Prima di finire esegui in locale
  `python3 -m unittest discover -s tests -t .` e riporta l'esito nella
  descrizione.
