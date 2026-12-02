package it.circolo.prenotacampo.dominio;

/** Motivo dell'annullamento di una prenotazione. */
public enum MotivoAnnullamento {
  /** Annullata dal cliente. */
  cliente("Annullata dal cliente"),
  /** Annullata dal gestore perche' il cliente non si e' presentato. */
  cliente_non_presentato("Cliente non presentato"),
  /** Annullata dal gestore. */
  gestore("Annullata dal gestore");

  private final String descrizione;

  MotivoAnnullamento(String descrizione) {
    this.descrizione = descrizione;
  }

  /** Testo mostrato all'utente e scritto nelle email. */
  public String descrizione() {
    return descrizione;
  }
}
