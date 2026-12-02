package it.circolo.prenotacampo.web;

import it.circolo.prenotacampo.documenti.GeneratoreElencoExcel;
import it.circolo.prenotacampo.dominio.PrenotazioneConCampo;
import it.circolo.prenotacampo.dominio.StatoPrenotazione;
import it.circolo.prenotacampo.servizio.ServizioGestore;
import jakarta.validation.Valid;
import java.time.LocalDate;
import java.util.List;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Elenco delle prenotazioni, esportazione in Excel e annullamento, riservati al gestore. */
@RestController
@RequestMapping("/api/gestore")
public class GestoreController {

  private static final MediaType TIPO_XLSX =
      MediaType.parseMediaType(
          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");

  private final ServizioGestore servizio;
  private final GeneratoreElencoExcel excel;

  public GestoreController(ServizioGestore servizio, GeneratoreElencoExcel excel) {
    this.servizio = servizio;
    this.excel = excel;
  }

  @GetMapping("/prenotazioni")
  List<PrenotazioneGestore> elenco(
      @RequestParam(name = "dal", required = false)
          @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
          LocalDate dal,
      @RequestParam(name = "al", required = false)
          @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
          LocalDate al,
      @RequestParam(name = "stato", required = false) String stato) {
    return servizio.elenco(dal(dal), al(al), stato(stato));
  }

  @GetMapping("/prenotazioni.xlsx")
  ResponseEntity<byte[]> elencoExcel(
      @RequestParam(name = "dal", required = false)
          @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
          LocalDate dal,
      @RequestParam(name = "al", required = false)
          @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
          LocalDate al,
      @RequestParam(name = "stato", required = false) String stato) {
    LocalDate inizio = dal(dal);
    LocalDate fine = al(al);
    List<PrenotazioneGestore> righe = servizio.elenco(inizio, fine, stato(stato));
    byte[] contenuto = excel.genera(righe, inizio, fine);
    return ResponseEntity.ok()
        .contentType(TIPO_XLSX)
        .header(
            HttpHeaders.CONTENT_DISPOSITION,
            ContentDisposition.attachment()
                .filename(excel.nomeFile(inizio, fine))
                .build()
                .toString())
        .body(contenuto);
  }

  @PostMapping("/prenotazioni/{id}/annullamento")
  RispostaAnnullamento annulla(
      @PathVariable("id") long id, @Valid @RequestBody RichiestaAnnullamentoGestore corpo) {
    PrenotazioneConCampo annullata = servizio.annulla(id, corpo.motivo());
    return new RispostaAnnullamento(
        annullata.prenotazione().id(),
        annullata.prenotazione().stato(),
        annullata.prenotazione().motivoAnnullamento(),
        annullata.prenotazione().penaleCentesimi());
  }

  private LocalDate dal(LocalDate dal) {
    return dal == null ? servizio.dalPredefinito() : dal;
  }

  private LocalDate al(LocalDate al) {
    return al == null ? servizio.alPredefinito() : al;
  }

  private static StatoPrenotazione stato(String valore) {
    if (valore == null || valore.isBlank()) {
      return null;
    }
    try {
      return StatoPrenotazione.valueOf(valore);
    } catch (IllegalArgumentException e) {
      throw ErroreApplicativo.nonValida(
          "stato_non_valido", "Lo stato deve essere \"confermata\" oppure \"annullata\".");
    }
  }
}
