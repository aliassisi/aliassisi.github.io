#!/usr/bin/env python3
"""Fill the main content of the course pages from data/alia.json.

Usage:
  python3 -I .github/scripts/build_corsi.py SITE_DIR [--oggi YYYY-MM-DD]

Each course page keeps its WordPress page markup: header, menu, footer,
language links, global CSS and JS. Only the content of <div id="main"> is
replaced, with a template filled from the course's block in
SITE_DIR/data/alia.json:
  Italian pages ("pagine"):       .github/templates/corso-contenuto.html
  English pages ("en"."pagine"):  .github/templates/corso-contenuto-en.html
Fields in a course's "en" block replace the Italian ones for English pages.
The private and online lessons pages come from the "privati" and "online"
blocks. Their "modello" names the template: corso-privato.html and
corso-privato-en.html, corso-online.html and corso-online-en.html.
The "Piano piano" pages (English: "At ease") come from the
"online_piano_piano" block and corso-piano-piano.html, corso-piano-piano-en.html.
The Italian&Calendimaggio pages come from the "calendimaggio" block and
corso-calendimaggio.html, corso-calendimaggio-en.html. A language with no
"pagine" is skipped.
The "Altri corsi" boxes come from SITE_DIR/data/related-courses.json
(see build_related.py).
The enrolment buttons open the configurator with the course already chosen
(see build_configuratore.py).
The page head gets a link to assets/alia/alia-course.css
(source: .github/templates/alia-course.css).

The closing dates on calendar-and-fees and en/calendar-and-fees come from
"chiusure" as well, between <!-- chiusure:start --> and <!-- chiusure:end -->.
Their start dates come from "date_inizio": the list (between <!-- date-inizio:start -->
and <!-- date-inizio:end -->) and the menu of the calculator (date-calcolatore).
"date_inizio_note" adds a line under a year in the list.

Start dates before today are left out, and so are closures that have ended.
--oggi sets "today", for tests.

Safe to run again on a page it already changed. Run it after editing data/alia.json.
"""
import argparse
import datetime
import html
import importlib.util
import json
import os
import re
import sys
from urllib.parse import quote, urlencode

HERE = os.path.dirname(os.path.abspath(__file__))
# python3 -I leaves the script's folder out of sys.path; load build_related.py by path.
_spec = importlib.util.spec_from_file_location("build_related", os.path.join(HERE, "build_related.py"))
related = importlib.util.module_from_spec(_spec)
sys.dont_write_bytecode = True
_spec.loader.exec_module(related)
TEMPLATES = os.path.join(HERE, "..", "templates")
CSS_OUT = os.path.join("assets", "alia", "alia-course.css")
INIZIO, FINE = "<!-- ali-course -->", "<!-- /ali-course -->"
# From a course page (product/x or en/product/x) to the configurator of its language.
CONFIGURATORE = "../../configuratore/index.html"
SLOT_MATTINA = 4
# The Calendar and Fees pages get their closing dates from "chiusure" too.
CALENDARIO = {"it": "calendar-and-fees", "en": "en/calendar-and-fees"}
CHIUSURE_INIZIO, CHIUSURE_FINE = "<!-- chiusure:start -->", "<!-- chiusure:end -->"

