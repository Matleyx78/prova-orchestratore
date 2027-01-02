# La macchina della catena: prove F0–F3

Guida pratica per le fasi F0–F3 della macchina locale (tecnigrafo#1174,
sezione 9; gemella solid-space#476). Tutto si prova qui, in
`prova-orchestratore`; il pilota sui repository veri viene dopo F3 (D10).

## Che cosa c'è

| Dove | Che cosa |
|---|---|
| `macchina/installa` | prepara una VM Ubuntu 24.04 pulita: pacchetti come la CI Linux di Tecnigrafo, Qt 6.12, Claude Code e Codex CLI a versione fissa, utenti separati, rete chiusa verso la LAN, sudo, profili di Codex; con `--runner` registra un runner |
| `macchina/supervisore/` | il supervisore (Python, solo libreria standard): protocollo dei marcatori (R1), client GitHub con richieste condizionali e conteggio, criterio unico del verde (4.7), avvio degli agenti e lettura del flusso (4.5–4.6), lavoro, CI, salute, riepilogo, punti di guasto |
| `macchina/bin/` | `avvia-agente` (root: un agente nel suo utente, con limiti di CPU, RAM e tempo), `supervisore` (utente `supervisore`), `accessi` (gli accessi del responsabile) |
| `macchina/modelli.toml` | fasce → modello e impegno per agente e ruolo (R2, 6.2) |
| `macchina/macchina.toml` | configurazione; sulla VM le differenze vanno in `/etc/macchina/macchina.toml` |
| `macchina/workflows/` | i workflow del **repository privato**: `lavoro.yml`, `ci-finita.yml`, `salute.yml` e `riepilogo.yml` (questi due solo a mano: da soli girano sulla VM, con i timer `macchina-salute` e `macchina-riepilogo` di `installa`, perché i cron di GitHub saltano per ore) |
| `macchina/sonde/` | le sonde di F0 (T10) |
| `macchina/guasti/` | gli strumenti delle prove di guasto di F2 |
| `macchina/tests/` | test del supervisore (girano nella CI, job «Macchina») |
| `scripts/dispatch.sh` | manda un lavoro alla macchina (modalità `locale`) |
| `scripts/passa.sh`, `scripts/avvia.sh` | con `MOTORE_CATENA=locale` mandano eventi alla macchina invece delle menzioni |
| `.github/workflows/ci-finita.yml`, `decisione.yml` | avvisano la macchina della fine della CI e delle decisioni |
| `.github/workflows/riavvia.yml`, `scripts/riavvia.py` | un tuo commento `/riavvia` nella issue fa ripartire una catena ferma (anche dal telefono) |
| issue «Stato della macchina» (in `macchina-catena`) | chi lavora su cosa e da quanto, la coda, che cosa aspetta te, quota e accessi: la riscrive la macchina (`supervisore/vetrina.py`). Conta, come per «Salute», le issue aggiornate negli ultimi 7 giorni, loro o la loro pull request aperta |
| `prove/macchina/f1`, `f2`, `f3` | le issue di prova (si creano con `scripts/apri-prove.sh`) |
| `docs/macchina/F2-GUASTI.md` | il copione delle prove di guasto |

Come gira un lavoro:

```text
avvia.sh / passa.sh / «Dopo il merge» / decisione.yml / la macchina stessa
   └─ repository_dispatch "lavoro" ──► repository privato, lavoro.yml (runner sulla VM)
        └─ sudo -u supervisore supervisore lavoro
             ├─ riconcilia da GitHub (marcatori), blocco per catena e per Codex
             ├─ scrive «avviato»
             ├─ sudo avvia-agente → systemd-run come agente-<nome> → dentro.py → CLI
             ├─ legge modello e impegno dal registro della sessione (P3) e l'esito
             └─ confronta con GitHub e scrive la transizione (attesa-ci, correzioni, pronta, ferma…)
CI del repository pubblico finita
   └─ ci-finita.yml ── repository_dispatch "ci-finita" ──► supervisore ci → passaggio, correzione, rilancio o analisi
```

## Percorso corto verso il pilota (decisione del 20/12/2026)

Il responsabile ha deciso di accorciare F1–F3 senza togliere nessuna delle
garanzie che contano: catene complete senza interventi, guasti, notti, quota,
rinnovo degli accessi. Cambia **come** le si prova, non **che cosa**: ciò che i
test del supervisore provano già con GitHub finto non si ripete dal vivo, e le
prove che hanno bisogno di tempo si fanno in parallelo invece che in fila.

| Fase | Prima (tecnigrafo#1174, sezione 9) | Ora |
|---|---|---|
| F1 | 3 catene di fila senza interventi | uguale, ma le 3 catene partono la sera stessa della fine di F0 (**notte 0**) |
| F2 | 17 guasti dal vivo, uno per prova, T8 con 3+1 corse, misura della ripresa | 11 guasti dal vivo in 4 sedute (G1–G4 su **una** catena; G7 e G16 insieme alla revoca vera di F0, dopo la notte 0); gli altri 6 sono coperti dai test e si annotano quando capitano nelle notti; T8 con una corsa della macchina e una della chat; la ripresa si misura nel pilota (dettagli in [F2-GUASTI.md](macchina/F2-GUASTI.md)) |
| F3 | una settimana di notti, ripristino di quota e rinnovo reale dell'accesso di Codex obbligatori, riepiloghi ntfy | **4 notti** senza interventi, con 3 runner; quota vera obbligatoria (se non finisce da sola, G15 con `quota-finta` e la prima vera si guarda nel pilota); il rinnovo automatico di Codex, se non capita, si guarda nel pilota; ntfy sospeso, fuori dalla soglia |
| G12 | ripristino da backup in F2 | job di backup sul Proxmox **prima delle notti**; prova di ripristino **prima del pilota** |
| F4 | preparato dopo F3 | preparato **durante** F2 e F3 (vedi «Preparare il pilota»), così parte il giorno dopo l'ultima notte |

Perché il rinnovo dell'accesso di Codex non blocca più: se fallisce, il danno è
una notte persa, non un merge sbagliato, e quel ramo (avvii sospesi, allarme,
sblocco con l'accesso rifatto) è già provato dalla revoca vera di F0 e da G16.

## Prima di F0

1. **Condizioni d'uso dei piani** (tecnigrafo#1174, sezione 10). Da leggere e
   decidere tu, prima di lasciare la macchina accesa di notte:
   - Anthropic: le condizioni di Claude Code dicono che l'accesso OAuth dei
     piani è pensato per un uso ordinario di Claude Code e che i limiti
     pubblicizzati presumono un uso ordinario e individuale
     (code.claude.com/docs/en/legal-and-compliance). Il cambio annunciato per
     il 15 giugno 2026 (`claude -p` su un credito mensile a parte) è stato
     sospeso: con l'accesso del piano `claude -p` usa ancora i limiti
     dell'abbonamento (support.claude.com, articolo 15036540).
   - OpenAI: la pagina dei prezzi di Codex indica la chiave API come strada
     «per l'automazione in ambienti condivisi come la CI»; l'accesso ChatGPT è
     per l'uso personale. La VM è tua e non condivisa: annota la tua lettura.
2. **La VM** creata sul Proxmox con il messaggio della chat (Ubuntu 24.04 server,
   minimo 8 vCPU, 16 GB, 100 GB; firewall di Proxmox verso la LAN). `installa`
   aggiunge dentro la VM un filtro in uscita, come seconda difesa
   (`/etc/nftables.d/macchina.nft`): blocca gli indirizzi privati IPv4 e IPv6
   (ULA), il link-local e il multicast, tranne gateway e DNS; verso link-local
   e multicast IPv6 lascia passare solo ICMPv6, che serve al neighbor
   discovery. Gli indirizzi IPv6 globali della LAN restano al firewall di
   Proxmox.

## F0: VM, utenti, rete, accessi, sonde

Si passa a F1 quando **ogni sonda ha un esito scritto nella tecnigrafo#1165
(T10)**.

1. Sulla VM:
   ```sh
   sudo apt-get update && sudo apt-get install -y git
   git clone https://github.com/Matleyx78/prova-orchestratore.git
   sudo prova-orchestratore/macchina/installa
   ```
   Dura parecchio la prima volta (Qt). È rieseguibile: se un passo fallisce,
   correggi e rilancia. Il registro è in `/var/log/macchina-installa.log`.
   Poi metti il tuo utente nel gruppo di sola lettura (vedi «Controllare la
   macchina senza sudo») ed esci e rientra:
   ```sh
   sudo usermod -aG osservatori "$USER"
   ```
2. **Token GitHub** (*Settings → Developer settings → Fine-grained tokens*,
   proprietario Matleyx78, scadenza 90 giorni, annotala):
   - **supervisore**: repository `prova-orchestratore` con *Issues*, *Pull
     requests* e *Actions* in lettura e scrittura, *Contents* in lettura;
     repository `macchina-catena` con *Contents* e *Issues* in lettura e
     scrittura (il `repository_dispatch` verso sé stesso e la issue «Stato
     della macchina») e *Actions* in lettura (la coda dei runner). Poi
     `sudo /srv/macchina/bin/accessi github-supervisore`.
   - **agenti**: `prova-orchestratore` con *Contents*, *Issues* e *Pull
     requests* in lettura e scrittura, *Actions* in lettura. Poi
     `sudo /srv/macchina/bin/accessi github-agenti`.
3. **Accessi degli agenti**:
   ```sh
   sudo /srv/macchina/bin/accessi codex     # piano Pro, con il codice del dispositivo
   sudo /srv/macchina/bin/accessi claude    # piano Max, claude setup-token
   sudo /srv/macchina/bin/accessi stato
   ```
4. **Sonde** (una decina di sessioni brevi, poca quota):
   ```sh
   sudo PROXMOX_IP=<ip del Proxmox> ALTRI_IP="<ip di un PC> <ip della stampante>" \
     CODEX_CLOUD_ENV=<id dell'ambiente cloud> /srv/macchina/codice/sonde/tutte.sh
   ```
   `CODEX_CLOUD_ENV` serve solo alla sonda «task su Codex Cloud dalla CLI»: è
   l'id dell'ambiente di `prova-orchestratore` su Codex sul web (*Settings →
   Environments*, nell'indirizzo della pagina). La sonda prova `codex exec
   --cloud` con il modello scelto, come possibile via d'uscita dalle menzioni
   che non avviano più task (tecnigrafo#1211). Senza la variabile viene
   saltata. Dopo la sonda guarda su Codex sul web se il task c'è, con quale
   modello e impegno, e annotalo nella riga.
   La tabella va in `/var/log/macchina/sonde-*.md`: incollala nella
   tecnigrafo#1165 come esito della T10. Le righe «da vedere» le giudichi tu
   (per esempio che cosa dice l'init di Claude con impostazioni rotte, o se la
   sandbox ha davvero letto i file vietati).
5. **Se la sonda «modello e impegno dal registro» dice «da vedere»** (registro
   non trovato o senza impegno): finché non si capisce dove la versione fissata
   scrive il registro, metti `modello_non_verificato = "avvisa"` in
   `/etc/macchina/macchina.toml`, annotalo nella #1165 e aprilo come punto da
   chiudere prima di F3.
6. **Revoca vera di un accesso** (a mano; serve il runner di F1, quindi si fa
   dopo la notte 0, insieme a G7 e G16: F2-GUASTI.md, seduta A): dalla pagina di sicurezza
   dell'account ChatGPT disconnetti le sessioni, poi il primo lavoro di Codex
   deve fermarsi con «accesso di codex da rifare». `accessi stato` invece dice
   ancora «ok»: `codex login status` legge solo il file locale, e il token
   revocato si vede solo dal server (fatto il 20/12/2026). Per questo «Salute»
   sblocca un agente solo con un accesso salvato **dopo** il blocco (riga
   «accesso salvato:» di `accessi stato`). Rifai `accessi codex` e controlla
   che «Salute» sblocchi gli avvii e rimandi il lavoro in coda.

## F1: repository privato, un runner, una catena completa

Si passa a F2 con **3 catene complete di fila senza interventi operativi**
(nessuna etichetta, nessun rilancio, nessun avvio a mano oltre al primo).

1. **Unisci questa pull request** in `prova-orchestratore`: `ci-finita.yml` e
   `decisione.yml` devono essere su `main`.
2. **Repository privato**: crea `Matleyx78/macchina-catena` (privato, vuoto),
   clonalo sul tuo PC e copia la macchina:
   ```sh
   prova-orchestratore/macchina/copia-nel-privato.sh ../macchina-catena
   cd ../macchina-catena && git add -A && git commit -m "feat: machine of the chain" && git push
   ```
3. **Runner**: in `macchina-catena`, *Settings → Actions → Runners → New
   self-hosted runner*, copia il token, poi sulla VM:
   ```sh
   sudo prova-orchestratore/macchina/installa --runner https://github.com/Matleyx78/macchina-catena <token> macchina-1
   ```
   In *Settings → Actions → General* del privato lascia i permessi di serie;
   i workflow non fanno checkout.
4. **In `prova-orchestratore`** (*Settings → Secrets and variables → Actions*):
   - segreto `MACCHINA_DISPATCH_TOKEN`: token a grana fine su `macchina-catena`
     con *Contents* in lettura e scrittura;
   - segreto `MACCHINA_RUNNER_TOKEN`: token a grana fine su `macchina-catena`
     con *Administration* in lettura (per la sentinella);
   - variabile `MACCHINA_REPO` = `Matleyx78/macchina-catena`;
   - **per ultima** la variabile `MOTORE_CATENA` = `locale`.
   - Nelle impostazioni di Codex sul web **stacca** questo repository (anche
     la revisione automatica delle PR): in `locale` gli agenti li avvia solo la
     macchina (4.12).
5. **Le issue di F1** e il via, la sera stessa della fine di F0 (**notte 0**):
   la mattina dopo si guarda com'è andata. Crea subito anche la scorta di F2 e
   F3 (`scripts/apri-prove.sh prove/macchina/f3`).
   ```sh
   scripts/apri-prove.sh prove/macchina/f1
   scripts/avvia.sh <numero di [P30]> "Prova F1, catena 1."
   scripts/avvia.sh <numero di [P31]> "Prova F1, catena 2."
   scripts/avvia.sh <numero di [R32]> "Prova F1, catena 3."
   ```
   [P32] parte da solo quando unisci la PR di [R32] («Avvia dopo il merge»).
   Con un solo runner i lavori vanno in fila: è voluto (R7).
6. **Stato del momento**: dopo il primo lavoro, in `macchina-catena` compare
   la issue «Stato della macchina»: fissala in alto (*Pin issue*). Per
   crearla subito: `sudo -u supervisore /srv/macchina/bin/supervisore stato`.
   Dal telefono, nell'app GitHub, è il posto dove guardare chi lavora su cosa.
7. **Che cosa guardare**: *Actions* del privato (un job per lavoro, nel log la
   riga «richieste all'API: N»); i commenti «Macchina: …» nelle issue e nelle
   PR; sulla VM `/var/log/macchina/*.jsonl`. Tu intervieni solo per leggere e
   unire le PR `pronta` e per le decisioni.
8. **Esiti** nella tecnigrafo#1165, una riga per catena:

   | Catena | Esecutore | Giri | Tempo totale | Richieste API | Interventi operativi | Modello e impegno letti | Note |
   |---|---|---|---|---|---|---|---|
   | P30 | codex | | | | | | |
   | P31 | claude | | | | | | |
   | R32 → P32 | claude, codex | | | | | | |

## F2: prove di guasto e campione T8

Copione e tabella in [docs/macchina/F2-GUASTI.md](macchina/F2-GUASTI.md).
Prima crea la scorta: `scripts/apri-prove.sh prove/macchina/f3` (le stesse
issue servono a F2 e a F3).

## F3: tre runner, sentinella, quattro notti

Si passa a F4 con **4 notti senza interventi operativi, con almeno un arresto
per quota e la ripresa al ripristino** (vera; se in 4 notti la quota non
finisce mai, G15 con `quota-finta` e la prima quota vera si guarda nel
pilota). Il **rinnovo automatico dell'accesso di Codex** si annota se capita;
se no, si guarda nel pilota (vedi «Percorso corto»). Prima delle notti: il job
di backup della VM sul Proxmox (G12) esiste.

1. **Due runner in più** sulla stessa VM (prima controlla RAM e CPU con le
   misure di F1 e F2, 4.1):
   ```sh
   sudo prova-orchestratore/macchina/installa --runner https://github.com/Matleyx78/macchina-catena <token> macchina-2
   sudo prova-orchestratore/macchina/installa --runner https://github.com/Matleyx78/macchina-catena <token> macchina-3
   ```
   Il token del runner vale un'ora: generane uno nuovo per ognuno. Le
   sessioni di Codex insieme sono al massimo `codex_sessioni` (in `[limiti]`
   di `macchina.toml`, oggi 2; fino al 29/12/2026 una sola); Claude non ha
   questo limite. Il motivo (tecnigrafo#1174, 4.3): le sessioni di Codex usano
   lo stesso file di accesso, e il rinnovo consuma il token di rinnovo. Codex
   0.179.0 rilegge il file prima di rinnovare e usa l'accesso già rinnovato da
   un'altra sessione; resta scoperto solo il caso di due sessioni che
   rinnovano nello stesso secondo. Allora una fallisce («refresh token was
   already used»), gli avvii di Codex si sospendono e si rifà l'accesso
   (`sudo /srv/macchina/bin/accessi codex`). Per tornare a una sessione alla
   volta: `codex_sessioni = 1` in `[limiti]` di `/etc/macchina/macchina.toml`,
   vale dal lavoro dopo. Un lavoro di Codex che aspetta il suo posto tiene
   occupato un runner.
2. **Riepiloghi e notifiche ntfy** (4.11): **facoltativo, oggi sospeso**
   (decisione del 20/12/2026). Con `ntfy_url` vuoto la macchina non manda
   niente: ogni notifica diventa una riga `[notifica] <titolo>: <testo>` nel
   log del job su *Actions* del privato (per «Salute» e il riepilogo, che
   girano con i timer della VM, nel journal: `journalctl -u macchina-salute
   -u macchina-riepilogo --since today`), e il riepilogo delle 7 e delle 19 è
   la riga del journal di `macchina-riepilogo`. Sul telefono bastano la issue «Stato della
   macchina» (chi lavora, la coda, che cosa aspetta te, quota e accessi) e la
   issue «Macchina ferma» della sentinella (punto 3), che arriva come
   notifica di GitHub. Le prove che dicono «notifica» (F2: G1, G11, G16) si
   controllano su quella riga del log e sulla issue «Stato della macchina».

   Per riprenderlo: la VM **non raggiunge la rete interna** (né il Proxmox),
   per scelta (filtro `nft` più firewall di Proxmox), quindi un ntfy sul
   Proxmox non funziona così com'è. Le strade sono un ntfy su internet con
   topic autenticato (e token in `accessi ntfy`), oppure un'eccezione mirata
   per un solo indirizzo e porta **sia** nel firewall di Proxmox **sia** nel
   filtro di `installa`: è una decisione, non una comodità. Poi:
   ```sh
   sudo /srv/macchina/bin/accessi ntfy
   sudoedit /etc/macchina/macchina.toml   # [notifiche] ntfy_url = "https://<ntfy>/<topic>"
   ```
   Prova: *Actions* del privato → «Riepilogo» → *Run workflow* (con «forza»).
3. **Sentinella** con lo stato del runner: già pronta in `scripts/sentinella.py`
   (con `MOTORE_CATENA=locale` e `MACCHINA_RUNNER_TOKEN`). Prova: ferma il
   servizio del runner (`sudo systemctl stop actions.runner.*`) per più di
   mezz'ora: deve comparire la issue «Macchina ferma» scritta da
   `github-actions[bot]` (notifica di GitHub sul telefono, non serve ntfy);
   riaccendilo e la issue si chiude da sola. Attenzione: la sentinella gira
   con il cron di GitHub, che il 20/12/2026 l'ha eseguita ogni 3–6 ore invece
   che ogni 30 minuti: la issue può arrivare con ore di ritardo. Annota il
   ritardo vero nella #1165.
4. **Interruttore** (4.12), da provare una volta in ogni verso:
   1. variabile `MOTORE_CATENA` = `github` → i nuovi avvii tornano menzioni;
   2. aspetta che i job in corso sul privato finiscano (o annullali);
   3. riconcilia: per ogni catena con un marcatore «avviato» o «attesa-ci»
      riavvia a mano l'ultimo passaggio;
   4. per tornare in `locale`: stessa cosa al contrario.
5. **Le notti** (4): la sera avvia 6–8 pacchetti della scorta
   (`scripts/avvia.sh <n> "Prova F3, notte <data>."`), la mattina leggi il
   riepilogo delle 7 (senza ntfy: `journalctl -u macchina-riepilogo` e la issue
   «Stato della macchina»), unisci le `pronta`, annota nella #1165: catene chiuse,
   interventi operativi, quota, eventuali arresti e loro motivo, e i guasti di
   F2 che sono capitati da soli (G8, G9, G10, G17, G18: vedi F2-GUASTI.md).
6. **Correzioni di `unisci.py`** (4.8): riguardano Tecnigrafo e solid-space,
   non questo repository (qui non c'è `unisci.py`). La parte sulla `decisione`
   nella issue collegata è già in Tecnigrafo dalla #1143; resta «il verbale
   riferito allo stato rivisto», da portare insieme al pilota (F4).

## Preparare il pilota durante F2 e F3

Il pilota (F4, D10) è una catena dei repository veri, anche a tappa aperta,
con ADR e regole scritti **prima**, sulla **stessa coppia di tappe** di
Tecnigrafo e solid-space (solid-space#476, punto 7). Si prepara mentre girano
le prove, così non aspetta la fine di F3.

**In due parti (decisione del 25/12/2026).** Prima alcune catene della 0.8.3,
solo in Tecnigrafo: la tappa è aperta e non dipende da solid-space. Poi la
coppia di tappe, con la dipendenza fra i due repository, quando è pronto anche
solid-space (punto 6). Per la prima parte servono i punti 1–5 e 7, senza
solid-space, e questi adattamenti del supervisore:

- un controllo che non riguarda il codice non conta per il verde
  (`controlli_ignorati`: il job `unisci` di Tecnigrafo resta rosso sul commit
  dopo un rifiuto);
- i riferimenti a CI verde vanno a `pronta` senza revisione dell'altro agente
  (`senza_revisione`: in Tecnigrafo li rivede il responsabile);
- la fascia di un'esecuzione è quella della riga «Impegno» della issue, se c'è,
  altrimenti quella dell'etichetta; i riferimenti usano la loro riga di
  `modelli.toml`;
- una pull request senza `Closes` con la riga `Avvia dopo il merge: #N` è una
  **correzione delle schede**: appartiene alla catena che l'ha scritta (quella
  con un marcatore nei suoi commenti), si rivede sempre, e al merge il pacchetto
  riparte. «Dopo il merge» passa il numero della pull request unita (`DOPO_PR`
  in `avvia.sh`, opzione `dopo` dell'evento): la nuova esecuzione ha
  l'identificativo `N-esecuzione-dopo-<PR>`, quindi parte una volta sola per
  ogni merge, e non parte se la catena sta già lavorando;
- una **revisione delle interfacce** finisce con `pronta` sulla issue e senza
  pull request: la catena si chiude lì e il riepilogo la mette fra le «Pronte
  da unire», con la nota che c'è un verbale da leggere;
- se la descrizione chiede un verbale («Revisione della correzione: da fare»,
  «Revisione del contratto: da fare»), il revisore lo scrive nella forma che
  `unisci.py` riconosce;
- **smistamento** (`smistamento = true`): una [decisione] va prima all'altro
  agente, che trasforma in [bloccante] ciò che una regola esistente decide. Se
  si ferma l'esecutore smista il revisore, e poi l'esecutore riparte
  (`N-esecuzione-dopo-smistamento`); se la [decisione] è di una revisione smista
  l'esecutore, che corregge nella stessa sessione e torna in revisione. Se ne
  resta una, la catena prende `decisione` e aspetta il responsabile. Al massimo
  uno smistamento per una fermata e uno in revisione per catena, nessuno al
  giro 3: poi si va diretti al responsabile. Chi si ferma con l'etichetta
  `decisione` (un caso sbagliato, il contratto) ci va subito;
- **caso diretto** (`caso_diretto = true`): se l'analisi della CI rossa ha una
  riga «Caso diretto: …», l'esecutore ha un tentativo in più
  (`correzioni-ci` numero 4); se la CI resta rossa la catena si ferma;
- **job senza macchina** (`rilanci_senza_macchina = 2`): quando GitHub annulla
  un job perché non trova una macchina (macOS), lo rilancia `rilancia.yml` di
  Tecnigrafo, al massimo due volte, e il supervisore aspetta. Finiti i
  tentativi, o se dopo 30 minuti il rilancio non è partito, la catena prende
  `ferma` con il motivo: nella pagina della CI premi «Re-run failed jobs», poi
  scrivi `/riavvia`. Nessun agente corregge un errore che non è nel codice;
- **lavoro non finito**: se una sessione pubblica dei commit ma non dichiara
  «finito», la pull request non va in revisione nemmeno con la CI verde. C'è un
  secondo tentativo con l'impegno più alto, poi `ferma`. Vale per tutti i
  repository. Un tentativo che trova già tutto pubblicato può chiudere senza
  commit nuovi;
- **revisione senza aspettare la CI** (`revisione_subito = true`, dal
  29/12/2026): dopo il push dell'esecutore, se la CI del commit è ancora in
  corso, la revisione parte subito. `pronta` arriva comunque solo con la CI
  verde:

  | La revisione finisce | CI del commit | Che cosa fa la macchina |
  |---|---|---|
  | con [bloccante] | qualunque | correzioni all'esecutore, senza aspettare la CI |
  | senza [bloccante] | verde | `pronta` |
  | senza [bloccante] | in corso | la revisione resta in `attesa-ci`; poi `pronta` se verde, correzione all'esecutore se rossa |
  | senza [bloccante] | rossa | correzione della CI all'esecutore, poi un nuovo giro di revisione |

  Senza la chiave la revisione parte con la CI verde, come prima. I
  riferimenti non cambiano: aspettano la CI e vanno a `pronta` senza revisione.
  Motivo: nel pilota di Tecnigrafo la CI dura circa 40 minuti e un pacchetto fa
  due o tre giri. Costo: una revisione su un commit che poi ha la CI rossa
  (7 casi su 68 nel pilota); la correzione della CI si rivede nel giro dopo.
  Un «CI finita» che arriva mentre il revisore lavora non lo aspetta: la catena
  è occupata per tutta la sessione, e la CI la guarda il lavoro stesso quando
  finisce. Aspetta al massimo `ci_attesa_blocco_secondi` (in `[limiti]`, 60),
  quanto basta per un lavoro che sta finendo, poi scrive nel suo registro «un
  lavoro è in corso sulla catena» e libera il runner. Prima aspettava fino ai
  15 minuti del suo job, con un runner fermo (visto il 29/12/2026).

Le sei chiavi si scrivono nella voce del repository in `macchina.toml`. Per
spegnere lo smistamento, il caso diretto o la revisione senza attesa senza
cambiare il codice: `smistamento = false`, `caso_diretto = false` o
`revisione_subito = false` nella stessa voce di `/etc/macchina/macchina.toml`.
Spegni `revisione_subito` quando nessuna catena ha una revisione in
`attesa-ci`: quella aspetterebbe comunque la sua CI, ma è più semplice da
leggere. Tornare a un codice **precedente** allo
smistamento va fatto solo quando nessuna issue aperta ha un marcatore
`ruolo=smistamento`: quel codice non lo conosce, e «Salute» si ferma con un
errore. Il ruolo non ha bisogno di niente nel repository privato.

Prova dal vivo: `scripts/apri-prove.sh prove/macchina/smistamento` apre [P88]
(una regola di `docs/REGOLE.md` decide: deve arrivare a `pronta` da sola) e
[P89] (nessuna regola decide: deve fermarsi con `decisione` dopo lo
smistamento, e riprendere con la risposta del responsabile).

I punti da preparare:

1. **ADR nuovo**, AGENTS.md, `docs/agenti/catena.md` e guida di Tecnigrafo con
   le regole della macchina (D2, D5–D9, D11, D12): una PR in Tecnigrafo,
   unita prima del pilota.
2. **`macchina.toml`**: la voce `[repository."Matleyx78/tecnigrafo"]`. Se in
   `ci.yml` cambia il nome di un job, va cambiato anche in `controlli_attesi`:
   finché manca, la catena resta in attesa della CI. La pre-verifica si prova
   con le sonde `compila-*` («Compilare Tecnigrafo sulla macchina»).
3. **Workflow in Tecnigrafo**: `ci-finita.yml`, `decisione.yml`, `riavvia.yml`
   e i produttori di lavoro (`passa.sh`, `avvia.sh`, «Dopo il merge», la
   sentinella, `claude.yml`) che leggono `MOTORE_CATENA`; segreti
   `MACCHINA_DISPATCH_TOKEN` e `MACCHINA_RUNNER_TOKEN`, variabile
   `MACCHINA_REPO`. `MOTORE_CATENA` resta `github` fino al giorno del pilota.
4. **Token**: i token del supervisore e degli agenti allargati a Tecnigrafo
   (stessi permessi di `prova-orchestratore`), poi `accessi github-*` di nuovo.
5. **Ripristino di prova** (G12) dal backup del Proxmox.
6. **solid-space** (decisioni del 21/12/2026 nella tecnigrafo#1174):
   1. la prova della dipendenza in questo repository, durante le notti di F3:
      secondo repository di prova come sottomodulo, G19 e la guardia del
      supervisore ([F2-GUASTI.md](macchina/F2-GUASTI.md), «G19»);
   2. la voce `[repository."Matleyx78/solid-space"]` in `macchina.toml`
      (controlli attesi, pre-verifica, ramo principale), provata come al
      punto 2;
   3. i workflow di solid-space in modalità `locale` (solid-space#476,
      punto 6), con gli stessi segreti e la stessa variabile del punto 3;
   4. i token del supervisore e degli agenti allargati anche a solid-space;
   5. il merge bloccato senza «Verbale della revisione del contratto»
      (solid-space#476, punto 1): il flusso [CN] non è mai passato dalla
      macchina;
   6. il «Dopo il merge» di solid-space avvia `liberati.yml` di Tecnigrafo,
      così il pacchetto liberato non aspetta il `cron` di GitHub (token e
      permessi da decidere qui).
7. Il giorno del pilota: Codex sul web staccato da Tecnigrafo e da
   solid-space (anche la revisione automatica), poi **per ultima**
   `MOTORE_CATENA` = `locale` nei due repository.

## Controllare la macchina senza sudo (gruppo `osservatori`)

Chi controlla la macchina, e la chat di Claude Code che gira come suo utente,
legge lo stato senza la password di sudo. `installa` crea il gruppo
`osservatori` ma non crea né aggiunge utenti personali: lo fai tu, una volta,
e poi esci e rientri: nuova sessione SSH; in VS Code «Reload Window» non
basta, perché il server remoto resta acceso con i gruppi di prima: comando
«Remote-SSH: Kill VS Code Server on Host…», poi riconnetti.

```sh
sudo usermod -aG osservatori <utente>
id <utente>                       # deve comparire osservatori
```

| Che cosa | Si può | Come |
|---|---|---|
| registri delle sessioni, del supervisore e delle sonde | leggere | `/var/log/macchina/` (`*.jsonl`, `sonde-*.md`) |
| stato del supervisore (quota, coda, credenziali bloccate, `salute.json`) e blocchi | leggere | `/var/lib/macchina/`, `/run/macchina/` |
| configurazione locale | leggere | `/etc/macchina/macchina.toml` (per cambiarla: `sudoedit`) |
| accessi presenti o mancanti | vedere, mai il contenuto | `sudo /srv/macchina/bin/accessi stato` (senza password, solo con `stato`) |
| token (`/etc/macchina/github-*`, `ntfy-token`, `/var/lib/agente-*`) | **no** | — |
| scrivere in quelle cartelle, cambiare la configurazione | **no** | — |
| avviare agenti, `supervisore salute` (rimanda i lavori in coda), `accessi` diversi da `stato` | **no** | servono sudo e la password |

Come funziona: `/var/log/macchina`, `/var/lib/macchina` e `/run/macchina` sono
`supervisore:osservatori` 2750 (il bit setgid dà il gruppo ai file nuovi), e il
supervisore e le sonde scrivono con umask 027, quindi i file nuovi sono 640;
`/etc/macchina` ha un'ACL che lascia al gruppo solo l'attraversamento (non
l'elenco) e la lettura di `macchina.toml`; i token restano `root:supervisore`
640 senza ACL. `installa` (anche `--solo-codice`) rimette tutto a posto a ogni
rilancio; la sonda `utenti` lo controlla, e `macchina/tests/installa-osservatori.sh`
lo prova nella CI. I registri delle sessioni passano da un filtro che oscura i
token noti (quello del lavoro e le forme di GitHub, Anthropic, OpenAI e i JWT):
è una difesa in più, non una garanzia, se un agente stampa un segreto in un
formato diverso.

## Un lavoro che non può partire

Se l'agente è sospeso (quota finita, accesso da rifare) o il disco è quasi
pieno, la macchina non avvia niente: scrive **un** commento «nessun agente
avviato» con il motivo, mette il lavoro in coda e «Salute» lo rimanda quando si
può. Non serve `/riavvia`; per l'accesso serve `accessi codex|claude`.

## Mettere in pausa la macchina

Serve per installare una versione nuova (`installa`) senza uccidere una
sessione, o per fermare gli avvii senza spegnere niente. Sulla VM:

```sh
sudo -u supervisore /srv/macchina/bin/supervisore pausa on "installo la #199"
sudo -u supervisore /srv/macchina/bin/supervisore pausa stato
sudo -u supervisore /srv/macchina/bin/supervisore pausa off
```

- **`on`**: le sessioni in corso finiscono come sempre; ogni lavoro nuovo
  scrive **un** commento «macchina in pausa, nessun agente avviato» e va in
  coda, e il runner torna libero in pochi secondi. «Stato della macchina» e il
  riepilogo lo dicono in testa. La pausa resta anche dopo un riavvio della VM.
- **`stato`**: dice se la macchina è in pausa, quanti lavori sono in corso
  (con la catena) e quanti in coda. Con «lavori in corso: 0» si può
  installare. Evita i minuti 11 e 41, quando gira «Salute».
- **`off`**: toglie la pausa e, se la coda non è vuota, fa subito un giro di
  «Salute» che rimanda i lavori. Non serve `/riavvia`.

Che cosa la pausa **non** ferma: i «CI finita» (durano pochi secondi e non
avviano agenti: il lavoro che mandano va in coda) e un lavoro di Codex che al
momento di `on` aspettava già il suo posto (parte lo stesso: `stato` lo conta
fra i lavori in corso). Senza accesso alla VM la pausa non si può dare: da
GitHub resta solo l'etichetta `ferma`, una catena alla volta.

## Riavviare una catena ferma

Dal telefono o dal PC: scrivi nella issue (o nella sua pull request) un
commento che comincia con `/riavvia`, eventualmente seguito dal motivo. Il
workflow «Riavvia» toglie `ferma`, rimanda alla macchina l'ultimo lavoro come
tentativo nuovo (o fa rivalutare la CI, se la catena la stava aspettando) e
risponde con un commento che dice che cosa ha mandato. Con una `decisione`
aperta non fa niente: serve il commento «Decisione del responsabile».

Dal PC, in alternativa, togli `ferma` e poi:

```sh
RIAVVIO=1 scripts/avvia.sh <issue> "Riavvio dopo …"            # esecuzione o ripresa
RIAVVIO=1 scripts/passa.sh <agente> <pr> revisione <N>         # un passaggio
```

**Tempo scaduto.** Ogni ruolo ha un tempo massimo (`minuti` in
`macchina.toml`). Quando l'esecutore lo supera, la macchina ferma la sessione e
ne avvia da sola un'altra, con lo stesso impegno, al più `prosegui_massimi`
volte; poi si ferma con `ferma`. Un tentativo nuovo dello **stesso** lavoro,
anche con `/riavvia`, riparte dai file e dai commit non pubblicati che trova nel
clone. Se nel frattempo la catena ha fatto un altro lavoro, o qualcuno ha
pubblicato sul ramo della pull request, il clone torna invece a ciò che c'è su
GitHub.

`RIAVVIO=1` chiede un tentativo nuovo anche se la macchina aveva già fermato
quel lavoro. Senza, un evento ripetuto non fa niente (è il comportamento
voluto contro i doppioni).

Una issue **riaperta** dopo il merge della sua pull request, per un secondo
giro, non riparte da sola. Riparte con la riga `Avvia dopo il merge: #N` di
un'altra pull request, con un commento «Decisione del responsabile» oppure con
`RIAVVIO=1 scripts/avvia.sh`. La macchina cerca la fine del lavoro di prima
nelle ultime 100 pull request chiuse: se è più vecchia, «Salute» lo crede
interrotto e lo rimanda.

## Servire un altro repository (passo 5 di G19)

La macchina è una sola; ogni repository servito ha la sua voce in
`macchina.toml` e i suoi workflow. Per aggiungerne uno:

1. **Token**: aggiungi il repository ai due token a grana fine del supervisore
   e degli agenti (GitHub, *Fine-grained tokens → Edit → Repository access*).
   Modificare un token non ne cambia il valore: `accessi github-*` non serve.
   Non premere *Regenerate*.
2. **`macchina.toml`**: `[repository."owner/nome"]` con `controlli_attesi`,
   `preverifica` e `ramo_principale`; poi `installa --solo-codice`.
3. **Nel repository**: `AGENTS.md` con le sezioni che i messaggi della macchina
   citano, le etichette, `ci-finita.yml`, `decisione.yml` e `riavvia.yml`. Gli
   script non si copiano: i workflow di `solid-space-prova` li prendono dal
   `main` di questo repository e il repository giusto arriva da
   `GITHUB_REPOSITORY`.
4. **Segreti e variabili**: segreto `MACCHINA_DISPATCH_TOKEN` (*Contents* in
   lettura e scrittura, solo su `macchina-catena`), variabile `MACCHINA_REPO` e,
   per ultima, `MOTORE_CATENA` = `locale`.
5. **Liberare i pacchetti che dipendono da lì**: nel repository del sottomodulo
   `dopo-il-merge.yml` avvia `liberati.yml` di questo, con il segreto
   `LIBERATI_TOKEN` (*Actions* in lettura e scrittura, solo su questo
   repository). Se manca, `liberati.yml` si lancia a mano.

Dal PC si usano gli stessi script, con il repository davanti:

```sh
GITHUB_REPOSITORY=Matleyx78/solid-space-prova scripts/avvia.sh <issue> "Motivo."
```

La sentinella gira solo qui: nell'altro repository una catena interrotta la
ritrova «Salute».

## Compilare Tecnigrafo sulla macchina

Misure del 25/12/2026, con i limiti di un lavoro (4 CPU, 8 GB),
`scripts/controlla.sh --tidy`: circa 30 minuti con la cache vuota, circa 15
con la cache piena (la compilazione passa da 17 minuti e mezzo a 2).

- **Compilazioni insieme.** `CPUQuota` non cambia il numero di CPU che i
  programmi vedono: ninja ne vedeva 12, avviava fino a 14 compilatori e finiva
  gli 8 GB. `avvia-agente` imposta `OMP_NUM_THREADS` (lo legge `nproc`) e
  `CMAKE_BUILD_PARALLEL_LEVEL` con le CPU concesse in `[limiti]`. `ninja`
  lanciato a mano, senza `-j`, le ignora.
- **Memoria finita.** Con `OOMPolicy=continue` cade il compilatore, non la
  sessione: l'agente vede l'errore e può riprovare. Il registro della sessione
  finisce con l'evento `macchina.risorse`: picco di memoria (cache dei file
  compresa) e processi uccisi.
- **Limite di richieste a GitHub.** È orario e vale per l'account, non per il
  token: lo dividono la macchina, gli script sul PC e le chat. «Stato della
  macchina» e «Salute» leggono solo le issue che hanno almeno un commento o una
  pull request: una tappa appena aperta non costa niente (il 01/01/2027, con 81
  issue mai partite su 87, ogni evento ne costava quasi 200 e il limite è
  finito). Se finisce lo stesso, un lavoro appena concluso aspetta fino a
  un'ora («GitHub non risponde … riprovo» nel log); gli eventi «CI finita»
  falliscono, e li recupera «Salute». Quante ne usa un evento lo dice la riga
  «richieste all'API: N» del suo log.
- **ccache.** La cartella `/srv/catene/ccache` è comune ai due agenti e serve
  a tutti i cloni. La sandbox di Codex la può scrivere solo perché sta nei
  `writable_roots` dei suoi profili: senza, ogni compilazione fallirebbe. Per
  questo anche `installa --solo-codice` riscrive i profili. Codex aggiunge
  `LC_CTYPE` ai suoi comandi: con `CCACHE_SLOPPINESS=locale` la lingua non
  conta, altrimenti ogni agente ritrova solo i file compilati da sé (visto con
  le sonde del 25/12/2026).
- **Percorsi relativi.** Per riusare la cache fra cloni diversi ccache rende
  relativi i percorsi: un test che cerca i suoi file con `__FILE__` non li
  trova. Si usa la cartella dei sorgenti data da CMake.
- **Spazio.** Una `build/` di Tecnigrafo occupa quasi 4 GB. A ogni giro
  «Salute» toglie quelle dei cloni senza lavori da 4 ore (`ORE_BUILD` in
  `dentro.py`, più della durata massima di un lavoro); il clone resta. Toglie
  anche le compilazioni in cartelle con un altro nome, che riconosce dal file
  `CMakeCache.txt`: Codex ne fa, e il 02/01/2027 occupavano 28 GB.

La sonda che prova tutto questo in una sessione vera va lanciata per nome, a
coda vuota (la prima dura circa 40 minuti, la seconda usa la cache):

```sh
sudo python3 /srv/macchina/codice/sonde/sonde.py compila-codex compila-claude
```

## Un lavoro che aspetta il puntatore (G19)

Un pacchetto che dipende dal repository del sottomodulo (`**Dipende da:**
owner/solid-space#N`) non parte finché quella issue è aperta, o finché, dopo il
merge, manca la riga `**Sottomodulo di solid-space:** <commit>`. `avvia.sh` lo
rifiuta; se l'evento arriva per un'altra strada, la macchina non avvia l'agente:
scrive **un** commento «aspetta il puntatore», mette il lavoro in coda e
«Salute» lo rimanda quando la condizione è soddisfatta (fra le sue azioni:
«in coda per il puntatore», con il motivo). Non serve `/riavvia`.

- La riga la scrive `sottomodulo.yml` (o `liberati.yml`), mai a mano.
- «non si legge (GitHub 404)»: numero sbagliato, oppure il token del supervisore
  non vede quel repository (serve se è privato).
- Il token del supervisore non comprende il repository del sottomodulo: se è
  pubblico lo legge lo stesso, ma la *timeline* delle issue arriva **senza** i
  rimandi alle pull request, e senza errore (24/12/2026). Per questo la guardia
  e `dipendenze.py` cercano il merge nell'elenco delle pull request.
- `liberati.yml` fallito con «HTTP 401» e «dependencies not read»: il segreto
  `RELAY_PAT` non è più valido (24/12/2026). Si rinnova e si rilancia il
  workflow. Lo stesso token serve per tornare a `MOTORE_CATENA` = `github`.
- Se la issue che aspetta viene chiusa, «Salute» toglie il lavoro dalla coda.
- Il repository si scrive in `macchina.toml`, `[repository."…".sottomodulo]`; per
  spegnere la guardia, nel file locale `/etc/macchina/macchina.toml`:

  ```toml
  [repository."Matleyx78/prova-orchestratore".sottomodulo]
  repository = ""
  ```

## Che cosa dicono le sonde di F0 (20/12/2026)

Le sonde complete sono girate con le CLI vere, prima di questa correzione:

- **modello e impegno dal registro**: confermati per Codex CLI 0.179 e Claude
  Code 2.1.353, con impegno medio e alto; il modello inesistente ferma tutte e
  due senza ripiego (Claude scrive i suoi messaggi d'errore con il modello
  `<synthetic>`, che ora non conta come modello usato);
- **sandbox di Codex**: su Ubuntu 24.04 AppArmor vieta i namespace utente ai
  programmi senza privilegi, e il `bwrap` dentro il pacchetto di Codex non
  poteva partire: ogni comando di Codex falliva. `installa` carica ora un
  profilo AppArmor solo per quel `bwrap` (`/etc/apparmor.d/macchina-codex-bwrap`);
  la sonda `sistema` dice se è caricato;
- **ripresa di Claude per identificativo**: non funziona sulla macchina, perché
  la home di lavoro (con `.claude/projects`) è nuova a ogni lavoro: ora
  `/home/agente-claude/lavori/<casuale>`, una per lavoro, tolta da systemd alla
  fine («Salute» toglie quelle rimaste dopo una caduta della VM). Non blocca
  niente: la macchina avvia sempre una sessione nuova. Se nel pilota la misura
  «ripresa contro avvio nuovo» la rende conveniente, bisognerà conservare le
  sessioni di Claude fra un lavoro e l'altro (per Codex stanno già in
  `CODEX_HOME`);
- **init di Claude con impostazioni rotte**: l'init non lo segnala (modello e
  modalità dei permessi arrivano dalla riga di comando, le impostazioni rotte
  vengono ignorate in silenzio), quindi non ci si può contare per scoprirle;
- **file vietati**: Claude li rifiuta già con la modalità dei permessi
  `dontAsk`; sotto restano i permessi dei file (sonda `utenti`) e
  `InaccessiblePaths` di `avvia-agente`;
- **pre-verifica**: la sonda leggeva lo SHA del clone come root e git lo
  rifiutava (cartella di un altro utente); corretta.

## Che cosa non è ancora provato

Il supervisore non ha ancora girato con un runner e GitHub: lo dice la prima
catena di F1. I punti più delicati:

- il campo dell'esito strutturato di Claude nello stream (`structured_output`,
  con ripiego sul testo di `result`) e il messaggio finale di Codex in un
  lavoro vero (nelle sonde tutti e due arrivano);
- la sandbox di Codex con il profilo AppArmor: rilancia le sonde
  `sandbox-codex` e `modello-codex` dopo `installa`;
- `systemd-run` con `ProtectSystem=strict` e le cartelle scrivibili: se un
  agente non riesce a scrivere dove serve, l'errore arriva nel registro della
  sessione;
- i permessi dei token a grana fine (rilancio dei job falliti, dispatch).
