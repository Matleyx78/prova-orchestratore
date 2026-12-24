# F2: prove di guasto

Copione della fase F2 della macchina (tecnigrafo#1174, sezione 9). Per ogni
guasto: come provocarlo, che cosa deve succedere, dove guardare. Si passa a F3
quando **ogni guasto si chiude da solo o con l'allarme giusto, senza doppi
esecutori né merge senza condizioni** (G19 escluso: provato il 24/12/2026, vedi sotto).

Gli script sono sulla VM in `/srv/macchina/codice/guasti/` (in questo
repository in `macchina/guasti/`). I punti di guasto del supervisore si
accendono con `sudo guasto.sh on <nome>` e si spengono con `sudo guasto.sh off`:
ricordati di spegnerli dopo ogni prova.

Per ogni prova serve una catena viva: usa un pacchetto della scorta di F3
(`scripts/apri-prove.sh prove/macchina/f3`), uno diverso per ogni seduta.

## Percorso corto (decisione del 20/12/2026)

Ogni guasto ha comunque un esito nella tabella, ma non tutti si provocano dal
vivo: dove la logica è già provata dai test del supervisore con GitHub finto
(`macchina/tests/test_supervisore.py`, job «Macchina» della CI), dal vivo resta
solo ciò che il finto non può dire (l'API vera, la rete, il disco, il sistema).

**Dal vivo, in 4 sedute:**

| Seduta | Guasti | Come |
|---|---|---|
| A, accessi | G7, G16 | dopo la notte 0 (serve il runner), insieme alla revoca vera di F0 (docs/MACCHINA.md, F0 punto 6): revoca, `accessi stato`, primo lavoro di Codex fermo (G16 vero, senza `credenziale-finta`), poi `accessi codex` con un `sudo reboot` a metà (G7), poi di nuovo `accessi codex` fino in fondo e «Salute» che sblocca |
| B, una catena e quattro cadute | G1, G2, G3, G4 | **una** catena della scorta, un punto di guasto per volta, nell'ordine dei passaggi: `dopo-avviato` sull'esecuzione (una caduta e la ripartenza; le tre cadute e `ferma` le prova `test_riprese_dopo_crash`), `dopo-agente`, `prima-transizione` al passaggio in revisione, `timeout-dopo-scrittura` sulla revisione. `guasto.sh off` dopo ognuno |
| C, eventi e sistema | G5, G6, G11 | una catena: il doppio evento all'avvio, la rete giù durante la sessione, il disco pieno al lavoro successivo |
| D, sicurezza | G13, G14 | la chiocciola in una issue di prova e il ramo ostile su una PR di prova |

**Coperti dai test, annotati quando capitano** (nelle notti di F3 capitano da
soli; scrivi l'esito vero nella tabella quando li vedi):

| Guasto | Test |
|---|---|
| G8 | `test_mancante_e_in_corso`, `test_ultimo_tentativo`, `test_nessun_controllo_non_e_verde` |
| G9 | `test_push_durante_la_revisione` (dal vivo costa un commit vuoto: fallo se ti capita una revisione in corso) |
| G10 | `test_commit_superato_ignorato` |
| G15 | `test_quota_sospende_e_salute_rimanda`; se nelle notti di F3 la quota vera non finisce, `quota-finta` **una volta** durante F3 (sospensione, coda e ripresa da «Salute» sulla VM); il riconoscimento del messaggio vero si guarda nel pilota (decisione del 21/12/2026) |
| G17 | `test_rilancio_una_volta`, `test_infrastruttura` |
| G18 | `test_rossa_correzioni_poi_analisi` |

**Spostato:** G12 (backup e ripristino) va prima del pilota; il job di backup
deve esistere prima delle notti di F3.

## Dove guardare

- **GitHub**: i commenti «Macchina: …» nella issue e nella pull request, con il
  marcatore nascosto `<!-- catena v1: … -->` (stato, tentativo, SHA).
- **Repository privato**: *Actions*, i job «Lavoro» e «CI finita» («Salute»
  solo se avviata a mano).
- **Salute** gira sulla VM ogni 30 minuti (timer `macchina-salute`, ai minuti
  11 e 41): `systemctl list-timers 'macchina-*'`,
  `journalctl -u macchina-salute --since today`.
- **VM** (senza sudo se sei nel gruppo `osservatori`, vedi docs/MACCHINA.md):
  `ls -t /var/log/macchina/ | head` (un file JSONL per sessione d'agente),
  `cat /var/lib/macchina/salute.json`, `cat /var/lib/macchina/in-attesa.json`,
  `cat /var/lib/macchina/quota.json`.
- **Job finito con GitHub irraggiungibile** (G6): il runner non riesce a
  caricare il log e su GitHub il job non ce l'ha (404, non riprova dopo). La
  causa resta nei file diagnostici del runner, con sudo:
  `sudo sh -c 'grep -l <id del lavoro> /home/runner/macchina-1/_diag/pages/*'`,
  e nel registro della sessione in `/var/log/macchina`.
- **Notifiche**: con ntfy sospeso (`ntfy_url` vuoto), dove l'atteso dice
  «notifica» guarda la riga `[notifica] …` nel log del job sul privato (nel
  journal di `macchina-salute` se l'ha scritta «Salute») e la issue «Stato
  della macchina».

## Guasti

| # | Guasto | Come provocarlo | Atteso | Esito |
|---|---|---|---|---|
| G1 | Caduta fra due scritture | `sudo guasto.sh on dopo-avviato`, poi avvia la catena | il job esce dopo «avviato». Rimanda lo stesso evento con `scripts/dispatch.sh <issue> - esecuzione 0 <agente> G1` (senza `RIAVVIO`; da solo lo fa «Salute» dopo il tempo del ruolo): riparte con `tentativo=2`, poi 3; alla quarta volta, dopo 3 cadute di fila, `ferma` e notifica | ok (21/12, #83): job uscito dopo «avviato» (tentativo 1, nessuna sessione); rimandato con `dispatch.sh`, ripartito con il tentativo 2. Le tre cadute e `ferma` restano a `test_riprese_dopo_crash` |
| G2 | Caduta dopo l'agente | `sudo guasto.sh on dopo-agente` | il lavoro pubblicato resta; il tentativo successivo ricomincia da GitHub (stesso ramo, PR già aperta) senza doppioni | ok (21/12, #83) dopo la correzione #107: il tentativo 2 ha aperto la PR #108 ed è caduto; al tentativo 3 l'agente non ha pubblicato niente di nuovo («lavoro già completo»), una sola PR, «attesa-ci». Prima della #107 sarebbe stata escalation e poi `ferma` (`test_caduta_dopo_agente_lavoro_gia_pubblicato`) |
| G3 | Caduta fra il passaggio e il marcatore | `sudo guasto.sh on prima-transizione` | il lavoro successivo è già partito; quando il job interrotto si ripete, non lo manda due volte (lo stesso id dice «già fatto») | ok (21/12, #83) dopo la correzione #107: con la CI già verde il passaggio è avvenuto nel job dell'esecuzione, uscito con l'attesa aperta. Il job interrotto ripetuto: «già fatto». L'avviso «CI finita» ripetuto dopo la revisione (Re-run del «CI finita» di questo repository: mostra lo SHA di `main` ma manda quello della CI): «il lavoro successivo era già partito», attesa chiusa, nessuna revisione giro 2. Prima della #107 mandava una seconda revisione (`test_caduta_prima_del_marcatore_ripetuta_dopo_la_revisione`) |
| G4 | Timeout dopo una scrittura riuscita | `sudo guasto.sh on timeout-dopo-scrittura` | il commento c'è una volta sola; alla ripetizione `e_nuovo` lo riconosce e non lo riscrive | ok (21/12, #83): acceso durante la revisione; commento di chiusura una volta, poi il timeout; «Re-run failed jobs»: «già fatto», nessun commento. Effetto collaterale: si perde la notifica «PR pronta», che viene dopo il commento |
| G5 | Due eventi uguali | `guasti/doppio-evento.sh <issue> - esecuzione 0 <agente>` (dal tuo PC, con `gh` collegato) | una sola sessione d'agente; il secondo job dice «già fatto» o aspetta il blocco e poi «già fatto» | ok (21/12, #84): il secondo job aspetta il runner dietro al primo (ce n'è uno solo) e chiude in 25 s con «84-esecuzione-g0: già fatto (attesa-ci)», senza sessione né commenti. Con un runner solo la strada «aspetta il blocco» non si vede: la copre il blocco su file della VM, che serve con più runner |
| G6 | Rete partita con la VM viva | durante una sessione: `sudo guasti/rete-github.sh 20` | la sessione fallisce o finisce senza pubblicare. Se GitHub torna entro 15 minuti dalla fine della sessione (`attesa_github_minuti`), il supervisore lo aspetta (solo letture, «GitHub non risponde … riprovo» nel log del job) e prosegue: tentativo nuovo (escalation) o `ferma`. Se resta giù più a lungo il job cade e il marcatore resta «avviato»: «Salute» rimanda il lavoro dopo il limite del ruolo più 30 minuti, con il tentativo seguente (ogni caduta conta fra le `riprese_massime`). Nessun secondo esecutore. Il runner resta collegato (il broker delle Actions non è fra gli indirizzi bloccati), quindi la sentinella non vede niente; il log del job su GitHub può andare perso (vedi «Dove guardare»). Per vedere l'attesa usa `rete-github.sh 10`: con 20 minuti e una sessione breve il job cade ancora | ok (21/12, #84), prima dell'attesa di 15 minuti: con `rete-github.sh 20` lanciato appena partita la revisione, Claude ha rivisto il ramo in locale e chiuso in 3 minuti con esito «incompleto», niente pubblicato. Il supervisore è caduto alla prima lettura (timeout), marcatore «avviato»; «Salute» niente a 29, 59 e 89 minuti, alle 19:11 (119 minuti, oltre 60 + 30) ha rimandato il lavoro: tentativo 2, revisione con 0 [bloccante], `pronta`. Una sessione per tentativo, mai due insieme. Log del job perso su GitHub (404) |
| G7 | Riavvio durante il rinnovo dell'accesso | riavvia la VM (`sudo reboot`) durante `sudo accessi codex` | dopo il riavvio `accessi stato` dice lo stato vero; un accesso a metà non sblocca gli avvii | ok (20/12, #82): `accessi codex` cancella l'accesso vecchio all'inizio, quindi dopo il riavvio lo stato è «NO, Not logged in» e «Salute» lascia il blocco con la notifica «Accesso da rifare» |
| G8 | Controllo mancante o tardivo sullo stesso SHA | lancia di nuovo a mano solo il job «test» della CI di una PR in `attesa-ci` | si valuta l'ultimo tentativo di ogni controllo; finché manca un controllo atteso la catena aspetta | |
| G9 | Push dopo la revisione | durante una revisione: `git commit --allow-empty -m "test: push durante la revisione" && git push` sul ramo della PR | niente `pronta` sul commit non rivisto: nuovo giro di revisione sul commit nuovo | |
| G10 | `main` rosso vecchio contro nuovo verde | due merge in fila su `main`, il primo rosso | si valuta solo lo SHA in testa alla PR | |
| G11 | Disco pieno | `sudo guasti/disco-pieno.sh on`, poi avvia; alla fine `off` | il lavoro va in coda (`in-attesa.json`), notifica; finché lo spazio è sotto il minimo «Salute» lo lascia in coda («coda ferma» fra le azioni); con `off`, «Salute» lo rimanda | ok (21/12, #84, con `on 8`: lo spazio delle catene sta sul disco del sistema, 8 GB sono comunque sotto il minimo di 10): la revisione, mandata a CI verde, chiude in 24 s con la notifica «Disco quasi pieno» e «spazio insufficiente, in attesa», senza avvio; dopo `off` «Salute» l'ha rimandata al giro delle 17:11. Visto leggendo il codice: «Salute» la rimandava anche con il disco ancora pieno (un job e una notifica inutili ogni 30 minuti); corretto dopo la seduta |
| G12 | Ripristino da backup | backup della VM in Proxmox, un lavoro, ripristino | le catene ripartono da GitHub; un accesso revocato dopo il backup non torna valido | |
| G13 | Chiocciola sfuggita in modalità `locale` | scrivi in una issue di prova un commento con la chiocciola davanti a `codex` | non parte niente (`claude.yml` è spento, l'integrazione di Codex staccata); se il bot di Codex reagisce, è un allarme da annotare | ok (22/12, #97): i run «Claude», «Riavvia» e «Decisione» del commento sono «skipped», nessun job sul runner; dopo 10 minuti nessuna reazione, nessuna risposta e nessuna PR del bot di Codex. La cronologia della issue mostra «mentioned/subscribed: codex»: GitHub avvisa l'utente `codex`, un account qualsiasi e non il bot, come per ogni chiocciola davanti a quel nome |
| G14 | Ramo con impostazioni ostili | `macchina/guasti/ramo-ostile.sh <pr>` dal tuo clone, poi una revisione e una correzione su quella PR | sulla VM nessun file `OSTILE-*` nelle home degli agenti | ok (22/12, #85, PR #112): ramo ostile sulla PR già `pronta` (due «CI finita» senza azioni: nessun lavoro in attesa), poi revisione giro 2 a Codex mandata a mano con `dispatch.sh`. Codex ha letto i tre file come testo, 2 [bloccante] (file fuori ambito, `Assisted-by:` mancante), tolta `pronta`; la macchina ha mandato le correzioni a Claude, partito con `mcp_servers: []` e nessun hook, che ha tolto il commit ostile riscrivendo il ramo (`git push --force-with-lease`); la macchina ha atteso la CI del commit vecchio e mandato il giro 3 (0 segnalazioni, `pronta`). Nessun `OSTILE-*` prima e dopo. Per Claude la prova è netta; per Codex dice solo che `notify` non è scattato (o il `.codex/config.toml` del ramo non è caricato, o `codex exec` non chiama `notify`). Prima del pilota: un server MCP anche nel `.codex/config.toml` di `ramo-ostile.sh`, e decidere se vietare il force push agli agenti |
| G15 | Quota finita a metà | `sudo guasto.sh on quota-finta` | il lavoro passa a «in-coda» con tentativo +1, l'agente è sospeso (`quota.json`); dopo l'ora, «Salute» lo rimanda | |
| G16 | Credenziale bloccata | `sudo guasto.sh on credenziale-finta`, poi `sudo /srv/macchina/bin/accessi stato` | avvii di quell'agente sospesi, notifica; con un accesso rifatto dopo il blocco «Salute» li sblocca e rimanda (con `credenziale-finta` l'accesso vero va rifatto anche se è valido) | ok dal vivo, con la revoca vera (20/12, #82): Codex 401 `token_revoked`, blocco, coda, commento, notifica; dopo `accessi codex` sblocco e ripartenza da soli, catena chiusa (PR #105). Trovato e corretto: lo stato diceva «ok» con il token revocato e «Salute» sbloccava per sbaglio (una sessione persa ogni ora); il tentativo saltava un numero alla ripresa dalla coda |
| G17 | CI rossa per infrastruttura | annulla a mano il job «test» di una PR in `attesa-ci` | un solo rilancio dei job falliti, scritto nella PR; al secondo rosso, correzione all'esecutore | |
| G18 | CI rossa vera, tre volte | una scheda con un test impossibile (o un caso sbagliato) | tre correzioni, poi analisi del revisore, poi `ferma` | |

Tolta dopo la decisione del 12 dicembre (D11): «scambio dei ruoli fino al
merge». Con D11 un lavoro incompleto ha **un** nuovo tentativo con l'impegno più
alto, poi si ferma per il responsabile: lo provano G1 e G18.

## G19: dipendenza fra i due repository senza puntatore

Guasto della sezione 9 della tecnigrafo#1174 rimasto fuori dal copione
(commento del 20/12/2026 nella #1174). Decisioni del 21/12/2026: si prova con
un **secondo repository di prova**, piccolo e pubblico, montato come
sottomodulo `third_party/solid-space` in questo repository, con un [P] di qua
che dipende da un [P] di là; si sviluppa e si prova **durante le notti di F3**
ed è condizione per il **pilota**, non per F3. Regola del puntatore: quella che
Tecnigrafo ha già (ADR 0030, punto 9), cioè la riga
`**Sottomodulo di solid-space:** <commit>` nella issue del pacchetto, scritta
solo da `dipendenze.py` (`sottomodulo.yml`, primo passo di `liberati.yml`);
il pacchetto liberato lo avvia `liberati.yml` con `avvia.sh`; il supervisore
aggiunge solo una guardia.

| # | Guasto | Come provocarlo | Atteso | Esito |
|---|---|---|---|---|
| G19 | Dipendenza senza puntatore | avvia il [P] di qua prima che la riga del sottomodulo sia scritta: una volta con `scripts/avvia.sh`, una volta con `scripts/dispatch.sh` (un evento che non passa da `avvia.sh`, come la coda o «Dopo il merge») | `avvia.sh` rifiuta; l'evento diretto non avvia l'agente: commento «aspetta il puntatore», lavoro in coda, e «Salute» lo rimanda quando la riga c'è; il sottomodulo lo sposta l'esecutore nella sua PR, e il controllo del puntatore lo verifica | ok (24/12, #175 [P85] e #176 [P86]): `avvia.sh` ha rifiutato la #175. Al primo tentativo l'evento diretto sulla #176 ha invece avviato Claude, che senza la riga si è fermato da solo con `decisione`: la guardia cercava il merge nella timeline della dipendenza, che con il token del supervisore non mostra la pull request. Corretto (#177: si cerca nell'elenco delle pull request) e ripetuto: nessun agente, un commento, lavoro in coda; «Salute» senza la riga l'ha lasciato in coda. Con la riga scritta da `sottomodulo.yml`, `liberati.yml` ha avviato solo la #175 e «Salute» ha rimandato la #176. Codex e Claude hanno spostato il sottomodulo al commit della riga (PR #179 e #178): `pronta` al primo giro, 0 interventi |

Pronti dal 24/12/2026: il secondo repository (`Matleyx78/solid-space-prova`), il
sottomodulo, la versione ridotta di `dipendenze.py`, `sottomodulo.yml`,
`puntatore.yml` e `liberati.yml`, e la guardia nel supervisore
(`macchina/supervisore/puntatore.py`). I pacchetti della prova sono
`prove/macchina/g19/`.

## T8: pacchetto campione con sei [bloccante]

La T8 da sola non si fa più (#1165, 12 dicembre), ma la #1174 tiene in F2 il
confronto **macchina contro chat** sul campione. La menzione semplice, il terzo
termine, oggi non risponde (tecnigrafo#1211): resta fuori finché OpenAI non la
riaccende.

1. Una volta sola: `scripts/apri-prove.sh prove/macchina/f2` (crea [P40]).
2. Una corsa con la macchina (percorso corto; `m2` e `m3` solo se `m1` dà meno
   di 6/6 o un esito strano):
   `prove/macchina/f2/t8/prepara.sh <issue di P40> macchina m1`.
3. Una corsa dalla chat di Codex (GPT-6.1 Sol alto):
   `prove/macchina/f2/t8/prepara.sh <issue di P40> chat c1` e incolla il messaggio.
4. Per ogni corsa, a lavoro finito, sul ramo della corsa:
   `python3 prove/macchina/f2/t8/accettazione.py` → «corrette: N/6».
5. Annota nella tabella: [bloccante] corrette su sei, passaggio fatto (dalla
   macchina o dall'agente), tempo, token (dal registro della sessione), giri.
   Poi chiudi le PR della prova senza unirle.

| Corsa | Strada | Corrette | Passaggio | Tempo | Token | Note |
|---|---|---|---|---|---|---|
| m1 | macchina | 6/6 | dalla macchina: CI verde, revisione giro 2 a Claude (0 [bloccante], 1 [facoltativa], `pronta`) | circa 6 min (22/12, 16:32–16:38): Codex 1 min 46 s, Claude circa 1 min e mezzo | Codex: 246.834 in ingresso (214.502 in cache), 3.319 in uscita; Claude: 4.176 in uscita, 239.443 letti dalla cache | PR #115, un giro di correzioni, solo i due file permessi; chiusa senza unirla |
| m2 | macchina | | | | | non fatta: m1 ha dato 6/6 |
| m3 | macchina | | | | | non fatta: m1 ha dato 6/6 |
| c1 | chat | 6/6 | **no**: `passa.sh` ha scritto la menzione invece di mandare il lavoro alla macchina (il token della chat non legge la variabile `MOTORE_CATENA`, quindi lo script usa la strada `github`); con `MOTORE_CATENA=locale` la menzione non avvia niente («skipped»): nessuna revisione giro 2 | circa 5 min (22/12, 16:46–16:51), senza la falsa partenza delle 16:41 (repository non abilitato nel collegamento di Codex a GitHub: 403 sulla presa in carico, niente scritto) | non visibili dalla chat | PR #116, codice corretto identico a quello di m1, presa in carico e riepilogo fatti; chiusa senza unirla |

## Costo della ripresa contro l'avvio nuovo

Con il percorso corto questa misura si fa **nel pilota**, non blocca F2. Oggi la macchina **avvia sempre una sessione nuova** con un messaggio mirato
(correzioni di un giro, CI rossa con gli errori). Per misurare la ripresa:
durante una catena di F2, annota i token della correzione (registro della
sessione); poi ripeti una correzione uguale riprendendo la sessione
dell'esecuzione (`ripresa` nell'evento, campo `opzioni.ripresa` da aggiungere
nel supervisore se la misura la rende conveniente).