LINGUE = {
    "it": {
        "modello": "corso-contenuto.html",
        "iscriviti": "Iscriviti", "formula": "Formula",
        "a_testa": "{p} € a studente", "decimali": ",",
        "mesi": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
                 "agosto", "settembre", "ottobre", "novembre", "dicembre"],
        "giorni": ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì"],
        "lezione": "lezione", "lezioni": "lezioni",
        "libero": "libero", "mattina": "mattina", "pomeriggio": "pomeriggio",
        "al_mattino": " al mattino", "ind_pomeriggio": " individuali al pomeriggio",
        "mix": "{g} di gruppo + {i} individuali",
        "durata": "ogni lezione dura 50 minuti", "durata_mix": "{mix}, da 50 minuti",
        "prezzi": "di gruppo · 50 minuti ciascuna", "prezzi_mix": "{mix} · 50 minuti ciascuna",
        "sett": "sett.", "sett_plur": "sett.",
        "nessuna_data": "Nuove date in arrivo. Scrivici per sapere quando inizia il prossimo corso.",
        "libro_titolo": "Materiale didattico", "copertina": "Copertina di {t}",
        "temi_titolo": "I temi", "iscriviti_tema": "Iscriviti con questo tema",
        "info": "Richiesta di informazioni",
        "meeting": "Parliamone online", "meeting_passo": "Richiedi un meeting",
        "meeting_scegli": "Un incontro online per parlare del corso. Scegli uno o due orari (ora italiana):",
        "meeting_altro": "Altro:", "meeting_altro_nota": "Altro giorno e orario",
        "meeting_errore": "Scegli almeno un orario.", "meeting_invia": "Scrivi l’email",
    },
    "en": {
        "modello": "corso-contenuto-en.html",
        "iscriviti": "Enrol", "formula": "Format",
        "a_testa": "{p} € per student", "decimali": ".",
        "mesi": ["January", "February", "March", "April", "May", "June", "July",
                 "August", "September", "October", "November", "December"],
        "giorni": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
        "lezione": "lesson", "lezioni": "lessons",
        "libero": "free", "mattina": "morning", "pomeriggio": "afternoon",
        "al_mattino": " in the morning", "ind_pomeriggio": " (one-to-one) in the afternoon",
        "mix": "{g} group + {i} one-to-one",
        "durata": "each lesson lasts 50 minutes", "durata_mix": "{mix}, 50 minutes each",
        "prezzi": "group · 50 minutes each", "prezzi_mix": "{mix} · 50 minutes each",
        "sett": "wk", "sett_plur": "wks",
        "nessuna_data": "New dates coming soon. Write to us to find out when the next course starts.",
        "libro_titolo": "Course materials", "copertina": "Cover of {t}",
        "temi_titolo": "The themes", "iscriviti_tema": "Enrol with this theme",
        "info": "Information request",
        "meeting": "Let’s talk online", "meeting_passo": "Request a meeting",
        "meeting_scegli": "An online meeting to talk about the course. Choose one or two time slots (Italy time):",
        "meeting_altro": "Other:", "meeting_altro_nota": "Another day and time",
        "meeting_errore": "Choose at least one time slot.", "meeting_invia": "Write the email",
    },
}

EMAIL = "info@aliassisi.it"
# The time slots of "Parliamone online", on every course page: how the (English)
# email says them, then the Italian and the English page.
ORARI_MEETING = [
    ("Thursday 10:30 AM - 11:00 AM", "Giovedì 10:30 – 11:00", "Thursday 10:30 – 11:00 AM"),
    ("Thursday 11:30 AM - 12:00 PM", "Giovedì 11:30 – 12:00", "Thursday 11:30 AM – 12:00 PM"),
    ("Thursday 4:00 PM - 4:30 PM", "Giovedì 16:00 – 16:30", "Thursday 4:00 – 4:30 PM"),
]


def esc(s):
    return html.escape(s, quote=True)


def data(s):
    return datetime.date.fromisoformat(s)


def lezioni(n, L):
    return f"{n} {L['lezione'] if n == 1 else L['lezioni']}"


def cella(giorno, n, slot, quando, L):
    if not n:
        return (f'<div class="pm" role="cell" aria-label="{giorno[0].upper() + giorno[1:]}: '
                f'{L[quando]} {L["libero"]}">{L["libero"]}</div>')
    bars = '<i class="on"></i>' * n + "<i></i>" * (slot - n)
    tipo = L["al_mattino"] if quando == "mattina" else L["ind_pomeriggio"]
    return (f'<div class="am" role="cell" aria-label="{giorno[0].upper() + giorno[1:]}: '
            f'{lezioni(n, L)}{tipo}"><span class="bars">{bars}</span>'
            f'<span class="n">{lezioni(n, L)}</span></div>')


def riga(conti, quando, L):
    slot = max([SLOT_MATTINA if quando == "mattina" else 0] + conti)
    return "".join(cella(g, n, slot, quando, L) for g, n in zip(L["giorni"], conti))



