import { useId, useState } from 'react';
import type { ReactNode } from 'react';

/**
 * Icona "?" con una spiegazione che si apre e si chiude.
 *
 * E' un pulsante, quindi raggiungibile e azionabile con la sola tastiera; il testo nascosto
 * descrive a cosa si riferisce la spiegazione.
 */
export function Aiuto({ etichetta, children }: { etichetta: string; children: ReactNode }) {
  const [aperto, setAperto] = useState(false);
  const idPannello = useId();

  return (
    <span className="aiuto">
      <button
        type="button"
        className="aiuto-pulsante"
        aria-expanded={aperto}
        aria-controls={idPannello}
        onClick={() => setAperto((valore) => !valore)}
      >
        <span aria-hidden="true">?</span>
        <span className="solo-lettori">{etichetta}</span>
      </button>
      <span id={idPannello} className="aiuto-pannello" hidden={!aperto}>
        {children}
      </span>
    </span>
  );
}
