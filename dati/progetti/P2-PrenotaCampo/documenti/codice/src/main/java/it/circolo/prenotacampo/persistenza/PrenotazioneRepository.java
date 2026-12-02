package it.circolo.prenotacampo.persistenza;

import it.circolo.prenotacampo.dominio.Campo;
import it.circolo.prenotacampo.dominio.MotivoAnnullamento;
import it.circolo.prenotacampo.dominio.Prenotazione;
import it.circolo.prenotacampo.dominio.PrenotazioneConCampo;
import it.circolo.prenotacampo.dominio.StatoPrenotazione;
import it.circolo.prenotacampo.dominio.TipoCampo;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.support.KeyHolder;
import org.springframework.stereotype.Repository;

/** Accesso alle prenotazioni. */
@Repository
public class PrenotazioneRepository {

  private static final String COLONNE =
      """
      p.id, p.campo_id, p.data, p.ora_inizio, p.utente_id, p.nome_cliente, p.email_cliente,
      p.cellulare_cliente, p.prezzo_centesimi, p.penale_centesimi, p.penale_saldata,
      p.codice_prenotazione, p.stato, p.motivo_annullamento, p.annullata_il,
      p.consenso_privacy_il, p.promemoria_inviato, p.creata_il
      """;

  private static final String SELECT_CON_CAMPO =
      "SELECT " + COLONNE + ", c.nome AS campo_nome, c.tipo AS campo_tipo "
          + "FROM prenotazione p JOIN campo c ON c.id = p.campo_id ";

  private static final RowMapper<Prenotazione> MAPPATURA = PrenotazioneRepository::leggiPrenotazione;

  private static final RowMapper<PrenotazioneConCampo> MAPPATURA_CON_CAMPO =
      (riga, numero) ->
          new PrenotazioneConCampo(
              leggiPrenotazione(riga, numero),
              new Campo(
                  riga.getLong("campo_id"),
                  riga.getString("campo_nome"),
                  TipoCampo.valueOf(riga.getString("campo_tipo"))));

  /**
   * Turno occupato del calendario.
   *
   * @param data giorno del turno
   * @param oraInizio ora di inizio
   */
  public record TurnoOccupato(LocalDate data, int oraInizio) {}

  private final JdbcClient jdbc;

  public PrenotazioneRepository(JdbcClient jdbc) {
    this.jdbc = jdbc;
  }

  /**
   * Inserisce una nuova prenotazione confermata.
   *
   * @param prenotazione dati della prenotazione (l'identificativo e' ignorato)
   * @return identificativo assegnato
   * @throws TurnoOccupatoException se il turno e' stato prenotato da un altro cliente
   * @throws CodiceGiaUsatoException se il codice generato era gia' presente
   */
  public long inserisci(Prenotazione prenotazione) {
    KeyHolder chiavi = new GeneratedKeyHolder();
    try {
      jdbc.sql(
              """
              INSERT INTO prenotazione (campo_id, data, ora_inizio, utente_id, nome_cliente,
                  email_cliente, cellulare_cliente, prezzo_centesimi, penale_centesimi,
                  penale_saldata, codice_prenotazione, stato, motivo_annullamento, annullata_il,
                  consenso_privacy_il, promemoria_inviato, creata_il)
              VALUES (:campo_id, :data, :ora_inizio, :utente_id, :nome_cliente, :email_cliente,
                  :cellulare_cliente, :prezzo_centesimi, :penale_centesimi, :penale_saldata,
                  :codice_prenotazione, :stato, NULL, NULL, :consenso_privacy_il,
                  :promemoria_inviato, :creata_il)
              """)
          .param("campo_id", prenotazione.campoId())
          .param("data", prenotazione.data().toString())
          .param("ora_inizio", prenotazione.oraInizio())
          .param("utente_id", prenotazione.utenteId())
          .param("nome_cliente", prenotazione.nomeCliente())
          .param("email_cliente", prenotazione.emailCliente())
          .param("cellulare_cliente", prenotazione.cellulareCliente())
          .param("prezzo_centesimi", prenotazione.prezzoCentesimi())
          .param("penale_centesimi", prenotazione.penaleCentesimi())
          .param("penale_saldata", prenotazione.penaleSaldata() ? 1 : 0)
          .param("codice_prenotazione", prenotazione.codicePrenotazione())
          .param("stato", prenotazione.stato().name())
          .param("consenso_privacy_il", Istanti.testo(prenotazione.consensoPrivacyIl()))
          .param("promemoria_inviato", prenotazione.promemoriaInviato() ? 1 : 0)
          .param("creata_il", Istanti.testo(prenotazione.creataIl()))
          .update(chiavi);
    } catch (DataAccessException e) {
      throw traduciViolazione(e);
    }
    Number chiave = chiavi.getKey();
    if (chiave == null) {
      throw new IllegalStateException("Identificativo della prenotazione non restituito.");
    }
    return chiave.longValue();
  }