def date_inizio(date, oggi, L):
    anni = {}
    for d in date:
        if d >= oggi:
            anni.setdefault(d.year, []).append(f"<li>{d.day} {L['mesi'][d.month - 1]}</li>")
    if not anni:
        return f"          <p>{L['nessuna_data']}</p>"
    righe = []
    for anno, li in anni.items():
        righe.append(f"          <h3>{anno}</h3>")
        if len(li) == 1:
            righe.append(f'          <ul class="dates">{li[0]}</ul>')
        else:
            righe.append('          <ul class="dates">')
            for i in range(0, len(li), 6):
                righe.append("            " + "".join(li[i:i + 6]))
            righe.append("          </ul>")
    return "\n".join(righe)


def periodo(a, b, L):
    M = L["mesi"]
    if a == b:
        return f"{a.day} {M[a.month - 1]}"
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.day}–{b.day} {M[a.month - 1]}"
    if a.year == b.year:
        return f"{a.day} {M[a.month - 1]} – {b.day} {M[b.month - 1]}"
    return f"{a.day} {M[a.month - 1]} {a.year} – {b.day} {M[b.month - 1]} {b.year}"


def iscrizione(corso, **scelte):
    """The configurator link for a course; scelte preselect a theme or a row."""
    return CONFIGURATORE + "?" + urlencode({"corso": corso, **scelte})


def mailto(oggetto, testo=""):
    url = f"mailto:{EMAIL}?subject={quote(oggetto)}"
    return url + (f"&body={quote(testo.replace(chr(10), chr(13) + chr(10)))}" if testo else "")


def scrivici(nome, L):
    """The link of "Scrivici": the subject says which course it is about."""
    return esc(mailto(f"{L['info']}: {nome}"))


def meeting(nome_en, lingua, stile="line", testo_bottone="meeting"):
    """The "Parliamone online" button. The online course page has it under the
    heading "Parliamone", so there it says "Richiedi un meeting". It opens the choice of time slots; the
    email is in English on both languages' pages. meeting.js fills it in."""
    L = LINGUE[lingua]
    testo = ("Hello,\nI would like an online meeting to talk about my course.\n\nFull name: \n"
             "Preferred time (Italy time): \nTime zone (city or country): \n\nThank you")
    righe = ['<details class="meeting">', f'  <summary class="btn {stile}">{L[testo_bottone]}</summary>',
             "  <fieldset>", f'    <legend>{L["meeting_scegli"]}</legend>']
    righe += [f'    <label><input type="checkbox" value="{v}"> {it if lingua == "it" else en}</label>'
              for v, it, en in ORARI_MEETING]
    righe += [f'    <label><input type="checkbox" value=""> {L["meeting_altro"]}</label>',
              f'    <input type="text" maxlength="120" aria-label="{L["meeting_altro_nota"]}">',
              "  </fieldset>", f'  <p class="meeting-err" role="alert" hidden>{L["meeting_errore"]}</p>',
              f'  <a class="btn small" href="{esc(mailto(nome_en + ": meeting request", testo))}">{L["meeting_invia"]}</a>',
              "</details>"]
    return "\n".join(righe)


def meeting_js():
    with open(os.path.join(TEMPLATES, "meeting.js"), encoding="utf-8") as f:
        return f"<script>\n{f.read()}</script>\n"


def libro(b, L):
    """The section on a course's own book, or nothing if the course has none.
    b: {"titolo", "copertina", "testo": [...], "voci": [...], "dopo": [...]}"""
    if not b:
        return ""
    righe = ['  <section id="libro">', '    <div class="wrap">',
             f'      <h2>{L["libro_titolo"]}</h2>', '      <div class="book">',
             f'        <img src="{b["copertina"]}" alt="{esc(L["copertina"].format(t=b["titolo"]))}"'
             ' width="768" height="1024" loading="lazy">',
             '        <div>', f'          <h3>{esc(b["titolo"])}</h3>']
    righe += [f"          <p>{esc(p)}</p>" for p in b["testo"]]
    if b.get("voci"):
        righe.append("          <ul>" + "".join(f"<li>{esc(v)}</li>" for v in b["voci"]) + "</ul>")
    righe += [f"          <p>{esc(p)}</p>" for p in b.get("dopo", [])]
    righe += ["        </div>", "      </div>", "    </div>", "  </section>", "", ""]
    return "\n".join(righe)


