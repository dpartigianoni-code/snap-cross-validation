"""Scrittura di file Excel (.xlsx) direttamente (zip + XML), senza librerie esterne."""
import io
import re
import zipfile
from xml.sax.saxutils import escape


def nomi_progetti(progetti):
    """«P1» se il prefisso Pn del nome è unico tra i progetti, altrimenti il nome intero (es. due progetti P6)."""
    prefissi = {p["id"]: (re.match(r"P\d+(?![0-9])", p["nome"]) or re.match(r"P\d+(?![0-9])", p["id"])) for p in progetti}
    prefissi = {k: m.group(0) if m else None for k, m in prefissi.items()}
    conta = {}
    for v in prefissi.values():
        if v:
            conta[v] = conta.get(v, 0) + 1
    return {p["id"]: prefissi[p["id"]] if prefissi[p["id"]] and conta[prefissi[p["id"]]] == 1 else p["nome"]
            for p in progetti}



NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
DICHIARAZIONE = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_NON_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")
STILE_NORMALE, STILE_INTESTAZIONE, STILE_GRASSETTO, STILE_INTESTAZIONE_NUMERI, STILE_EVIDENZIATO = 0, 1, 2, 3, 4

STILI = (DICHIARAZIONE + f'<styleSheet xmlns="{NS}">'
         '<fonts count="2"><font><sz val="11"/><name val="Calibri"/><family val="2"/></font>'
         '<font><b/><sz val="11"/><name val="Calibri"/><family val="2"/></font></fonts>'
         '<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
         '<fill><patternFill patternType="solid"><fgColor rgb="FFDDE4EE"/><bgColor indexed="64"/></patternFill></fill>'
         '<fill><patternFill patternType="solid"><fgColor rgb="FFF2CEEF"/><bgColor indexed="64"/></patternFill></fill></fills>'
         '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>'
         '<border><left/><right/><top/><bottom style="thin"><color rgb="FF8A99AD"/></bottom><diagonal/></border></borders>'
         '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
         '<cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
         '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1"/>'
         '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
         '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" '
         'applyAlignment="1"><alignment horizontal="right"/></xf>'
         '<xf numFmtId="0" fontId="0" fillId="3" borderId="0" xfId="0" applyFill="1"/></cellXfs>'
         '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
         '</styleSheet>')


def _colonna(i):
    """0 → A, 25 → Z, 26 → AA."""
    lettere, n = "", i + 1
    while n:
        n, resto = divmod(n - 1, 26)
        lettere = chr(65 + resto) + lettere
    return lettere


def _cella(ref, valore, stile):
    attr_stile = f' s="{stile}"' if stile else ""
    if valore is None or valore == "":
        return ""
    if isinstance(valore, bool):
        valore = "sì" if valore else "no"
    if isinstance(valore, (int, float)):
        if valore != valore or valore in (float("inf"), float("-inf")):
            return ""
        testo = str(int(valore)) if float(valore).is_integer() else repr(float(valore))
        return f'<c r="{ref}"{attr_stile}><v>{testo}</v></c>'
    testo = _NON_XML.sub("", str(valore))[:32767]
    spazi = ' xml:space="preserve"' if testo != testo.strip() or "\n" in testo else ""
    return f'<c r="{ref}"{attr_stile} t="inlineStr"><is><t{spazi}>{escape(testo)}</t></is></c>'