  /** Prenotazione con il campo, cercata per identificativo. */
  public Optional<PrenotazioneConCampo> perId(long id) {
    return jdbc.sql(SELECT_CON_CAMPO + "WHERE p.id = :id")
        .param("id", id)
        .query(MAPPATURA_CON_CAMPO)
        .optional();
  }

  /**
   * Prenotazioni di un utente dal giorno indicato in poi, in ordine di data e ora crescenti.
   *
   * @param utenteId utente
   * @param dalGiorno primo giorno incluso
   */
  public List<PrenotazioneConCampo> perUtenteDalGiorno(String utenteId, LocalDate dalGiorno) {
    return jdbc.sql(
            SELECT_CON_CAMPO
                + "WHERE p.utente_id = :utente_id AND p.data >= :dal "
                + "ORDER BY p.data, p.ora_inizio, c.nome")
        .param("utente_id", utenteId)
        .param("dal", dalGiorno.toString())
        .query(MAPPATURA_CON_CAMPO)
        .list();
  }

  /**
   * Prenotazioni confermate di un utente dal giorno indicato in poi.
   *
   * @param utenteId utente
   * @param dalGiorno primo giorno incluso
   */
  public List<Prenotazione> confermateDalGiorno(String utenteId, LocalDate dalGiorno) {
    return jdbc.sql(
            "SELECT " + COLONNE + " FROM prenotazione p "
                + "WHERE p.utente_id = :utente_id AND p.data >= :dal AND p.stato = 'confermata' "
                + "ORDER BY p.data, p.ora_inizio")
        .param("utente_id", utenteId)
        .param("dal", dalGiorno.toString())
        .query(MAPPATURA)
        .list();
  }

  /**
   * Prenotazioni nell'intervallo di date, con stato facoltativo, in ordine di data e ora crescenti.
   *
   * @param dal primo giorno incluso
   * @param al ultimo giorno incluso
   * @param stato stato richiesto, oppure null per tutti
   */
  public List<PrenotazioneConCampo> perIntervallo(
      LocalDate dal, LocalDate al, StatoPrenotazione stato) {
    String filtroStato = stato == null ? "" : "AND p.stato = :stato ";
    var istruzione =
        jdbc.sql(
                SELECT_CON_CAMPO
                    + "WHERE p.data >= :dal AND p.data <= :al "
                    + filtroStato
                    + "ORDER BY p.data, p.ora_inizio, c.nome")
            .param("dal", dal.toString())
            .param("al", al.toString());
    if (stato != null) {
      istruzione = istruzione.param("stato", stato.name());
    }
    return istruzione.query(MAPPATURA_CON_CAMPO).list();
  }

  /** Vero se l'utente ha una penale maggiore di zero non ancora saldata. */
  public boolean haPenaleAperta(String utenteId) {
    Long quante =
        jdbc.sql(
                """
                SELECT COUNT(*) FROM prenotazione
                WHERE utente_id = :utente_id AND penale_centesimi > 0 AND penale_saldata = 0
                """)
            .param("utente_id", utenteId)
            .query(Long.class)
            .single();
    return quante != null && quante > 0;
  }

  /** Vero se esiste gia' una prenotazione confermata per quel campo, data e ora. */
  public boolean turnoOccupato(long campoId, LocalDate data, int oraInizio) {
    Long quante =
        jdbc.sql(
                """
                SELECT COUNT(*) FROM prenotazione
                WHERE campo_id = :campo_id AND data = :data AND ora_inizio = :ora_inizio
                  AND stato = 'confermata'
                """)
            .param("campo_id", campoId)
            .param("data", data.toString())
            .param("ora_inizio", oraInizio)
            .query(Long.class)
            .single();
    return quante != null && quante > 0;
  }