def temi(t, corso, L):
    """The section on the themes a course offers, or nothing if it has none.
    t: {"intro", "voci": [{"titolo", "testo": [...], "link": {"testo", "url"}}]}.
    "link" is optional. Each theme gets its own enrolment link."""
    if not t:
        return ""
    righe = ['  <section id="temi">', '    <div class="wrap">',
             f'      <h2>{L["temi_titolo"]}</h2>', f'      <p class="narrow-l">{esc(t["intro"])}</p>',
             '      <div class="themes">']
    for i, v in enumerate(t["voci"]):
        righe += ["        <div>", f'          <h3>{esc(v["titolo"])}</h3>']
        righe += [f"          <p>{esc(p)}</p>" for p in v["testo"]]
        if v.get("link"):
            righe.append(f'          <p><a class="inl" href="{esc(v["link"]["url"])}">{esc(v["link"]["testo"])}</a></p>')
        url = iscrizione(corso, tema=i)
        righe.append(f'          <p><a class="btn small" href="{esc(url)}">{L["iscriviti_tema"]}</a></p>')
        righe.append("        </div>")
    righe += ["      </div>", "    </div>", "  </section>", "", ""]
    return "\n".join(righe)


def chiusure(lista, oggi, lingua):
    L = LINGUE[lingua]
    anni = {}
    for c in lista:
        a, b = data(c["dal"]), data(c["al"])
        if b >= oggi:
            anni.setdefault(a.year, []).append(f"{periodo(a, b, L)}, {esc(c[lingua])}")
    righe = []
    for anno, voci in anni.items():
        righe.append(f"            <dt>{anno}</dt>")
        righe.append(f"            <dd>{'<br>'.join(voci)}</dd>")
    return "\n".join(righe)


def chiusure_calendario(s, lista, oggi, lingua, p):
    """Replace the closing dates on a Calendar and Fees page (between the
    chiusure markers) with the closures in lista that have not ended."""
    L = LINGUE[lingua]
    anni = {}
    for c in lista:
        a, b = data(c["dal"]), data(c["al"])
        if b >= oggi:
            anni.setdefault(a.year, []).append(f"{periodo(a, b, L)}, {esc(c[lingua])}")
    testo = "<br />".join(f"<b>{anno}</b><br />{' / '.join(voci)}" for anno, voci in anni.items())
    blocco = f"{CHIUSURE_INIZIO}<p>{testo}</p>{CHIUSURE_FINE}"
    if CHIUSURE_INIZIO not in s:
        sys.exit(f"{p}: no {CHIUSURE_INIZIO} marker found.")
    return re.sub(re.escape(CHIUSURE_INIZIO) + r".*?" + re.escape(CHIUSURE_FINE),
                  lambda m: blocco, s, count=1, flags=re.S)


def giorno_en(d):
    g = d.day
    suff = "th" if 11 <= g <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(g % 10, "th")
    return f"{LINGUE['en']['mesi'][d.month - 1]} {g}{suff}"


def tra_segni(s, nome, nuovo, p):
    """Replace what is between <!-- nome:start --> and <!-- nome:end -->."""
    a, b = f"<!-- {nome}:start -->", f"<!-- {nome}:end -->"
    if s.count(a) != 1 or s.count(b) != 1:
        sys.exit(f"{p}: no {a} marker found.")
    return s[:s.index(a) + len(a)] + nuovo + s[s.index(b):]


def date_calendario(s, date, note, oggi, lingua, p):
    """Fill the start dates on a Calendar and Fees page, in the list and in the
    menu of the calculator, with the dates that have not passed."""
    L = LINGUE[lingua]
    future = [d for d in date if d >= oggi]
    anni = {}
    for d in future:
        anni.setdefault(d.year, []).append(giorno_en(d) if lingua == "en" else f"{d.day}.{d.month}")
    righe = []
    for anno, voci in anni.items():
        nota = note.get(str(anno), {}).get(lingua)
        righe += [f"<b>{anno}</b>"] + ([esc(nota)] if nota else []) + [" | ".join(voci)]
    s = tra_segni(s, "date-inizio", "<br />".join(righe) or L["nessuna_data"], p)

    def voce(d):
        if lingua == "en":
            return f"{giorno_en(d)}, {d.year}"
        return f"{'1°' if d.day == 1 else d.day} {L['mesi'][d.month - 1]} {d.year}"
    opzioni = "".join(f'\n            <option value="{d.isoformat()}">{voce(d)}</option>' for d in future)
    return tra_segni(s, "date-calcolatore", opzioni + "\n          ", p)


