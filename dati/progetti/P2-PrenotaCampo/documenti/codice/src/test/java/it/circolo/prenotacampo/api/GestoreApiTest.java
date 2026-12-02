package it.circolo.prenotacampo.api;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import it.circolo.prenotacampo.api.ClienteHttp.Risposta;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.assertj.core.api.Assertions;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

/** RF05 elenco del gestore, RF06 annullamento del gestore, RNF12 esportazione in Excel. */
class GestoreApiTest extends ApiTestBase {

  @Test
  @DisplayName("L'elenco mostra tutti i dati richiesti, in ordine di data e ora crescenti")
  void elencoCompletoEOrdinato() {
    accediComeGestore();
    LocalDate domani = oggi().plusDays(1);
    inserisciConfermata(TENNIS_1, domani, 18, 1440, "SECON-DA002");
    inserisciConfermata(PADEL_1, domani, 9, 1600, "PRIMA-00002");

    JsonNode elenco = json(cliente.get("/api/gestore/prenotazioni?dal=" + oggi() + "&al=" + domani));

    assertThat(codici(elenco)).containsExactly("PRIMA-00002", "SECON-DA002");
    JsonNode prima = elenco.get(0);
    assertThat(prima.get("data").asText()).isEqualTo(domani.toString());
    assertThat(prima.get("ora_inizio").asInt()).isEqualTo(9);
    assertThat(prima.get("campo_nome").asText()).isEqualTo("Padel 1");
    assertThat(prima.get("nome_cliente").asText()).isEqualTo("Giulia Rossi");
    assertThat(prima.get("email_cliente").asText()).isEqualTo("giulia.rossi@example.it");
    assertThat(prima.get("cellulare_cliente").asText()).isEqualTo("+393351234567");
    assertThat(prima.get("prezzo_centesimi").asInt()).isEqualTo(1600);
    assertThat(prima.get("penale_centesimi").asInt()).isZero();
    assertThat(prima.get("stato").asText()).isEqualTo("confermata");
    assertThat(prima.get("motivo_annullamento").isNull()).isTrue();
  }

  @Test
  @DisplayName("L'intervallo predefinito va da oggi a sette giorni dopo")
  void intervalloPredefinito() {
    accediComeGestore();
    inserisciConfermata(TENNIS_1, oggi().plusDays(3), 10, 1200, "DENTR-O0001");
    inserisciConfermata(TENNIS_1, oggi().plusDays(9), 10, 1200, "FUORI-00001");
    inserisciPrenotazione(
        TENNIS_2,
        oggi().minusDays(1),
        10,
        UTENTE_CLIENTE,
        1200,
        0,
        false,
        "IERI-000002",
        "confermata",
        null,
        null,
        true,
        Instant.now().minusSeconds(200_000));

    JsonNode elenco = json(cliente.get("/api/gestore/prenotazioni"));

    assertThat(codici(elenco)).containsExactly("DENTR-O0001");
  }

  @Test
  @DisplayName("Il filtro sullo stato seleziona confermate oppure annullate")
  void filtroStato() {
    accediComeGestore();
    LocalDate data = oggi().plusDays(2);
    inserisciConfermata(TENNIS_1, data, 10, 1200, "CONFE-RMAT1");
    inserisciPrenotazione(
        TENNIS_2,
        data,
        11,
        UTENTE_CLIENTE,
        1200,
        600,
        false,
        "ANNUL-LATA3",
        "annullata",
        "cliente_non_presentato",
        Instant.now(),
        false,
        Instant.now().minusSeconds(100_000));

    String intervallo = "dal=" + oggi() + "&al=" + data;
    assertThat(codici(json(cliente.get("/api/gestore/prenotazioni?" + intervallo))))
        .containsExactly("CONFE-RMAT1", "ANNUL-LATA3");
    assertThat(
            codici(
                json(cliente.get("/api/gestore/prenotazioni?" + intervallo + "&stato=confermata"))))
        .containsExactly("CONFE-RMAT1");
    JsonNode annullate =
        json(cliente.get("/api/gestore/prenotazioni?" + intervallo + "&stato=annullata"));
    assertThat(codici(annullate)).containsExactly("ANNUL-LATA3");
    assertThat(annullate.get(0).get("motivo_annullamento").asText())
        .isEqualTo("cliente_non_presentato");
    assertThat(annullate.get(0).get("penale_centesimi").asInt()).isEqualTo(600);
  }

