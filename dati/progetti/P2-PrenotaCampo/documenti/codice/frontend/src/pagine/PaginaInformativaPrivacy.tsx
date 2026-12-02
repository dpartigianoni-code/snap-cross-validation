import { TitoloPagina } from '../componenti/TitoloPagina';

/**
 * Informativa privacy: pagina pubblica, consultabile anche senza accesso e raggiungibile dal
 * collegamento presente nel modulo di prenotazione.
 */
export function PaginaInformativaPrivacy() {
  return (
    <section className="testo">
      <TitoloPagina testo="Informativa privacy" />

      <h2>Titolare del trattamento</h2>
      <p>
        Il titolare del trattamento è il circolo sportivo che gestisce i campi e il servizio di
        prenotazione online PrenotaCampo.
      </p>

      <h2>Dati trattati</h2>
      <p>Per la prenotazione dei turni il servizio tratta:</p>
      <ul>
        <li>nome ed email, presi dal profilo del tuo account sul sito del circolo;</li>
        <li>il numero di cellulare che indichi nel modulo di prenotazione;</li>
        <li>
          i dati della prenotazione: campo, data e ora del turno, prezzo, codice di prenotazione,
          eventuale penale e stato della prenotazione;
        </li>
        <li>la data e l&apos;ora in cui hai dato il consenso a questa informativa.</li>
      </ul>

      <h2>Finalità e base giuridica</h2>
      <p>
        I dati sono trattati per gestire la prenotazione dei campi e per inviarti le comunicazioni di
        servizio collegate: email di conferma con la ricevuta e il file per il calendario, email di
        annullamento ed email di promemoria del turno. La base giuridica è l&apos;esecuzione del
        servizio che richiedi con la prenotazione.
      </p>

      <h2>Comunicazione dei dati</h2>
      <p>
        I dati della prenotazione, compresi nome, email e cellulare, sono visibili al gestore del
        circolo per l&apos;organizzazione dei campi. Non sono comunicati ad altri soggetti e non sono
        usati per finalità commerciali.
      </p>

      <h2>Conservazione</h2>
      <p>
        I dati restano registrati per il tempo necessario alla gestione delle prenotazioni e degli
        eventuali pagamenti in sede. Il tempo di conservazione è stabilito dal circolo e le
        cancellazioni sono eseguite dal personale tecnico del circolo: non sono gestite
        automaticamente da questa applicazione.
      </p>

      <h2>Pagamenti e penali</h2>
      <p>
        Il pagamento dei turni e delle eventuali penali avviene in sede. Finché una penale non
        risulta saldata non è possibile effettuare nuove prenotazioni.
      </p>

      <h2>I tuoi diritti</h2>
      <p>
        Puoi chiedere l&apos;accesso ai tuoi dati, la loro rettifica o cancellazione e la
        limitazione del trattamento, scrivendo al circolo con i contatti indicati sul sito del
        circolo stesso.
      </p>
    </section>
  );
}
