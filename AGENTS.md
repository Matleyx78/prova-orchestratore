# Istruzioni per agenti IA

Repository di prova. Le regole sono una versione ridotta di quelle di
Tecnigrafo: servono a vedere se un agente avviato da GitHub le segue da solo.

## Per prima cosa: prendi in carico

Su una issue o pull request che esiste già, **subito**, prima di modificare:

1. Se c'è già l'etichetta `AA-Presa in carico`, ci lavora un altro agente: non
   toccarla e scrivilo in un commento.
2. Una issue deve portare la **tua** etichetta (`agente:claude` o
   `agente:codex`); altrimenti non iniziare e scrivilo in un commento.
3. Aggiungi `AA-Presa in carico` e commenta "Presa in carico da <nome
   dell'agente>".
4. Togli l'etichetta quando hai finito, o se ti fermi prima.
5. Se c'è l'etichetta `avvia-da-chat`, toglila: vuol dire che il responsabile
   ti ha avviato dalla chat, con il messaggio pronto scritto da
   `scripts/da-chat.sh`.

```sh
gh api repos/Matleyx78/prova-orchestratore/issues/<numero>/labels -f "labels[]=AA-Presa in carico"
gh api -X DELETE "repos/Matleyx78/prova-orchestratore/issues/<numero>/labels/AA-Presa%20in%20carico"
```

## Avviato dalla macchina

