import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { alNonAutenticato, invia, leggi } from '../api/client';
import type { Identita, Ruolo } from '../api/tipi';

/**
 * Stato dell'accesso.
 *
 * Nel funzionamento reale l'accesso avviene sul sito del circolo: a una risposta 401 il frontend
 * reindirizza automaticamente alla pagina di accesso indicata dal server. In modalita simulata,
 * al posto del reindirizzamento, resta disponibile il comando di test "Accedi come".
 */
export type StatoIdentita =
  | { fase: 'caricamento' }
  | { fase: 'autenticato'; utente: Identita }
  | { fase: 'anonimo'; simulata: boolean };

interface ValoreContesto {
  stato: StatoIdentita;
  accediCome: (ruolo: Ruolo) => Promise<void>;
  aggiorna: () => Promise<void>;
}

const Contesto = createContext<ValoreContesto | null>(null);

export function FornitoreIdentita({ children }: { children: ReactNode }) {
  const [stato, setStato] = useState<StatoIdentita>({ fase: 'caricamento' });

  useEffect(() => {
    alNonAutenticato((dati) => {
      if (dati.modalita_identita === 'reale' && dati.url_accesso) {
        window.location.replace(dati.url_accesso);
        return;
      }
      setStato({ fase: 'anonimo', simulata: dati.modalita_identita === 'simulata' });
    });
    return () => alNonAutenticato(null);
  }, []);

  const aggiorna = useCallback(async () => {
    try {
      const utente = await leggi<Identita>('/api/identita');
      setStato({ fase: 'autenticato', utente });
    } catch {
      // Se la risposta era 401 lo stato è già stato aggiornato dal gestore registrato sopra.
      setStato((precedente) =>
        precedente.fase === 'anonimo' ? precedente : { fase: 'anonimo', simulata: false },
      );
    }
  }, []);

  useEffect(() => {
    void aggiorna();
  }, [aggiorna]);

  const accediCome = useCallback(async (ruolo: Ruolo) => {
    const utente = await invia<Identita>('/api/identita/simulata', { ruolo });
    setStato({ fase: 'autenticato', utente });
  }, []);

  const valore = useMemo<ValoreContesto>(
    () => ({ stato, accediCome, aggiorna }),
    [stato, accediCome, aggiorna],
  );

  return <Contesto.Provider value={valore}>{children}</Contesto.Provider>;
}

/** Stato dell'accesso e comandi collegati. */
export function usaIdentita(): ValoreContesto {
  const valore = useContext(Contesto);
  if (!valore) {
    throw new Error('usaIdentita richiede FornitoreIdentita.');
  }
  return valore;
}