def contenuto(modello, ali, c, oggi, lingua):
    L = LINGUE[lingua]
    if sum(c["mattina"]) + sum(c["pomeriggio"]) != c["ore"]:
        sys.exit(f"{c['id']}: ore = {c['ore']}, ma mattina + pomeriggio fanno "
                 f"{sum(c['mattina']) + sum(c['pomeriggio'])}")
    tariffe = ali["tariffe"][c["tariffa"]]
    ind = sum(c["pomeriggio"])
    mix = L["mix"].format(g=sum(c["mattina"]), i=ind) if ind else ""
    valori = {
        "ore": str(c["ore"]),
        "durata_nota": L["durata_mix"].format(mix=mix) if mix else L["durata"],
        "livelli": esc(c["livelli"]),
        "studenti_min": str(c["studenti_min"]),
        "studenti_max": str(c["studenti_max"]),
        "studenti_media": esc(c["studenti_media"]),
        "materiale": esc(c["materiale"]),
        "materiale_nota": esc(c["materiale_nota"]),
        "riga_mattina": riga(c["mattina"], "mattina", L),
        "riga_pomeriggio": riga(c["pomeriggio"], "pomeriggio", L),
        "dettagli": "\n".join(f"          <p>{esc(p)}</p>" for p in c["dettagli"]),
        "libro": libro(c.get("libro"), L),
        "temi": temi(c.get("temi"), c["id"], L),
        "date_inizio": date_inizio(sorted(data(d) for d in ali["date_inizio"]), oggi, L),
        "chiusure": chiusure(ali["chiusure"], oggi, lingua),
        "intestazione_prezzi": "".join(
            f'<th class="num">{t["from"]}{"" if t["from"] == t["to"] else "–" + str(t["to"])} '
            f'{L["sett"] if t["to"] == 1 else L["sett_plur"]}</th>'
            for t in tariffe),
        "n_tariffe": str(len(tariffe)),
        "nota_prezzi": L["prezzi_mix"].format(mix=mix) if mix else L["prezzi"],
        "celle_prezzi": "".join(f'<td class="num">{t["ppw"]} €</td>' for t in tariffe),
        "iscrizione": esc(iscrizione(c["id"])),
        "scrivici": scrivici(c["nome"], L),
        "meeting": meeting(c.get("en", c)["nome"] + " course", lingua),
        "meeting_js": meeting_js(),
        "altri_corsi": altri_corsi(ali, c["pagine"], lingua),
    }
    return re.sub(r"\{\{(\w+)\}\}", lambda m: valori[m.group(1)], modello)


def altri_corsi(ali, pagine, lingua):
    """The "Altri corsi" boxes, from data/related-courses.json, between the
    markers build_related.py fills. All pages of a course show the same boxes."""
    return related.blocco(ali["_related"], pagine[0])


def cella_prezzo(prezzo, studenti, L):
    """A price of the table. The price is for the group; for 2 or more
    students the share of each one goes underneath."""
    if prezzo is None:
        return '<td class="num">–</td>'
    if studenti == 1:
        return f'<td class="num">{prezzo} €</td>'
    quota = f"{prezzo / studenti:.2f}".removesuffix(".00").replace(".", L["decimali"])
    return f'<td class="num">{prezzo} €<small>{L["a_testa"].format(p=quota)}</small></td>'


