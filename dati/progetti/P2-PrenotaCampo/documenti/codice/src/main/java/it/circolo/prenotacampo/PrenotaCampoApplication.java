package it.circolo.prenotacampo;

import it.circolo.prenotacampo.servizio.ServizioPromemoria;
import java.util.Arrays;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.scheduling.annotation.EnableScheduling;

/**
 * Avvio dell'applicazione.
 *
 * <p>Senza argomenti avvia il servizio web. Con l'argomento {@code --promemoria} esegue una sola
 * volta l'elaborazione dei promemoria, scrive il log ed esce.
 */
@SpringBootApplication
@EnableScheduling
public class PrenotaCampoApplication {

  /** Argomento di riga di comando per la singola esecuzione dei promemoria. */
  public static final String ARGOMENTO_PROMEMORIA = "--promemoria";

  private static final Logger log = LoggerFactory.getLogger(PrenotaCampoApplication.class);

  public static void main(String[] args) {
    if (Arrays.asList(args).contains(ARGOMENTO_PROMEMORIA)) {
      System.exit(eseguiSoloPromemoria(args));
    }
    SpringApplication.run(PrenotaCampoApplication.class, args);
  }

  private static int eseguiSoloPromemoria(String[] args) {
    SpringApplication applicazione = new SpringApplication(PrenotaCampoApplication.class);
    applicazione.setWebApplicationType(WebApplicationType.NONE);
    applicazione.setDefaultProperties(Map.of("app.promemoria.pianificato", "false"));
    try (ConfigurableApplicationContext contesto = applicazione.run(args)) {
      int inviati = contesto.getBean(ServizioPromemoria.class).esegui();
      log.info("Esecuzione singola dei promemoria terminata: {} promemoria elaborati.", inviati);
      return 0;
    } catch (RuntimeException e) {
      log.error("Esecuzione singola dei promemoria non riuscita.", e);
      return 1;
    }
  }
}
