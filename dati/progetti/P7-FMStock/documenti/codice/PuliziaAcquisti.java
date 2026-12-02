// C:\tesi\repo\tesi-snap-P7\src\main\java\it\fmstock\p7\PuliziaAcquisti.java
package it.fmstock.p7;

import java.sql.Types;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.logging.Level;
import java.util.logging.Logger;

import javax.sql.DataSource;

import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

public class PuliziaAcquisti {

    private static final Logger LOG =
            Logger.getLogger(PuliziaAcquisti.class.getName());

    private static final ZoneId ZONA = ZoneId.of("Europe/Rome");

    private final NamedParameterJdbcTemplate jdbc;
    private final TransactionTemplate transazione;

    public PuliziaAcquisti(DataSource dataSource) {
        jdbc = new NamedParameterJdbcTemplate(dataSource);
        transazione = new TransactionTemplate(
                new DataSourceTransactionManager(dataSource)
        );
        transazione.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW
        );
    }

    @Scheduled(cron = "0 0 3 1 * *", zone = "Europe/Rome")
    public void esegui() {
        LocalDate dataLimite = LocalDate.now(ZONA).minusYears(2);

        try {
            Integer eliminate = transazione.execute(stato -> jdbc.update(
                    "DELETE FROM ACQUISTO WHERE DATA_ACQUISTO < :dataLimite",
                    new MapSqlParameterSource().addValue(
                            "dataLimite",
                            java.sql.Date.valueOf(dataLimite),
                            Types.DATE
                    )
            ));

            // Il log di successo viene scritto dopo il commit.
            LOG.log(
                    Level.INFO,
                    "Pulizia acquisti completata: soglia={0}, righe eliminate={1}",
                    new Object[]{dataLimite, eliminate}
            );
        } catch (RuntimeException e) {
            LOG.log(
                    Level.SEVERE,
                    "Pulizia acquisti fallita; transazione annullata, soglia="
                            + dataLimite,
                    e
            );
            throw e;
        }
    }
}