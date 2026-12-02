package it.circolo.prenotacampo.dominio;

/** Tipo di campo, da cui dipende la tariffa oraria. */
public enum TipoCampo {
  /** Campo da tennis: 12 euro l'ora. */
  tennis(1200),
  /** Campo da padel: 16 euro l'ora. */
  padel(1600);

  private final int tariffaOrariaCentesimi;

  TipoCampo(int tariffaOrariaCentesimi) {
    this.tariffaOrariaCentesimi = tariffaOrariaCentesimi;
  }

  /** Tariffa oraria fissa, in centesimi, prima della maggiorazione serale. */
  public int tariffaOrariaCentesimi() {
    return tariffaOrariaCentesimi;
  }
}
