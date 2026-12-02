package it.circolo.prenotacampo.api;

import static org.assertj.core.api.Assertions.assertThat;

import it.circolo.prenotacampo.api.ClienteHttp.Risposta;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.web.server.LocalServerPort;

/** RNF07 due conferme sullo stesso turno nello stesso istante: una sola va a buon fine. */
class ConcorrenzaApiTest extends ApiTestBase {

  @LocalServerPort private int portaServizio;

  @Test
  @DisplayName("Solo una delle due prenotazioni simultanee va a buon fine")
  void unaSolaPrenotazione() throws Exception {
    Turno turno = turnoLontano();
    ClienteHttp primo = accediInNuovaSessione();
    ClienteHttp secondo = accediInNuovaSessione();
    String corpo = corpoPrenotazione(TENNIS_1, turno.data(), turno.ora());

    CountDownLatch partenza = new CountDownLatch(1);
    ExecutorService esecutore = Executors.newFixedThreadPool(2);
    try {
      List<Future<Risposta>> esiti = new ArrayList<>();
      for (ClienteHttp sessione : List.of(primo, secondo)) {
        esiti.add(
            esecutore.submit(
                () -> {
                  partenza.await();
                  return sessione.post("/api/prenotazioni", corpo);
                }));
      }
      partenza.countDown();

      List<Risposta> risposte = new ArrayList<>();
      for (Future<Risposta> esito : esiti) {
        risposte.add(esito.get(30, TimeUnit.SECONDS));
      }

      long confermate = risposte.stream().filter(risposta -> risposta.stato() == 201).count();
      long rifiutate = risposte.stream().filter(risposta -> risposta.stato() == 409).count();
      assertThat(confermate).as("prenotazioni create").isEqualTo(1);
      assertThat(rifiutate).as("prenotazioni rifiutate").isEqualTo(1);

      Risposta rifiutata =
          risposte.stream().filter(risposta -> risposta.stato() == 409).findFirst().orElseThrow();
      assertThat(json(rifiutata).get("codice").asText()).isEqualTo("turno_non_disponibile");
      assertThat(json(rifiutata).get("messaggio").asText())
          .contains("non è più disponibile");

      assertThat(
              jdbc.sql(
                      """
                      SELECT COUNT(*) FROM prenotazione
                      WHERE campo_id = :campo AND data = :data AND ora_inizio = :ora
                        AND stato = 'confermata'
                      """)
                  .param("campo", TENNIS_1)
                  .param("data", turno.data().toString())
                  .param("ora", turno.ora())
                  .query(Long.class)
                  .single())
          .isEqualTo(1);
    } finally {
      esecutore.shutdownNow();
    }
  }

  @Test
  @DisplayName("Il vincolo del database impedisce due turni confermati uguali")
  void vincoloSulTurno() {
    Turno turno = turnoLontano();
    inserisciConfermata(TENNIS_1, turno.data(), turno.ora(), 1200, "VINCO-LO001");

    org.assertj.core.api.Assertions.assertThatThrownBy(
            () ->
                inserisciPrenotazione(
                    TENNIS_1,
                    turno.data(),
                    turno.ora(),
                    "altro-cliente",
                    1200,
                    0,
                    false,
                    "VINCO-LO002",
                    "confermata",
                    null,
                    null,
                    false,
                    java.time.Instant.now()))
        .isInstanceOf(org.springframework.dao.DataAccessException.class);
  }

  private ClienteHttp accediInNuovaSessione() {
    ClienteHttp sessione = new ClienteHttp("http://localhost:" + portaServizio);
    sessione.get("/api/identita");
    Risposta accesso = sessione.post("/api/identita/simulata", "{\"ruolo\":\"cliente\"}");
    assertThat(accesso.stato()).isEqualTo(200);
    return sessione;
  }
}
