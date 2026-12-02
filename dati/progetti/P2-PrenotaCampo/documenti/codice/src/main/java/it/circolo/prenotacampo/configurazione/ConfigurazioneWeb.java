package it.circolo.prenotacampo.configurazione;

import it.circolo.prenotacampo.dominio.OrarioItalia;
import java.time.Clock;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** Componenti di base condivisi dall'applicazione. */
@Configuration
@EnableConfigurationProperties(ProprietaApplicazione.class)
public class ConfigurazioneWeb {

  /** Orologio unico dell'applicazione, in ora italiana. */
  @Bean
  Clock orologio() {
    return Clock.system(OrarioItalia.ZONA);
  }
}
