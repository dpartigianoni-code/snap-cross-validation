import type { ReactNode } from 'react';

/**
 * Messaggio annunciato ai lettori di schermo: gli errori con ruolo "alert", le conferme con ruolo
 * "status".
 */
export function Avviso({ tipo, children }: { tipo: 'errore' | 'conferma'; children: ReactNode }) {
  return (
    <p
      className={tipo === 'errore' ? 'avviso avviso-errore' : 'avviso avviso-conferma'}
      role={tipo === 'errore' ? 'alert' : 'status'}
    >
      {children}
    </p>
  );
}
