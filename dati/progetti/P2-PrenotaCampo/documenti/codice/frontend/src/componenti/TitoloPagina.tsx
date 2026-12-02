import { useEffect, useRef } from 'react';

/**
 * Titolo della pagina: a ogni cambio di pagina il focus si sposta sul titolo, cosi' chi usa la
 * tastiera o un lettore di schermo sa dove si trova.
 */
export function TitoloPagina({ testo }: { testo: string }) {
  const titolo = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    document.title = `${testo} - PrenotaCampo`;
    titolo.current?.focus();
  }, [testo]);

  return (
    <h1 className="titolo-pagina" tabIndex={-1} ref={titolo}>
      {testo}
    </h1>
  );
}
