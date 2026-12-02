package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.identita.FornitoreIdentitaConfigurata;
import it.circolo.prenotacampo.identita.Identita;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/** Servizi di identita: utente corrente e comando di test "Accedi come". */
@RestController
@RequestMapping("/api/identita")
public class IdentitaController {

  private final FornitoreIdentitaConfigurata fornitore;

  public IdentitaController(FornitoreIdentitaConfigurata fornitore) {
    this.fornitore = fornitore;
  }

  /** Utente corrente; 401 se nessun utente ha fatto l'accesso. */
  @GetMapping
  ResponseEntity<?> utenteCorrente(HttpServletRequest richiesta) {
    return fornitore
        .utenteCorrente(richiesta)
        .<ResponseEntity<?>>map(utente -> ResponseEntity.ok(risposta(utente)))
        .orElseGet(
            () ->
                ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                    .body(
                        new ErroreNonAutenticato(
                            ErroreNonAutenticato.CODICE,
                            ErroreNonAutenticato.MESSAGGIO,
                            fornitore.simulata() ? "simulata" : "reale",
                            fornitore.urlAccesso())));
  }

  /**
   * Comando di test "Accedi come": conserva nella sessione il ruolo scelto. Disponibile solo in
   * modalita simulata; non esiste nel funzionamento reale.
   */
  @PostMapping("/simulata")
  RispostaIdentita accediCome(
      @Valid @RequestBody RichiestaAccediCome corpo, HttpServletRequest richiesta) {
    if (!fornitore.simulata()) {
      throw ErroreApplicativo.nonTrovata(
          "identita_simulata_non_attiva",
          "Il comando di test non è disponibile: l'accesso avviene sul sito del circolo.");
    }
    return risposta(fornitore.accediCome(corpo.ruolo(), richiesta));
  }

  private RispostaIdentita risposta(Identita utente) {
    return new RispostaIdentita(
        utente.nome(), utente.email(), utente.cellulare(), utente.ruolo(), fornitore.simulata());
  }
}
