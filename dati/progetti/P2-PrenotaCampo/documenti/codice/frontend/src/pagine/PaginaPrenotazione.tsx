import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { ErroreApi, invia, leggi } from '../api/client';
import type { Campo, RispostaPrenotazione } from '../api/tipi';
import { Avviso } from '../componenti/Avviso';
import { TitoloPagina } from '../componenti/TitoloPagina';
import { usaIdentita } from '../contesto/ContestoIdentita';
import { dataLunga, euro, turno } from '../utili/formato';
import { CELLULARE, normalizzaCellulare, prezzoCentesimi } from '../utili/tariffe';

/** Modulo di prenotazione: l'invio crea direttamente la prenotazione. */
export function PaginaPrenotazione() {
  const { stato } = usaIdentita();
  const utente = stato.fase === 'autenticato' ? stato.utente : null;
  const [parametri] = useSearchParams();
  const naviga = useNavigate();

  const campoId = Number(parametri.get('campo_id'));
  const data = parametri.get('data') ?? '';
  const oraInizio = Number(parametri.get('ora'));
  const turnoValido =
    Number.isInteger(campoId) &&
    campoId > 0 &&
    /^\d{4}-\d{2}-\d{2}$/.test(data) &&
    Number.isInteger(oraInizio) &&
    oraInizio >= 8 &&
    oraInizio <= 21;

  const [campo, setCampo] = useState<Campo | null>(null);
  const [cellulare, setCellulare] = useState('');
  const [consenso, setConsenso] = useState(false);
  const [errore, setErrore] = useState<string | null>(null);
  const [erroreCellulare, setErroreCellulare] = useState<string | null>(null);
  const [erroreConsenso, setErroreConsenso] = useState<string | null>(null);
  const [inInvio, setInInvio] = useState(false);

  useEffect(() => {
    setCellulare(utente?.cellulare ?? '');
  }, [utente?.cellulare]);

  useEffect(() => {
    if (!turnoValido) {
      return;
    }
    let annullato = false;
    leggi<Campo[]>('/api/campi')
      .then((elenco) => {
        if (!annullato) {
          setCampo(elenco.find((voce) => voce.id === campoId) ?? null);
        }
      })
      .catch(() => {
        if (!annullato) {
          setErrore('Non è stato possibile leggere i dati del campo. Riprova.');
        }
      });
    return () => {
      annullato = true;
    };
  }, [campoId, turnoValido]);

  if (!turnoValido) {
    return (
      <section>
        <TitoloPagina testo="Prenotazione" />
        <Avviso tipo="errore">
          Turno non indicato: scegli un turno libero dal calendario.
        </Avviso>
        <p>
          <Link to="/">Torna al calendario</Link>
        </p>
      </section>
    );
  }

  async function invioModulo(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    setErrore(null);

    const numero = normalizzaCellulare(cellulare);
    const numeroNonValido = !CELLULARE.test(numero)
      ? 'Indica un cellulare che inizia con +39 seguito da 9 o 10 cifre.'
      : null;
    const consensoNonDato = !consenso
      ? 'Devi accettare l’informativa privacy per poter prenotare.'
      : null;
    setErroreCellulare(numeroNonValido);
    setErroreConsenso(consensoNonDato);
    if (numeroNonValido || consensoNonDato) {
      setErrore('Controlla i dati indicati: alcuni campi non sono validi.');
      return;
    }

    setInInvio(true);
    try {
      const creata = await invia<RispostaPrenotazione>('/api/prenotazioni', {
        campo_id: campoId,
        data,
        ora_inizio: oraInizio,
        cellulare: numero,
        consenso_privacy: true,
      });
      naviga('/mie-prenotazioni', {
        replace: true,
        state: {
          messaggio: `Prenotazione confermata: ${creata.campo_nome}, ${dataLunga(
            creata.data,
          )}, turno ${turno(creata.ora_inizio)}. Codice ${
            creata.codice_prenotazione
          }. Ti abbiamo inviato un’email con la ricevuta e il file per il calendario.`,
        },
      });
    } catch (e: unknown) {
      setErrore(
        e instanceof ErroreApi
          ? e.message
          : 'Non è stato possibile completare la prenotazione. Riprova.',
      );
      setInInvio(false);
    }
  }

  const prezzo = campo ? prezzoCentesimi(campo.tipo, oraInizio) : null;

  return (
    <section>
      <TitoloPagina testo="Prenota un turno" />

      {errore && <Avviso tipo="errore">{errore}</Avviso>}

      <dl className="riepilogo-turno">
        <dt>Campo</dt>
        <dd>{campo ? campo.nome : '…'}</dd>
        <dt>Data</dt>
        <dd>{dataLunga(data)}</dd>
        <dt>Turno (ora italiana)</dt>
        <dd>{turno(oraInizio)}</dd>
        <dt>Prezzo</dt>
        <dd>{prezzo === null ? '…' : euro(prezzo)}</dd>
        <dt>Nome</dt>
        <dd>{utente ? utente.nome : ''}</dd>
        <dt>Email</dt>
        <dd>{utente ? utente.email : ''}</dd>
      </dl>
      <p className="nota">
        Nome ed email provengono dal tuo profilo sul sito del circolo e non sono modificabili qui.
      </p>

      <form onSubmit={(evento) => void invioModulo(evento)} noValidate>
        <div className="campo-modulo">
          <label htmlFor="cellulare">Cellulare</label>
          <input
            id="cellulare"
            name="cellulare"
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            required
            value={cellulare}
            aria-describedby={
              erroreCellulare ? 'aiuto-cellulare errore-cellulare' : 'aiuto-cellulare'
            }
            aria-invalid={erroreCellulare ? true : undefined}
            onChange={(evento) => setCellulare(evento.target.value)}
          />
          <p id="aiuto-cellulare" className="aiuto-campo">
            Formato richiesto: +39 seguito da 9 o 10 cifre, per esempio +393351234567.
          </p>
          {erroreCellulare && (
            <p id="errore-cellulare" className="errore-campo" role="alert">
              {erroreCellulare}
            </p>
          )}
        </div>

        <div className="campo-modulo campo-consenso">
          <input
            id="consenso"
            name="consenso"
            type="checkbox"
            checked={consenso}
            aria-describedby={erroreConsenso ? 'errore-consenso' : undefined}
            aria-invalid={erroreConsenso ? true : undefined}
            onChange={(evento) => setConsenso(evento.target.checked)}
          />
          <label htmlFor="consenso">
            Ho letto e accetto l&apos;
            <Link to="/informativa-privacy" target="_blank" rel="noopener noreferrer">
              informativa privacy (si apre in una nuova finestra)
            </Link>
          </label>
          {erroreConsenso && (
            <p id="errore-consenso" className="errore-campo" role="alert">
              {erroreConsenso}
            </p>
          )}
        </div>

        <div className="azioni">
          <button type="submit" disabled={inInvio}>
            {inInvio ? 'Invio in corso…' : 'Prenota'}
          </button>
          <Link to="/">Torna al calendario</Link>
        </div>
      </form>
    </section>
  );
}