def contenuto_lezioni(modello, ali, it, c, lingua, corso):
    """A page of lessons sold by the lesson ("privati", "online").
    it: the Italian block; c: the same block, with its "en" fields merged in
    for English. Each entry of "formule" is a row of the price table, with
    "prezzi" {number of lessons: price}; in the "en" block, "formule" holds
    only the texts, in the same order. "studenti" (default 1) is the size of
    the group; the table shows each student's share. Each row gets its own
    enrolment link: the configurator, with the course ("privati" or "online")
    and the row chosen."""
    L = LINGUE[lingua]
    formule = it["formule"]
    if lingua != "it":
        formule = [{**f, **e} for f, e in zip(formule, c["formule"])]
    colonne = sorted({int(n) for f in formule for n in f["prezzi"]})
    url = [iscrizione(corso, formula=i) for i in range(len(formule))]
    testa = (f'<th>{L["formula"]}</th>'
             + "".join(f'<th class="num">{lezioni(n, L)}</th>' for n in colonne)
             + f'<th>{L["iscriviti"]}</th>')
    righe = "\n".join(
        f'            <tr><td>{esc(f["nome"])}<small>{esc(f["nota"])}</small></td>'
        + "".join(cella_prezzo(f["prezzi"].get(str(n)), f.get("studenti", 1), L) for n in colonne)
        + f'<td><a class="btn small" href="{esc(u)}">{L["iscriviti"]}</a></td>'
        + "</tr>"
        for f, u in zip(formule, url))
    valori = {
        "intestazione_prezzi": testa,
        "righe_prezzi": righe,
        # The main button opens the configurator on the first row.
        "iscrizione": esc(iscrizione(corso)),
        "scrivici": scrivici(c["nome"], L),
        "meeting": (meeting("Online Italian course", lingua, "small", "meeting_passo") if corso == "online"
                    else meeting("Private lessons", lingua)),
        "meeting_js": meeting_js(),
        "altri_corsi": altri_corsi(ali, c["pagine"], lingua),
    }
    if "dal" in c:
        dal, al = data(c["dal"]), data(c["al"])
        valori["anno"] = str(dal.year) if dal.year == al.year else f"{dal.year}–{al.year}"
        valori["periodo"] = periodo(dal, al, L)
    return re.sub(r"\{\{(\w+)\}\}", lambda m: valori[m.group(1)], modello)


def contenuto_pacchetto(modello, ali, c, lingua):
    """A package with one price and fixed dates ("calendimaggio")."""
    L = LINGUE[lingua]
    dal, al = data(c["dal"]), data(c["al"])
    valori = {
        "anno": str(dal.year) if dal.year == al.year else f"{dal.year}–{al.year}",
        "periodo": periodo(dal, al, L),
        "prezzo": str(c["prezzo"]),
        "iscrizione": esc(iscrizione("calendimaggio")),
        "scrivici": scrivici(c["nome"], L),
        "altri_corsi": altri_corsi(ali, c["pagine"], lingua),
    }
    return re.sub(r"\{\{(\w+)\}\}", lambda m: valori[m.group(1)], modello)


def contenuto_piano_piano(modello, ali, c, lingua):
    """The online course with one price and a fixed number of lessons
    ("online_piano_piano"): part self-study, part one-to-one."""
    L = LINGUE[lingua]
    valori = {
        "prezzo": str(c["prezzo"]),
        "prezzo_duo": str(c["prezzo_duo"]),
        "prezzo_tre": str(c["prezzo_tre"]),
        "iscrizione": esc(iscrizione("online_piano_piano")),
        "scrivici": scrivici(c["nome"], L),
        "meeting": meeting(c.get("en", c)["nome"] + " course", lingua, "small", "meeting_passo"),
        "meeting_js": meeting_js(),
        "altri_corsi": altri_corsi(ali, c["pagine"], lingua),
    }
    return re.sub(r"\{\{(\w+)\}\}", lambda m: valori[m.group(1)], modello)


def testata_wordpress(main):
    """The page's own top section (title over the background video), with the
    Elementor wrapper it needs, closed right after it."""
    w = re.search(r'<div data-elementor-type="product"[^>]*>', main)
    if not w:
        return None
    inizio = main.index("<section", w.end())
    fine = main.index("</section>", inizio) + len("</section>")
    return w.group(0) + main[inizio:fine] + "\n</div>\n"


