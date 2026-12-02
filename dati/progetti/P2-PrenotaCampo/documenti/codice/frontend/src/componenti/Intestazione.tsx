import { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { usaIdentita } from '../contesto/ContestoIdentita';
import type { Ruolo } from '../api/tipi';

const RUOLI: { valore: Ruolo; etichetta: string }[] = [
  { valore: 'cliente', etichetta: 'Cliente' },
  { valore: 'gestore', etichetta: 'Gestore' },
];

/** Testata con la navigazione del ruolo e, in modalita simulata, il comando di test "Accedi come". */
export function Intestazione() {
  const { stato, accediCome } = usaIdentita();
  const [errore, setErrore] = useState<string | null>(null);

  const utente = stato.fase === 'autenticato' ? stato.utente : null;
  const simulata = stato.fase === 'autenticato' ? stato.utente.simulata : stato.fase === 'anonimo' && stato.simulata;

  async function cambiaRuolo(ruolo: Ruolo) {
    setErrore(null);
    try {
      await accediCome(ruolo);
    } catch {
      setErrore('Non è stato possibile cambiare utente. Riprova.');
    }
  }

  return (
    <header className="intestazione">
      <div className="intestazione-riga">
        <p className="marchio">PrenotaCampo</p>
        {utente && (
          <nav aria-label="Navigazione principale">
            <ul className="menu">
              <li>
                <NavLink to="/" end>
                  Calendario
                </NavLink>
              </li>
              {utente.ruolo === 'cliente' && (
                <li>
                  <NavLink to="/mie-prenotazioni">Le mie prenotazioni</NavLink>
                </li>
              )}
              {utente.ruolo === 'gestore' && (
                <li>
                  <NavLink to="/gestore">Elenco prenotazioni</NavLink>
                </li>
              )}
            </ul>
          </nav>
        )}
      </div>

      <div className="intestazione-riga intestazione-utente">
        {utente && (
          <p className="utente">
            {utente.nome} ({utente.ruolo === 'cliente' ? 'cliente' : 'gestore'}) &ndash;{' '}
            {utente.email}
          </p>
        )}
        {simulata && (
          <div className="accedi-come" role="group" aria-labelledby="accedi-come-etichetta">
            <span id="accedi-come-etichetta" className="accedi-come-etichetta">
              Accedi come
            </span>
            {RUOLI.map((ruolo) => (
              <button
                key={ruolo.valore}
                type="button"
                aria-pressed={utente?.ruolo === ruolo.valore}
                onClick={() => void cambiaRuolo(ruolo.valore)}
              >
                {ruolo.etichetta}
              </button>
            ))}
          </div>
        )}
      </div>
      {errore && (
        <p className="avviso avviso-errore" role="alert">
          {errore}
        </p>
      )}
    </header>
  );
}