  /**
   * Turni confermati di un campo nell'intervallo di date.
   *
   * @param campoId campo
   * @param dal primo giorno incluso
   * @param al ultimo giorno incluso
   */
  public List<TurnoOccupato> turniOccupati(long campoId, LocalDate dal, LocalDate al) {
    return jdbc.sql(
            """
            SELECT data, ora_inizio FROM prenotazione
            WHERE campo_id = :campo_id AND data >= :dal AND data <= :al AND stato = 'confermata'
            """)
        .param("campo_id", campoId)
        .param("dal", dal.toString())
        .param("al", al.toString())
        .query(
            (riga, numero) ->
                new TurnoOccupato(
                    LocalDate.parse(riga.getString("data")), riga.getInt("ora_inizio")))
        .list();
  }

  /**
   * Prenotazioni confermate, non ancora avvisate, nei giorni indicati.
   *
   * @param dal primo giorno incluso
   * @param al ultimo giorno incluso
   */
  public List<Prenotazione> candidatePromemoria(LocalDate dal, LocalDate al) {
    return jdbc.sql(
            "SELECT " + COLONNE + " FROM prenotazione p "
                + "WHERE p.stato = 'confermata' AND p.promemoria_inviato = 0 "
                + "AND p.data >= :dal AND p.data <= :al ORDER BY p.data, p.ora_inizio")
        .param("dal", dal.toString())
        .param("al", al.toString())
        .query(MAPPATURA)
        .list();
  }

  /**
   * Segna il promemoria come elaborato, una sola volta.
   *
   * @param id prenotazione
   * @return vero se questa chiamata ha effettuato l'aggiornamento
   */
  public boolean segnaPromemoriaInviato(long id) {
    return jdbc.sql(
            "UPDATE prenotazione SET promemoria_inviato = 1 "
                + "WHERE id = :id AND promemoria_inviato = 0")
        .param("id", id)
        .update()
        > 0;
  }

  /**
   * Annulla una prenotazione confermata.
   *
   * @param id prenotazione
   * @param motivo motivo dell'annullamento
   * @param penaleCentesimi penale dovuta, 0 se non prevista
   * @param quando istante dell'annullamento
   * @return vero se la prenotazione era confermata ed e' stata annullata da questa chiamata
   */
  public boolean annulla(
      long id, MotivoAnnullamento motivo, int penaleCentesimi, Instant quando) {
    return jdbc.sql(
            """
            UPDATE prenotazione
            SET stato = 'annullata', motivo_annullamento = :motivo, annullata_il = :quando,
                penale_centesimi = :penale
            WHERE id = :id AND stato = 'confermata'
            """)
        .param("motivo", motivo.name())
        .param("quando", Istanti.testo(quando))
        .param("penale", penaleCentesimi)
        .param("id", id)
        .update()
        > 0;
  }

  private static Prenotazione leggiPrenotazione(ResultSet riga, int numero) throws SQLException {
    String motivo = riga.getString("motivo_annullamento");
    return new Prenotazione(
        riga.getLong("id"),
        riga.getLong("campo_id"),
        LocalDate.parse(riga.getString("data")),
        riga.getInt("ora_inizio"),
        riga.getString("utente_id"),
        riga.getString("nome_cliente"),
        riga.getString("email_cliente"),
        riga.getString("cellulare_cliente"),
        riga.getInt("prezzo_centesimi"),
        riga.getInt("penale_centesimi"),
        riga.getInt("penale_saldata") == 1,
        riga.getString("codice_prenotazione"),
        StatoPrenotazione.valueOf(riga.getString("stato")),
        motivo == null ? null : MotivoAnnullamento.valueOf(motivo),
        Istanti.istante(riga.getString("annullata_il")),
        Istanti.istante(riga.getString("consenso_privacy_il")),
        riga.getInt("promemoria_inviato") == 1,
        Istanti.istante(riga.getString("creata_il")));
  }

  private static RuntimeException traduciViolazione(DataAccessException e) {
    String messaggio = String.valueOf(e.getMostSpecificCause().getMessage());
    if (messaggio.contains("codice_prenotazione")) {
      return new CodiceGiaUsatoException("Codice di prenotazione gia' presente.", e);
    }
    if (messaggio.contains("UNIQUE constraint failed")) {
      return new TurnoOccupatoException("Turno gia' prenotato da un altro cliente.", e);
    }
    return e;
  }
}
