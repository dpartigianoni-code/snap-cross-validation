import { Route, Routes } from 'react-router-dom';
import { Intestazione } from './componenti/Intestazione';
import { Protetta } from './componenti/Protetta';
import { PaginaCalendario } from './pagine/PaginaCalendario';
import { PaginaGestore } from './pagine/PaginaGestore';
import { PaginaInformativaPrivacy } from './pagine/PaginaInformativaPrivacy';
import { PaginaMiePrenotazioni } from './pagine/PaginaMiePrenotazioni';
import { PaginaPrenotazione } from './pagine/PaginaPrenotazione';

/** Struttura delle pagine e regole di accesso. */
export function App() {
  return (
    <>
      <a className="salta-al-contenuto" href="#contenuto">
        Vai al contenuto
      </a>
      <Intestazione />
      <main id="contenuto" className="contenuto">
        <Routes>
          <Route path="/informativa-privacy" element={<PaginaInformativaPrivacy />} />
          <Route
            path="/"
            element={
              <Protetta>
                <PaginaCalendario />
              </Protetta>
            }
          />
          <Route
            path="/prenota"
            element={
              <Protetta ruolo="cliente">
                <PaginaPrenotazione />
              </Protetta>
            }
          />
          <Route
            path="/mie-prenotazioni"
            element={
              <Protetta ruolo="cliente">
                <PaginaMiePrenotazioni />
              </Protetta>
            }
          />
          <Route
            path="/gestore"
            element={
              <Protetta ruolo="gestore">
                <PaginaGestore />
              </Protetta>
            }
          />
        </Routes>
      </main>
    </>
  );
}
