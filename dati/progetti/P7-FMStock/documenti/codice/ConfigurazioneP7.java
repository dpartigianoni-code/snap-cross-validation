// C:\tesi\repo\tesi-snap-P7\src\main\java\it\fmstock\p7\ConfigurazioneP7.java
package it.fmstock.p7;

import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.scheduling.annotation.EnableScheduling;

/**
 * Da importare nel contesto Spring del gestionale.
 * Utilizza il DataSource e la configurazione Spring MVC già esistenti.
 */
@Configuration(proxyBeanMethods = false)
@EnableScheduling
@Import({LetturaCodiceController.class, PuliziaAcquisti.class})
public class ConfigurazioneP7 {
}