import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { App } from './App';
import { FornitoreIdentita } from './contesto/ContestoIdentita';
import './stili.css';

const radice = document.getElementById('radice');
if (!radice) {
  throw new Error('Elemento radice non trovato.');
}

createRoot(radice).render(
  <StrictMode>
    <BrowserRouter>
      <FornitoreIdentita>
        <App />
      </FornitoreIdentita>
    </BrowserRouter>
  </StrictMode>,
);