def in_wordpress(s, blocco_html, css_href, p, hero):
    """Put blocco_html in the WordPress page s, below the page's own top
    section with the video. Header, top section and footer stay as they are;
    only the line under the title comes from the data ("hero").
    Later runs replace what is between the markers."""
    blocco = f"{INIZIO}\n{blocco_html}{FINE}\n"
    if INIZIO in s:
        s = re.sub(re.escape(INIZIO) + r".*?" + re.escape(FINE) + r"\n",
                   lambda m: blocco, s, count=1, flags=re.S)
    else:
        m = re.search(r'(<div id="main" role="main"[^>]*>\n)(.*?)(?=[ \t]*</div><!-- #main -->)', s, re.S)
        if not m:
            sys.exit(f'{p}: no <div id="main"> found. Is it a course page?')
        testata = testata_wordpress(m.group(2))
        if not testata:
            sys.exit(f"{p}: no Elementor top section found in <div id=\"main\">.")
        s = s[:m.start(2)] + testata + blocco + s[m.end(2):]
    s = re.sub(r'(data-id="192f165"[^>]*>\s*<div class="elementor-widget-container">\s*).*?(\s*</div>)',
               lambda m: m.group(1) + esc(hero) + m.group(2), s, count=1, flags=re.S)
    if 'id="ali-course-css"' not in s:
        s = s.replace("</head>", f'<link rel="stylesheet" id="ali-course-css" href="{css_href}">\n</head>', 1)
    return s


def leggi_modello(nome):
    with open(os.path.join(TEMPLATES, nome), encoding="utf-8") as f:
        # The template starts with a comment for editors. Leave it out of the pages.
        return re.sub(r"\A<!--.*?-->\n", "", f.read(), flags=re.S)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("site")
    ap.add_argument("--oggi", type=data, default=datetime.date.today())
    args = ap.parse_args()

    with open(os.path.join(args.site, "data", "alia.json"), encoding="utf-8") as f:
        ali = json.load(f)
    ali["_related"] = related.leggi(args.site)
    related.controlla(args.site, ali["_related"])
    modelli = {lingua: leggi_modello(L["modello"]) for lingua, L in LINGUE.items()}

    css = os.path.join(args.site, CSS_OUT)
    os.makedirs(os.path.dirname(css), exist_ok=True)
    with open(os.path.join(TEMPLATES, "alia-course.css"), encoding="utf-8") as f:
        testo = f.read()
    with open(css, "w", encoding="utf-8", newline="\n") as f:
        f.write(testo)

    a_lezione = [ali["privati"], ali["online"]]
    for c in ali["corsi"] + a_lezione + [ali["online_piano_piano"], ali["calendimaggio"]]:
        versioni = [("it", c)]
        if "en" in c:
            versioni.append(("en", {**c, **c["en"]}))
        for lingua, corso in versioni:
            if not corso["pagine"]:
                continue
            if c is ali["calendimaggio"]:
                nome = c["modello"] + ("" if lingua == "it" else "-" + lingua) + ".html"
                blocco = contenuto_pacchetto(leggi_modello(nome), ali, corso, lingua)
            elif c is ali["online_piano_piano"]:
                nome = c["modello"] + ("" if lingua == "it" else "-" + lingua) + ".html"
                blocco = contenuto_piano_piano(leggi_modello(nome), ali, corso, lingua)
            elif any(c is b for b in a_lezione):
                nome = c["modello"] + ("" if lingua == "it" else "-" + lingua) + ".html"
                chiave = "privati" if c is ali["privati"] else "online"
                blocco = contenuto_lezioni(leggi_modello(nome), ali, c, corso, lingua, chiave)
            else:
                blocco = contenuto(modelli[lingua], ali, corso, args.oggi, lingua)
            for p in corso["pagine"]:
                if len(p.removeprefix("en/").split("/")) != 2:
                    sys.exit(f"{p}: a course page must be two folders deep, for the configurator link.")
                dest = os.path.join(args.site, p, "index.html")
                with open(dest, encoding="utf-8") as f:
                    s = f.read()
                href = os.path.relpath(css, os.path.dirname(dest)).replace(os.sep, "/")
                with open(dest, "w", encoding="utf-8", newline="\n") as f:
                    f.write(in_wordpress(s, blocco, href, p, corso["hero"]))
                print(f"wrote {p}/index.html ({lingua})")

    for lingua, p in CALENDARIO.items():
        dest = os.path.join(args.site, p, "index.html")
        with open(dest, encoding="utf-8") as f:
            s = f.read()
        with open(dest, "w", encoding="utf-8", newline="\n") as f:
            s = chiusure_calendario(s, ali["chiusure"], args.oggi, lingua, p)
            f.write(date_calendario(s, sorted(data(d) for d in ali["date_inizio"]),
                                    ali.get("date_inizio_note", {}), args.oggi, lingua, p))
        print(f"wrote {p}/index.html (start and closing dates, {lingua})")


if __name__ == "__main__":
    main()