  @Test
  @DisplayName("L'intervallo non può partire da oltre sei mesi fa né finire prima dell'inizio")
  void intervalloValidato() {
    accediComeGestore();

    Risposta troppoIndietro =
        cliente.get("/api/gestore/prenotazioni?dal=" + oggi().minusMonths(7) + "&al=" + oggi());
    assertThat(troppoIndietro.stato()).isEqualTo(400);
    assertThat(json(troppoIndietro).get("codice").asText()).isEqualTo("intervallo_non_valido");

    Risposta invertito =
        cliente.get(
            "/api/gestore/prenotazioni?dal=" + oggi() + "&al=" + oggi().minusDays(1));
    assertThat(invertito.stato()).isEqualTo(400);
    assertThat(json(invertito).get("codice").asText()).isEqualTo("intervallo_non_valido");

    Risposta seiMesi =
        cliente.get(
            "/api/gestore/prenotazioni?dal=" + oggi().minusMonths(6) + "&al=" + oggi());
    assertThat(seiMesi.stato()).isEqualTo(200);
  }

  @Test
  @DisplayName("Il gestore annulla senza penale con il motivo \"annullata dal gestore\"")
  void annullamentoDalGestore() {
    accediComeGestore();
    Turno turno = turnoLontano();
    long id = inserisciConfermata(TENNIS_1, turno.data(), turno.ora(), 1440, "GESTO-RE001");

    Risposta risposta =
        cliente.post(
            "/api/gestore/prenotazioni/" + id + "/annullamento", "{\"motivo\":\"gestore\"}");

    assertThat(risposta.stato()).isEqualTo(200);
    assertThat(json(risposta).get("motivo_annullamento").asText()).isEqualTo("gestore");
    assertThat(json(risposta).get("penale_centesimi").asInt()).isZero();
    assertThat(statoDi(id)).isEqualTo("annullata");
    assertThat(penaleDi(id)).isZero();
  }

  @Test
  @DisplayName("\"Cliente non presentato\" è ammesso solo dall'inizio del turno e porta la penale")
  void clienteNonPresentato() {
    accediComeGestore();
    Turno futuro = turnoLontano();
    long nonAncoraIniziato =
        inserisciConfermata(TENNIS_1, futuro.data(), futuro.ora(), 1440, "FUTUR-O0001");

    Risposta prematuro =
        cliente.post(
            "/api/gestore/prenotazioni/" + nonAncoraIniziato + "/annullamento",
            "{\"motivo\":\"cliente_non_presentato\"}");
    assertThat(prematuro.stato()).isEqualTo(409);
    assertThat(json(prematuro).get("codice").asText()).isEqualTo("motivo_non_ammesso");
    assertThat(statoDi(nonAncoraIniziato)).isEqualTo("confermata");

    long iniziato =
        inserisciPrenotazione(
            TENNIS_2,
            oggi().minusDays(1),
            10,
            UTENTE_CLIENTE,
            1440,
            0,
            false,
            "INIZI-ATO01",
            "confermata",
            null,
            null,
            true,
            Instant.now().minusSeconds(200_000));

    Risposta risposta =
        cliente.post(
            "/api/gestore/prenotazioni/" + iniziato + "/annullamento",
            "{\"motivo\":\"cliente_non_presentato\"}");

    assertThat(risposta.stato()).isEqualTo(200);
    assertThat(json(risposta).get("penale_centesimi").asInt()).isEqualTo(720);
    assertThat(penaleDi(iniziato)).isEqualTo(720);
    assertThat(statoDi(iniziato)).isEqualTo("annullata");
  }

  @Test
  @DisplayName("Il gestore non può registrare il motivo \"cliente\"")
  void motivoClienteNonAmmesso() {
    accediComeGestore();
    Turno turno = turnoLontano();
    long id = inserisciConfermata(TENNIS_1, turno.data(), turno.ora(), 1200, "MOTIV-O0001");

    Risposta risposta =
        cliente.post(
            "/api/gestore/prenotazioni/" + id + "/annullamento", "{\"motivo\":\"cliente\"}");

    assertThat(risposta.stato()).isEqualTo(400);
    assertThat(json(risposta).get("codice").asText()).isEqualTo("motivo_non_valido");
  }

  @Test
  @DisplayName("Una prenotazione inesistente dà 404")
  void prenotazioneInesistente() {
    accediComeGestore();
    Risposta risposta =
        cliente.post("/api/gestore/prenotazioni/9999/annullamento", "{\"motivo\":\"gestore\"}");
    assertThat(risposta.stato()).isEqualTo(404);
    assertThat(json(risposta).get("codice").asText()).isEqualTo("prenotazione_non_trovata");
  }