def _foglio(intestazione, righe_foglio, larghezze, colonne_in_grassetto, righe_evidenziate=()):
    ultima = f"{_colonna(len(intestazione) - 1)}{len(righe_foglio) + 1}"
    colonne = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(larghezze))
    # intestazione allineata a destra sopra le colonne di soli numeri, come i valori
    numeriche = {i for i in range(len(intestazione))
                 if any(len(r) > i and r[i] not in (None, "") for r in righe_foglio)
                 and all(len(r) <= i or r[i] in (None, "") or isinstance(r[i], (int, float)) for r in righe_foglio)}
    xml_righe = ['<row r="1">' + "".join(_cella(f"{_colonna(i)}1", h, STILE_INTESTAZIONE_NUMERI if i in numeriche
                                                else STILE_INTESTAZIONE) for i, h in enumerate(intestazione)) + "</row>"]
    for n, riga in enumerate(righe_foglio, start=2):
        if n - 2 in righe_evidenziate:   # tutta la riga colorata, anche le celle vuote
            celle = "".join(_cella(f"{_colonna(i)}{n}", v, STILE_EVIDENZIATO) or f'<c r="{_colonna(i)}{n}" s="{STILE_EVIDENZIATO}"/>'
                            for i, v in enumerate(list(riga) + [None] * (len(intestazione) - len(riga))))
            xml_righe.append(f'<row r="{n}">{celle}</row>')
            continue
        celle = "".join(_cella(f"{_colonna(i)}{n}", v, STILE_GRASSETTO if i in colonne_in_grassetto else STILE_NORMALE)
                        for i, v in enumerate(riga))
        xml_righe.append(f'<row r="{n}">{celle}</row>')
    return (DICHIARAZIONE + f'<worksheet xmlns="{NS}" xmlns:r="{NS_R}">'
            f'<dimension ref="A1:{ultima}"/>'
            '<sheetViews><sheetView workbookViewId="0">'
            '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
            '<selection pane="bottomLeft" activeCell="A2" sqref="A2"/></sheetView></sheetViews>'
            '<sheetFormatPr defaultRowHeight="15"/>'
            f'<cols>{colonne}</cols><sheetData>{"".join(xml_righe)}</sheetData>'
            f'<autoFilter ref="A1:{ultima}"/>'
            '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>'
            '</worksheet>'), ultima


def xlsx(fogli, colonne_in_grassetto=()):
    """fogli: [(nome, intestazione, righe, larghezze)] oppure con un quinto elemento, gli indici (da 0) delle righe
    da colorare. Restituisce i byte del file .xlsx."""
    xml_fogli, nomi_definiti = [], []
    for i, (nome, intestazione, righe_foglio, larghezze, *evidenziate) in enumerate(fogli):
        xml, ultima = _foglio(intestazione, righe_foglio, larghezze, set(colonne_in_grassetto),
                              set(evidenziate[0]) if evidenziate else set())
        xml_fogli.append(xml)
        colonna, riga = re.match(r"([A-Z]+)(\d+)", ultima).groups()
        nome_xml = escape(nome.replace("'", "''"))
        nomi_definiti.append(f'<definedName name="_xlnm._FilterDatabase" localSheetId="{i}" hidden="1">'
                             f"'{nome_xml}'!$A$1:${colonna}${riga}</definedName>")
    sheets = "".join(f'<sheet name="{escape(nome)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>'
                     for i, (nome, *_resto) in enumerate(fogli))
    workbook = (DICHIARAZIONE + f'<workbook xmlns="{NS}" xmlns:r="{NS_R}">'
                '<bookViews><workbookView xWindow="0" yWindow="0" windowWidth="28800" windowHeight="15000"/></bookViews>'
                f'<sheets>{sheets}</sheets><definedNames>{"".join(nomi_definiti)}</definedNames></workbook>')
    rel_fogli = "".join(f'<Relationship Id="rId{i + 1}" Type="{NS_R}/worksheet" Target="worksheets/sheet{i + 1}.xml"/>'
                        for i in range(len(fogli)))
    rel_workbook = (DICHIARAZIONE + f'<Relationships xmlns="{NS_PKG}">{rel_fogli}'
                    f'<Relationship Id="rId{len(fogli) + 1}" Type="{NS_R}/styles" Target="styles.xml"/></Relationships>')
    tipi_fogli = "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" '
                         'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                         for i in range(len(fogli)))
    content_types = (DICHIARAZIONE + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="xml" ContentType="application/xml"/>'
                     '<Override PartName="/xl/workbook.xml" '
                     'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                     f'{tipi_fogli}'
                     '<Override PartName="/xl/styles.xml" '
                     'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')
    rels = (DICHIARAZIONE + f'<Relationships xmlns="{NS_PKG}"><Relationship Id="rId1" '
            f'Type="{NS_R}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", rel_workbook)
        z.writestr("xl/styles.xml", STILI)
        for i, xml in enumerate(xml_fogli):
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", xml)
    return buffer.getvalue()
