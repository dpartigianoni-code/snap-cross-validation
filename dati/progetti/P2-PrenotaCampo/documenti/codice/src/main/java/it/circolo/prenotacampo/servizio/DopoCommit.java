package it.circolo.prenotacampo.servizio;

import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

/** Esecuzione di un'azione soltanto dopo la conclusione positiva della transazione in corso. */
public final class DopoCommit {

  private DopoCommit() {}

  /**
   * Esegue l'azione dopo il commit della transazione in corso; se non c'è una transazione attiva
   * l'azione è eseguita subito.
   *
   * @param azione azione da eseguire
   */
  public static void esegui(Runnable azione) {
    if (!TransactionSynchronizationManager.isSynchronizationActive()) {
      azione.run();
      return;
    }
    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
          @Override
          public void afterCommit() {
            azione.run();
          }
        });
  }
}
