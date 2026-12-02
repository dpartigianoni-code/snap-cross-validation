package it.circolo.prenotacampo.persistenza;

import it.circolo.prenotacampo.dominio.Campo;
import it.circolo.prenotacampo.dominio.TipoCampo;
import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

/** Accesso ai campi del circolo. */
@Repository
public class CampoRepository {

  private static final RowMapper<Campo> MAPPATURA =
      (riga, numero) ->
          new Campo(
              riga.getLong("id"), riga.getString("nome"), TipoCampo.valueOf(riga.getString("tipo")));

  private final JdbcClient jdbc;

  public CampoRepository(JdbcClient jdbc) {
    this.jdbc = jdbc;
  }

  /** Tutti i campi, in ordine di identificativo. */
  public List<Campo> tutti() {
    return jdbc.sql("SELECT id, nome, tipo FROM campo ORDER BY id").query(MAPPATURA).list();
  }

  /** Campo con l'identificativo indicato. */
  public Optional<Campo> perId(long id) {
    return jdbc.sql("SELECT id, nome, tipo FROM campo WHERE id = :id")
        .param("id", id)
        .query(MAPPATURA)
        .optional();
  }
}
