package it.circolo.prenotacampo.api;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import it.circolo.prenotacampo.dominio.OrarioItalia;
import it.circolo.prenotacampo.persistenza.Istanti;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZonedDateTime;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.context.ActiveProfiles;

/** Base dei test sui servizi REST: avvia l'applicazione e predispone un database pulito. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
abstract class ApiTestBase {

  /** Identificativo dell'utente fittizio con ruolo cliente. */
  protected static final String UTENTE_CLIENTE = "cliente-1";

  /** Campi creati dalla migrazione del database. */
  protected static final long TENNIS_1 = 1L;

  protected static final long TENNIS_2 = 2L;
  protected static final long PADEL_1 = 3L;

  @LocalServerPort private int porta;

  @Autowired protected JdbcClient jdbc;

  @Autowired protected ObjectMapper jackson;

  protected ClienteHttp cliente;

  @BeforeEach
  void predisponi() {
    jdbc.sql("DELETE FROM prenotazione").update();
    cliente = new ClienteHttp("http://localhost:" + porta);
  }

  /** Data corrente in ora italiana. */
  protected static LocalDate oggi() {
    return LocalDate.now(OrarioItalia.ZONA);
  }

  /**
   * Turno libero di prova.
   *
   * @param data giorno del turno
   * @param ora ora di inizio
   */
  protected record Turno(LocalDate data, int ora) {}

  /** Primo turno prenotabile che inizia entro 24 ore: l'annullamento comporta la penale. */
  protected static Turno turnoEntro24Ore() {
    ZonedDateTime adesso = ZonedDateTime.now(OrarioItalia.ZONA);
    int prossima = Math.max(OrarioItalia.PRIMA_ORA, adesso.getHour() + 1);
    if (prossima <= OrarioItalia.ULTIMA_ORA) {
      return new Turno(adesso.toLocalDate(), prossima);
    }
    return new Turno(adesso.toLocalDate().plusDays(1), OrarioItalia.PRIMA_ORA);
  }

  /** Turno prenotabile che inizia fra più di 24 ore: l'annullamento è gratuito. */
  protected static Turno turnoLontano() {
    return new Turno(oggi().plusDays(3), 10);
  }

  /** Esegue il comando di test "Accedi come" con il ruolo indicato. */
  protected void accediCome(String ruolo) {
    cliente.get("/api/identita");
    ClienteHttp.Risposta risposta =
        cliente.post("/api/identita/simulata", "{\"ruolo\":\"" + ruolo + "\"}");
    assertThat(risposta.stato()).as("accesso simulato come %s", ruolo).isEqualTo(200);
  }

  /** Accede come cliente. */
  protected void accediComeCliente() {
    accediCome("cliente");
  }

  /** Accede come gestore. */
  protected void accediComeGestore() {
    accediCome("gestore");
  }

  /** Corpo JSON del modulo di prenotazione. */
  protected String corpoPrenotazione(long campoId, LocalDate data, int oraInizio) {
    return """
        {"campo_id":%d,"data":"%s","ora_inizio":%d,"cellulare":"+393351234567",
         "consenso_privacy":true}
        """
        .formatted(campoId, data, oraInizio);
  }

  /** Legge il valore JSON del campo indicato. */
  protected JsonNode json(ClienteHttp.Risposta risposta) {
    return risposta.json(jackson);
  }

  /**
   * Inserisce direttamente una prenotazione, per preparare situazioni non raggiungibili dai
   * servizi (turni passati, prenotazioni create molto prima del turno, penali non saldate).
   */
  protected long inserisciPrenotazione(
      long campoId,
      LocalDate data,
      int oraInizio,
      String utenteId,
      int prezzoCentesimi,
      int penaleCentesimi,
      boolean penaleSaldata,
      String codice,
      String stato,
      String motivoAnnullamento,
      Instant annullataIl,
      boolean promemoriaInviato,
      Instant creataIl) {
    jdbc.sql(
            """
            INSERT INTO prenotazione (campo_id, data, ora_inizio, utente_id, nome_cliente,
                email_cliente, cellulare_cliente, prezzo_centesimi, penale_centesimi,
                penale_saldata, codice_prenotazione, stato, motivo_annullamento, annullata_il,
                consenso_privacy_il, promemoria_inviato, creata_il)
            VALUES (:campo_id, :data, :ora, :utente, 'Giulia Rossi', 'giulia.rossi@example.it',
                '+393351234567', :prezzo, :penale, :saldata, :codice, :stato, :motivo, :annullata,
                :consenso, :promemoria, :creata)
            """)
        .param("campo_id", campoId)
        .param("data", data.toString())
        .param("ora", oraInizio)
        .param("utente", utenteId)
        .param("prezzo", prezzoCentesimi)
        .param("penale", penaleCentesimi)
        .param("saldata", penaleSaldata ? 1 : 0)
        .param("codice", codice)
        .param("stato", stato)
        .param("motivo", motivoAnnullamento)
        .param("annullata", Istanti.testo(annullataIl))
        .param("consenso", Istanti.testo(creataIl))
        .param("promemoria", promemoriaInviato ? 1 : 0)
        .param("creata", Istanti.testo(creataIl))
        .update();
    Long id =
        jdbc.sql("SELECT id FROM prenotazione WHERE codice_prenotazione = :codice")
            .param("codice", codice)
            .query(Long.class)
            .single();
    return id;
  }

  /** Inserisce una prenotazione confermata con i valori usati più spesso nei test. */
  protected long inserisciConfermata(
      long campoId, LocalDate data, int oraInizio, int prezzoCentesimi, String codice) {
    return inserisciPrenotazione(
        campoId,
        data,
        oraInizio,
        UTENTE_CLIENTE,
        prezzoCentesimi,
        0,
        false,
        codice,
        "confermata",
        null,
        null,
        false,
        Instant.now().minusSeconds(3600));
  }

  /** Stato di una prenotazione nel database. */
  protected String statoDi(long id) {
    return jdbc.sql("SELECT stato FROM prenotazione WHERE id = :id")
        .param("id", id)
        .query(String.class)
        .single();
  }

  /** Penale registrata su una prenotazione. */
  protected int penaleDi(long id) {
    return jdbc.sql("SELECT penale_centesimi FROM prenotazione WHERE id = :id")
        .param("id", id)
        .query(Integer.class)
        .single();
  }
}
