package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.dominio.Campo;
import it.circolo.prenotacampo.servizio.ServizioCalendario;
import java.time.LocalDate;
import java.util.List;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Campi del circolo e calendario settimanale, consultabili solo dopo l'accesso. */
@RestController
public class CalendarioController {

  private final ServizioCalendario servizio;

  public CalendarioController(ServizioCalendario servizio) {
    this.servizio = servizio;
  }

  @GetMapping("/api/campi")
  List<Campo> campi() {
    return servizio.campi();
  }

  @GetMapping("/api/calendario")
  List<TurnoCalendario> calendario(
      @RequestParam("campo_id") long campoId,
      @RequestParam(name = "dal", required = false)
          @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
          LocalDate dal) {
    LocalDate inizio = dal == null ? servizio.primoGiornoConsentito() : dal;
    return servizio.calendario(campoId, inizio);
  }
}
