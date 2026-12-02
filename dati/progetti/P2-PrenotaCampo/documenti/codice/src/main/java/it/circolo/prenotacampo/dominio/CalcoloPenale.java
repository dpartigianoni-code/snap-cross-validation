package it.circolo.prenotacampo.dominio;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;

/**
 * Calcolo della penale e regole di annullamento: funzioni pure.
 *
 * <p>La penale, quando prevista, e' il 50% del prezzo del turno con arrotondamento "half-up".
 * L'annullamento del cliente e' gratuito se mancano piu' di 24 ore all'inizio del turno, comporta
 * la penale da 24 ore prima fino alla fine del turno e non e' piu' possibile dopo la fine del
 * turno. L'annullamento del gestore comporta la penale solo con il motivo "cliente non presentato",
 * ammesso dall'inizio del turno in poi.
 */
public final class CalcoloPenale {

  private static final BigDecimal QUOTA_PENALE = new BigDecimal("0.50");

  /** Anticipo entro il quale l'annullamento del cliente e' gratuito. */
  public static final Duration ANTICIPO_GRATUITO = Duration.ofHours(24);

  private CalcoloPenale() {}

  /** Esito possibile di una richiesta di annullamento da parte del cliente. */
  public enum EsitoAnnullamentoCliente {
    /** Annullamento immediato, senza penale. */
    gratuito,
    /** Annullamento possibile, con penale del 50% del prezzo. */
    con_penale,
    /** Annullamento non piu' possibile: il turno e' terminato. */
    non_consentito
  }

  /**
   * Penale in centesimi, pari al 50% del prezzo.
   *
   * @param prezzoCentesimi prezzo del turno
   * @return penale in centesimi
   */
  public static int penaleCentesimi(int prezzoCentesimi) {
    return BigDecimal.valueOf(prezzoCentesimi)
        .multiply(QUOTA_PENALE)
        .setScale(0, RoundingMode.HALF_UP)
        .intValueExact();
  }

  /**
   * Valuta l'annullamento richiesto dal cliente.
   *
   * @param adesso istante della richiesta
   * @param inizioTurno istante di inizio del turno
   * @param fineTurno istante di fine del turno
   * @return esito dell'annullamento
   */
  public static EsitoAnnullamentoCliente valutaAnnullamentoCliente(
      Instant adesso, Instant inizioTurno, Instant fineTurno) {
    if (!adesso.isBefore(fineTurno)) {
      return EsitoAnnullamentoCliente.non_consentito;
    }
    Duration anticipo = Duration.between(adesso, inizioTurno);
    if (anticipo.compareTo(ANTICIPO_GRATUITO) > 0) {
      return EsitoAnnullamentoCliente.gratuito;
    }
    return EsitoAnnullamentoCliente.con_penale;
  }

  /**
   * Penale dovuta per l'annullamento del cliente, 0 se non prevista.
   *
   * @param adesso istante della richiesta
   * @param inizioTurno istante di inizio del turno
   * @param fineTurno istante di fine del turno
   * @param prezzoCentesimi prezzo del turno
   * @return penale in centesimi
   */
  public static int penaleAnnullamentoCliente(
      Instant adesso, Instant inizioTurno, Instant fineTurno, int prezzoCentesimi) {
    return valutaAnnullamentoCliente(adesso, inizioTurno, fineTurno)
            == EsitoAnnullamentoCliente.con_penale
        ? penaleCentesimi(prezzoCentesimi)
        : 0;
  }

  /**
   * Penale dovuta per l'annullamento del gestore.
   *
   * @param motivo motivo scelto dal gestore
   * @param prezzoCentesimi prezzo del turno
   * @return penale in centesimi
   */
  public static int penaleAnnullamentoGestore(MotivoAnnullamento motivo, int prezzoCentesimi) {
    return motivo == MotivoAnnullamento.cliente_non_presentato
        ? penaleCentesimi(prezzoCentesimi)
        : 0;
  }

  /**
   * Vero se il motivo "cliente non presentato" e' selezionabile, cioe' dall'inizio del turno in
   * poi.
   *
   * @param adesso istante della richiesta
   * @param inizioTurno istante di inizio del turno
   * @return vero se il motivo e' ammesso
   */
  public static boolean clienteNonPresentatoAmmesso(Instant adesso, Instant inizioTurno) {
    return !adesso.isBefore(inizioTurno);
  }
}