Se il messaggio dice che ti ha avviato la **macchina della catena**
(tecnigrafo#1174; nell'ambiente c'è `CATENA_LAVORO=1`), valgono queste
differenze, e tutto il resto di questo file resta uguale:

- **niente passaggi**: non usare `scripts/passa.sh` (non fa niente) e non
  scrivere menzioni. Il passaggio lo fa la macchina, dal tuo esito e da GitHub;
- **niente attesa della CI**: niente `scripts/ci-attendi.sh`. Prima di ogni
  `git push` esegui la pre-verifica che il messaggio indica, e pubblica solo se
  passa (salvo che tocchi solo documenti o casi di riferimento);
- presa in carico, etichette, verbali e «Fermarsi per una decisione» come
  sempre, salvo quando il messaggio dice **smistamento attivo**: allora vale
  «Smistamento»;
- alla fine rispondi **solo** con l'esito strutturato (JSON) che il messaggio
  chiede, con lo SHA completo dell'ultimo commit pubblicato.

## Lavoro

- Fai solo ciò che chiede la issue, nei file che il suo tipo permette ("Tipi di
  issue").
- Ogni funzione nuova ha almeno un test in `tests/`.
- Prova in locale con `python3 -m unittest discover -s tests -t .`.
- Codice, commenti e messaggi di commit in inglese; pull request in italiano.
- Conventional Commits, con la riga `Assisted-by: <nome dello strumento>`.
- La pull request ha `Closes #N` nella descrizione e indica strumento, modello
  e impegno (se non lo sai, «impegno non noto»).

## Tipi di issue

Il tipo si riconosce dal titolo e dall'etichetta. La scheda, se c'è, sta in
`docs/schede/` e fa fede.

| Titolo | Etichetta | Che cosa fa l'esecutore | File che può toccare |
|---|---|---|---|
| `[PN]` | `pacchetto` | codice e test | `src/`, `tests/` tranne `tests/verifica/casi/`; può togliere righe dai file di `tests/verifica/in-attesa/`; `third_party/solid-space` solo come dice «Sottomodulo» |
| `[RN]` | `riferimenti` | casi di riferimento per un pacchetto | solo `tests/verifica/` |
| `[CN]` | `contratto` | corregge il contratto di `kernel/` secondo la decisione | solo `kernel/` |
| `[IN]` | `revisione-interfacce` | verbale sulle schede, **senza pull request** | nessuno (dopo una decisione: solo `docs/schede/`) |

### Pacchetto (`[PN]`)

- Usa `kernel/` solo per ciò che dicono le sue docstring (il **contratto**), e
  non modificarlo mai. Se ti serve qualcosa che il contratto non dice, è un
  **buco del contratto**: vedi «Buco nel contratto».
- Se la scheda ha casi di riferimento in `tests/verifica/in-attesa/`, togli le
  loro righe: i casi devono passare. Non toccare mai i casi.

### Sottomodulo

`third_party/solid-space` è un sottomodulo: non modificare mai i suoi file.
Se la issue ha la riga `**Sottomodulo di solid-space:** <commit>`, il pacchetto
usa codice arrivato con quel commit. Sposta tu il sottomodulo, nella stessa
pull request, a **quel** commit:

```sh
git -C third_party/solid-space fetch origin
git -C third_party/solid-space checkout <commit>
git add third_party/solid-space
```

Senza la riga non spostarlo, e non scriverla tu: se ti serve e manca, fermati
(«Fermarsi per una decisione»). Nel codice importa prima `src.solid_space`, che
rende importabili i pacchetti del sottomodulo.

### Riferimenti (`[RN]`)

- Scrivi i casi in `tests/verifica/casi/`, un file JSON per caso (formato in
  `tests/test_verifica.py`), ricavando i valori **da calcoli o da fonti
  pubbliche, mai eseguendo il programma**.
- Se la funzione non esiste ancora, elenca i casi in
  `tests/verifica/in-attesa/<RN>.txt`, una riga per caso:
  `<file del caso> #<issue del pacchetto>`.
- Se la funzione esiste già e un tuo caso fallisce, rifai il valore dalle
  fonti. Se le fonti confermano il tuo valore, **può essere un errore del
  programma: non adattare il caso**. Fermati («Fermarsi per una decisione»)
  con il caso, il valore atteso e quello che dà il programma.
- Nella descrizione della pull request scrivi la riga
  `Avvia dopo il merge: #<issue del pacchetto>`: al merge il pacchetto parte
  da solo.

### Buco nel contratto

Se il contratto di `kernel/` non dice ciò che ti serve, non indovinarlo e non
scrivere tu la funzione:

1. apri una issue `[CN] <funzione>: <che cosa manca>` con le etichette
   `contratto` e `decisione` e l'etichetta `agente:` **dell'altro agente**, con
   il problema, le scelte possibili e la riga per riprendere (con il nome
   dell'altro agente, senza chiocciola);
2. sulla tua issue: «Fermarsi per una decisione», con un rimando alla issue del
   contratto; se hai lavoro non pubblicato, pubblica il ramo **senza** pull
   request e scrivi il nome del ramo.

### Contratto (`[CN]`)

Dopo la decisione: una pull request che tocca solo `kernel/`, con in testa alla
descrizione **Revisione del contratto: da fare**, la decisione applicata,
`Closes #<CN>` e `Avvia dopo il merge: #<pacchetto sospeso>`. Poi il passaggio
in revisione. Il revisore scrive come commento il **verbale della revisione del
contratto** con le classi di sempre; un buco nuovo è una [decisione]: non
sceglie lui.

### Revisione delle interfacce (`[IN]`)

Leggi le schede indicate e il contratto che usano. Scrivi nella issue **un
solo** commento «Verbale della revisione delle interfacce», con per ogni scheda
le segnalazioni classificate. Nessuna pull request, nessun commit.

- Almeno una [decisione]: «Fermarsi per una decisione» sulla issue.
- Altrimenti: etichetta `pronta` sulla issue.

Alla ripresa dopo la decisione l'esecutore applica le decisioni alle schede in
**una** pull request che tocca solo `docs/schede/`, con in testa
**Revisione della correzione: da fare** e `Closes #<IN>`, e la passa in
revisione. Il revisore controlla solo le regole nuove o corrette (valgono anche
al contrario? e al limite esatto?) e non sceglie: un buco nuovo è una
[decisione].

## Quando fermarsi

1. Apri la pull request e aspetta la CI con **un solo comando che blocca**,
   `scripts/ci-attendi.sh <numero della pull request>`. Tieni l'etichetta.
2. Se un controllo fallisce, correggi sullo stesso ramo, pubblica e aspetta di
   nuovo; dopo tre tentativi fermati e scrivi nella pull request che cosa hai
   visto.
3. Con tutto verde togli l'etichetta, scrivi un riepilogo nella pull request e
   **termina**, dopo il passaggio in revisione qui sotto.

## Ruoli

Su ogni issue lavorano due agenti:

- l'**esecutore** è quello dell'etichetta `agente:…` della issue: realizza la
  issue e poi corregge;
- il **revisore** è **l'altro** (`claude` se l'esecutore è `codex`, e
  viceversa): rivede, e non fa mai commit sulla pull request.

I passaggi dall'uno all'altro si fanno **solo** con `scripts/passa.sh`, mai
scrivendo a mano `@claude` o `@codex` (nemmeno in un esempio o fra apici): ogni menzione avvia una sessione, e lo
script scrive il testo giusto con l'identità del responsabile, l'unica a cui
gli agenti rispondono.

```sh
scripts/passa.sh <claude|codex> <numero della pull request> revisione <N>
scripts/passa.sh <claude|codex> <numero della pull request> correzioni <N>
scripts/passa.sh <claude|codex> <numero della pull request> analisi
```

Nella pull request e nei commenti scrivi il modello e l'impegno con cui sei
stato avviato; se non li sai, «modello e impegno non noti».

## Passaggio in revisione (esecutore)

Quando hai finito una pull request di lavoro, come **ultima cosa prima di
terminare**:

- CI verde: `scripts/passa.sh <revisore> <numero> revisione 1`;
- CI ancora rossa dopo tre tentativi:
  `scripts/passa.sh <revisore> <numero> analisi`.

## Fermarsi per una decisione

Chiunque tu sia, esecutore o revisore, ti fermi per una decisione quando:

- un caso della issue è sbagliato (per esempio un valore atteso che contraddice
  la descrizione): **non correggerlo e non adattare il codice al caso
  sbagliato**;
- manca un'informazione che né la issue né AGENTS.md danno;
- in revisione, c'è una segnalazione **[decisione]** o si arriva al giro 3 con
  delle [bloccante] ancora aperte.

Allora:

1. aggiungi l'etichetta `decisione` alla issue e, se c'è, alla pull request;
2. scrivi **un solo** commento (nella pull request se c'è, altrimenti nella
   issue) che comincia con «Serve una decisione del responsabile», con il
   problema, le scelte possibili e, come ultima riga, quella da copiare con il
   **tuo** nome, **senza la chiocciola** (una menzione vera avvierebbe subito
   un agente), e **dove** scriverla: «Per riprendere scrivi **nella issue
   #<numero>**, con @ davanti: `<tuo nome> Decisione del responsabile: …`».
   Il posto è sempre la **issue**, anche se ti sei fermato in una pull request:
   su una pull request la menzione di Codex avvia la sua revisione automatica
   invece di un lavoro;
3. se il commento è nella pull request, scrivi nella issue «Serve una decisione
   del responsabile: vedi la pull request #<numero>»;
4. togli `AA-Presa in carico` e termina, senza aspettare la CI.

## Smistamento

Vale solo se ti ha avviato la macchina e il messaggio lo dice. Prima di
arrivare al responsabile, una [decisione] la controlla l'altro agente contro le
regole che esistono già: la issue, la scheda, questo file e
[docs/REGOLE.md](docs/REGOLE.md).

**Chi si ferma** (l'esecutore su un'informazione che manca, o il revisore con
una segnalazione [decisione]) scrive il suo commento con ogni punto su una riga
che comincia con **[decisione]**, **non** mette l'etichetta `decisione`, toglie
`AA-Presa in carico` e termina con esito «decisione». Un caso sbagliato, un
buco del contratto e il giro 3 vanno invece diretti: «Fermarsi per una
decisione», con l'etichetta.

**Chi smista** prende in carico e lascia **un solo** commento che comincia con
«Smistamento di <nome dell'agente>», con ogni punto su una riga che comincia
con la sua classe:

- **[bloccante]** se una regola esistente lo decide: cita la regola e scrivi
  l'esempio risolto;
- **[decisione]** se nessuna regola lo decide;
- **[facoltativa]** se non c'è niente da cambiare.

Poi, in quest'ordine:

- resta almeno una [decisione]: «Fermarsi per una decisione», punti 1–4, con
  il tuo commento come quello del punto 2. La riga da copiare porta il nome
  dell'**esecutore**, chiunque tu sia;
- altrimenti, **se sei l'esecutore**: correggi subito le [bloccante] nate dallo
  smistamento e quelle del giro, come in «Correzioni (esecutore)»;
- altrimenti, **se sei il revisore**: non cambi file e non fai commit.
  L'esecutore lo fa ripartire la macchina.

Togli `AA-Presa in carico` e termina.

## Ripresa dopo una decisione

Il responsabile riprende con un commento nella issue che comincia con
`@<tuo nome> Decisione del responsabile:`. Se ti eri fermato in una pull
request, lavori lì: la issue è solo il posto da cui riparti. Prendi in carico, togli `decisione`
dalla issue e dalla pull request, e poi:

- **se eri l'esecutore**: continua il lavoro applicando la decisione, fino al
  passaggio in revisione (o a una nuova decisione). Se c'è stato uno
  smistamento, applica anche le sue [bloccante] e quelle del giro;
- **se eri il revisore**: scrivi **un solo** commento che comincia con «Ripresa
  dopo la decisione (giro N)», dove N è il giro che si era fermato (senza
  scrivere «Giro di revisione:»: non è un giro nuovo), con ogni modifica che la
  decisione chiede come **[bloccante]** e le [bloccante] di quel giro ancora
  aperte. Se ce n'è almeno una: `scripts/passa.sh <esecutore> <numero>
  correzioni <N>`; altrimenti aggiungi l'etichetta `pronta`. Togli
  `AA-Presa in carico` e fermati.

## Revisione (revisore)

La richiesta può arrivare nella issue che la pull request chiude: lavori
comunque sulla **pull request** indicata, e lì vanno presa in carico, commento
ed etichette.

Prendi in carico la pull request e lascia **un solo commento** che comincia con
«Revisione di <nome dell'agente>», con la riga «Giro di revisione: N». N è il
numero dei commenti della pull request che contengono «Giro di revisione:», più
uno. Dal giro 2 rivedi **solo i commit di correzione** (se non ce ne sono, le
correzioni che l'esecutore descrive nel suo commento) e le segnalazioni del
giro prima.

Ogni segnalazione comincia con la sua classe:

- **[bloccante]**: la issue non è soddisfatta, un test manca o è sbagliato, una
  regola di AGENTS.md è violata. La risposta è già nella issue o in AGENTS.md;
- **[decisione]**: serve una scelta che né la issue né AGENTS.md fanno;
- **[facoltativa]**: un miglioramento non richiesto.

Alla fine, in quest'ordine:

- almeno una [decisione], o [bloccante] al giro 3 (scrivi «Fermato dopo tre
  giri»): «Fermarsi per una decisione»;
- [bloccante] ai giri 1 o 2: `scripts/passa.sh <esecutore> <numero>
  correzioni <N>`;
- altrimenti (solo [facoltativa] o nessuna segnalazione): etichetta `pronta`.

Poi togli `AA-Presa in carico` e fermati. Non fare commit.

## Analisi di una CI rossa (revisore)

Prendi in carico, leggi gli errori della CI e il codice, lascia **un solo
commento** che comincia con «Analisi di <nome dell'agente>» con la causa
probabile e la correzione che suggerisci, togli l'etichetta e fermati. Non
fare commit.

**Caso diretto** (solo se ti ha avviato la macchina e il messaggio lo dice). Se
causa e correzione stanno solo nei file del pacchetto, non cambiano una scheda,
una regola, il contratto o un caso di riferimento, e la strada è **una sola**,
scrivi nel commento anche una riga che comincia con «Caso diretto:» e il
motivo: l'esecutore applica l'analisi, per un tentativo. Altrimenti non
scrivere quella riga: decide il responsabile.

## Correzioni (esecutore)

Prendi in carico, lavora sul ramo della pull request
(`gh pr checkout <numero>`), correggi solo le **[bloccante]** del giro indicato
e, se c'è, del commento «Ripresa dopo la decisione» di quel giro (le
[facoltativa] e le [decisione] non si toccano). Una [bloccante] fuori dal
codice (titolo o descrizione della pull request, etichette) si corregge
**senza commit**, nemmeno vuoto: scrivi nel commento che cosa hai cambiato.
Aspetta la CI come sopra,
rispondi con un commento che dice cosa hai corretto, togli l'etichetta e, come
ultima cosa, `scripts/passa.sh <revisore> <numero> revisione <N+1>`.