  @Test
  @DisplayName("L'elenco è scaricabile in Excel con le stesse righe e colonne mostrate a schermo")
  void esportazioneExcel() throws IOException {
    accediComeGestore();
    LocalDate domani = oggi().plusDays(1);
    inserisciConfermata(TENNIS_1, domani, 18, 1440, "EXCEL-00002");
    inserisciConfermata(PADEL_1, domani, 9, 1600, "EXCEL-00001");

    String intervallo = "dal=" + oggi() + "&al=" + domani;
    Risposta risposta = cliente.get("/api/gestore/prenotazioni.xlsx?" + intervallo);

    assertThat(risposta.stato()).isEqualTo(200);
    assertThat(risposta.tipoContenuto())
        .contains("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");

    try (Workbook cartella = new XSSFWorkbook(new ByteArrayInputStream(risposta.byteCorpo()))) {
      Sheet foglio = cartella.getSheetAt(0);
      Row intestazione = foglio.getRow(1);
      List<String> colonne = new ArrayList<>();
      intestazione.forEach(cella -> colonne.add(cella.getStringCellValue()));
      assertThat(colonne)
          .containsExactly(
              "Data",
              "Ora",
              "Campo",
              "Codice",
              "Nome",
              "Email",
              "Cellulare",
              "Prezzo (EUR)",
              "Penale (EUR)",
              "Stato",
              "Motivo annullamento");

      assertThat(foglio.getRow(2).getCell(3).getStringCellValue()).isEqualTo("EXCEL-00001");
      assertThat(foglio.getRow(2).getCell(2).getStringCellValue()).isEqualTo("Padel 1");
      assertThat(foglio.getRow(2).getCell(7).getNumericCellValue())
          .isCloseTo(16.0, Assertions.within(0.001));
      assertThat(foglio.getRow(3).getCell(3).getStringCellValue()).isEqualTo("EXCEL-00002");
      assertThat(foglio.getRow(3).getCell(7).getNumericCellValue())
          .isCloseTo(14.4, Assertions.within(0.001));
      assertThat(foglio.getLastRowNum()).isEqualTo(3);
    }
  }

  @Test
  @DisplayName("L'esportazione applica gli stessi filtri dell'elenco")
  void esportazioneConFiltri() throws IOException {
    accediComeGestore();
    LocalDate data = oggi().plusDays(2);
    inserisciConfermata(TENNIS_1, data, 10, 1200, "FILTR-O0001");
    inserisciPrenotazione(
        TENNIS_2,
        data,
        11,
        UTENTE_CLIENTE,
        1200,
        600,
        false,
        "FILTR-O0002",
        "annullata",
        "gestore",
        Instant.now(),
        false,
        Instant.now().minusSeconds(100_000));

    Risposta risposta =
        cliente.get(
            "/api/gestore/prenotazioni.xlsx?dal=" + oggi() + "&al=" + data + "&stato=annullata");

    try (Workbook cartella = new XSSFWorkbook(new ByteArrayInputStream(risposta.byteCorpo()))) {
      Sheet foglio = cartella.getSheetAt(0);
      assertThat(foglio.getLastRowNum()).isEqualTo(2);
      assertThat(foglio.getRow(2).getCell(3).getStringCellValue()).isEqualTo("FILTR-O0002");
      assertThat(foglio.getRow(2).getCell(10).getStringCellValue())
          .isEqualTo("Annullata dal gestore");
    }
  }

  @Test
  @DisplayName("L'elenco su sei mesi risponde entro due secondi")
  void prestazioniSuSeiMesi() {
    accediComeGestore();
    LocalDate inizio = oggi().minusMonths(6);
    for (int giorno = 0; giorno < 180; giorno++) {
      LocalDate data = inizio.plusDays(giorno);
      for (int ora = 8; ora < 12; ora++) {
        inserisciPrenotazione(
            TENNIS_1,
            data,
            ora,
            UTENTE_CLIENTE,
            1200,
            0,
            false,
            "CARIC-O" + giorno + "-" + ora,
            "confermata",
            null,
            null,
            true,
            Instant.now().minusSeconds(1_000_000));
      }
    }

    long avvio = System.nanoTime();
    Risposta risposta =
        cliente.get("/api/gestore/prenotazioni?dal=" + inizio + "&al=" + oggi());
    long millisecondi = (System.nanoTime() - avvio) / 1_000_000;

    assertThat(risposta.stato()).isEqualTo(200);
    assertThat(json(risposta)).hasSize(720);
    assertThat(millisecondi).isLessThan(2000);
  }

  private static List<String> codici(JsonNode elenco) {
    List<String> codici = new ArrayList<>();
    elenco.forEach(riga -> codici.add(riga.get("codice_prenotazione").asText()));
    return codici;
  }
}
