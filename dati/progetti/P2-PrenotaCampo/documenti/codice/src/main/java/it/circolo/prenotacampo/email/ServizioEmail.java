package it.circolo.prenotacampo.email;

import it.circolo.prenotacampo.configurazione.ProprietaApplicazione;
import it.circolo.prenotacampo.documenti.FormatoItaliano;
import it.circolo.prenotacampo.documenti.GeneratoreIcs;
import it.circolo.prenotacampo.documenti.GeneratoreRicevuta;
import it.circolo.prenotacampo.dominio.MotivoAnnullamento;
import it.circolo.prenotacampo.dominio.Prenotazione;
import it.circolo.prenotacampo.dominio.PrenotazioneConCampo;
import java.time.Clock;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

/**
 * Composizione e invio delle email di conferma, annullamento e promemoria.
 *
 * <p>L'invio avviene subito, con un solo tentativo: se non riesce, l'errore è scritto nel log e non
 * viene ritentato; la prenotazione o l'annullamento restano validi.
 */
@Service
public class ServizioEmail {

  private static final Logger log = LoggerFactory.getLogger(ServizioEmail.class);

  private final MittenteEmail mittente;
  private final GeneratoreRicevuta ricevuta;
  private final GeneratoreIcs calendario;
  private final ProprietaApplicazione proprieta;
  private final Clock orologio;

  public ServizioEmail(
      MittenteEmail mittente,
      GeneratoreRicevuta ricevuta,
      GeneratoreIcs calendario,
      ProprietaApplicazione proprieta,
      Clock orologio) {
    this.mittente = mittente;
    this.ricevuta = ricevuta;
    this.calendario = calendario;
    this.proprieta = proprieta;
    this.orologio = orologio;
  }

  /** Email di conferma, con ricevuta PDF e file per il calendario del telefono. */
  public void inviaConferma(PrenotazioneConCampo riga) {
    Prenotazione p = riga.prenotazione();
    String testo =
        "Gentile "
            + p.nomeCliente()
            + ",\n\nla tua prenotazione è confermata.\n\n"
            + dettagli(riga)
            + "\nIl pagamento del turno si effettua in sede.\n"
            + "In allegato trovi la ricevuta in PDF e il file da aggiungere al calendario del telefono.\n\n"
            + "Puoi annullare la prenotazione da \"Le mie prenotazioni\": è gratis fino a 24 ore\n"
            + "prima dell'inizio del turno, dopo è prevista una penale del 50% del prezzo.\n\n"
            + firma();
    MessaggioEmail messaggio =
        new MessaggioEmail(
            p.emailCliente(),
            "Prenotazione confermata - codice " + p.codicePrenotazione(),
            testo,
            List.of(
                new Allegato(
                    ricevuta.nomeFile(p), "application/pdf", ricevuta.genera(riga)),
                new Allegato(
                    calendario.nomeFile(p),
                    "text/calendar; charset=UTF-8; method=PUBLISH",
                    calendario.genera(riga, orologio.instant()))));
    invia(messaggio, "conferma", p.codicePrenotazione());
  }

  /** Email di conferma dell'annullamento richiesto dal cliente. */
  public void inviaAnnullamentoCliente(PrenotazioneConCampo riga) {
    Prenotazione p = riga.prenotazione();
    String testo =
        "Gentile "
            + p.nomeCliente()
            + ",\n\nla tua prenotazione è stata annullata.\n\n"
            + dettagli(riga)
            + penale(p)
            + "\n"
            + firma();
    invia(
        MessaggioEmail.semplice(
            p.emailCliente(),
            "Prenotazione annullata - codice " + p.codicePrenotazione(),
            testo),
        "annullamento del cliente",
        p.codicePrenotazione());
  }

  /** Email di annullamento effettuato dal gestore, con il motivo e l'eventuale penale. */
  public void inviaAnnullamentoGestore(PrenotazioneConCampo riga) {
    Prenotazione p = riga.prenotazione();
    MotivoAnnullamento motivo = p.motivoAnnullamento();
    String testo =
        "Gentile "
            + p.nomeCliente()
            + ",\n\nla tua prenotazione è stata annullata dal circolo.\n\n"
            + dettagli(riga)
            + "Motivo: "
            + (motivo == null ? "" : motivo.descrizione())
            + "\n"
            + penale(p)
            + "\n"
            + firma();
    invia(
        MessaggioEmail.semplice(
            p.emailCliente(),
            "Prenotazione annullata - codice " + p.codicePrenotazione(),
            testo),
        "annullamento del gestore",
        p.codicePrenotazione());
  }

  /** Email di promemoria, inviata tra 24 e 23 ore prima dell'inizio del turno. */
  public void inviaPromemoria(PrenotazioneConCampo riga) {
    Prenotazione p = riga.prenotazione();
    String testo =
        "Gentile "
            + p.nomeCliente()
            + ",\n\nti ricordiamo la tua prenotazione di domani.\n\n"
            + dettagli(riga)
            + "\nIl pagamento del turno si effettua in sede.\n\n"
            + firma();
    invia(
        MessaggioEmail.semplice(
            p.emailCliente(),
            "Promemoria prenotazione - codice " + p.codicePrenotazione(),
            testo),
        "promemoria",
        p.codicePrenotazione());
  }

  private String dettagli(PrenotazioneConCampo riga) {
    Prenotazione p = riga.prenotazione();
    return "Codice prenotazione: "
        + p.codicePrenotazione()
        + "\nCampo: "
        + riga.campo().nome()
        + "\nData: "
        + FormatoItaliano.dataLunga(p.data())
        + "\nTurno: "
        + FormatoItaliano.turno(p.oraInizio())
        + " (ora italiana)\nPrezzo: "
        + FormatoItaliano.euro(p.prezzoCentesimi())
        + "\n";
  }

  private String penale(Prenotazione p) {
    if (p.penaleCentesimi() <= 0) {
      return "Non è prevista alcuna penale.\n";
    }
    return "Penale: "
        + FormatoItaliano.euro(p.penaleCentesimi())
        + ", da pagare in sede.\n"
        + "Finché la penale non è saldata non è possibile effettuare nuove prenotazioni.\n";
  }

  private String firma() {
    return proprieta.circolo().nome() + "\n" + proprieta.circolo().urlPubblico() + "\n";
  }

  private void invia(MessaggioEmail messaggio, String tipo, String codice) {
    try {
      mittente.invia(messaggio);
    } catch (Exception e) {
      log.error(
          "Invio dell'email di {} per la prenotazione {} non riuscito; nessun ritentativo.",
          tipo,
          codice,
          e);
    }
  }
}
