import type { ReactNode } from 'react';
import { usaIdentita } from '../contesto/ContestoIdentita';
import type { Ruolo } from '../api/tipi';

/**
 * Mostra il contenuto solo a un utente autenticato e, se richiesto, solo con un certo ruolo.
 *
 * Chi non ha fatto l'accesso viene reindirizzato alla pagina di accesso del sito del circolo dal
 * client dei servizi REST; in modalita simulata resta in questa pagina e usa il comando di test
 * "Accedi come" presente in testata.
 */
export function Protetta({ ruolo, children }: { ruolo?: Ruolo; children: ReactNode }) {
  const { stato } = usaIdentita();

  if (stato.fase === 'caricamento') {
    return <p role="status">Caricamento in corso…</p>;
  }
  if (stato.fase === 'anonimo') {
    return (
      <p role="status">
        {stato.simulata
          ? 'Per continuare scegli un utente con il comando "Accedi come" in alto a destra.'
          : 'Accesso richiesto: ti stiamo portando alla pagina di accesso del circolo.'}
      </p>
    );
  }
  if (ruolo && stato.utente.ruolo !== ruolo) {
    return (
      <p role="alert">
        {ruolo === 'gestore'
          ? 'Questa pagina è riservata al gestore.'
          : 'Questa pagina è riservata ai clienti.'}
      </p>
    );
  }
  return <>{children}</>;
}
