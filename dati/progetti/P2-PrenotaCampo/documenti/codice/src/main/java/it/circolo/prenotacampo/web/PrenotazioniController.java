package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.dominio.PrenotazioneConCampo;
import it.circolo.prenotacampo.identita.Identita;
import it.circolo.prenotacampo.servizio.ServizioPrenotazioni;
import jakarta.validation.Valid;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** Prenotazione di un turno e pagina "Le mie prenotazioni" del cliente. */
@RestController
public class PrenotazioniController {

  private final ServizioPrenotazioni servizio;

  public PrenotazioniController(ServizioPrenotazioni servizio) {
    this.servizio = servizio;
  }

  @PostMapping("/api/prenotazioni")
  @ResponseStatus(HttpStatus.CREATED)
  RispostaPrenotazione prenota(
      @AuthenticationPrincipal Identita utente, @Valid @RequestBody RichiestaPrenotazione corpo) {
    return RispostaPrenotazione.da(servizio.crea(utente, corpo));
  }

  @GetMapping("/api/mie-prenotazioni")
  List<MiaPrenotazione> miePrenotazioni(@AuthenticationPrincipal Identita utente) {
    return servizio.miePrenotazioni(utente);
  }

  @PostMapping("/api/mie-prenotazioni/{id}/annullamento")
  RispostaAnnullamento annulla(
      @AuthenticationPrincipal Identita utente, @PathVariable("id") long id) {
    PrenotazioneConCampo annullata = servizio.annulla(utente, id);
    return new RispostaAnnullamento(
        annullata.prenotazione().id(),
        annullata.prenotazione().stato(),
        annullata.prenotazione().motivoAnnullamento(),
        annullata.prenotazione().penaleCentesimi());
  }
}
