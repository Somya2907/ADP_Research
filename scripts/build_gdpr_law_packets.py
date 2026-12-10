"""Build the law packets for the GDPR verification run, like data/statutes/ for the US.

Each GDPR case's teacher prompt gets the GDPR plus the data protection law of
the case's country. This script downloads those texts and writes them as plain
UTF-8 text with the article and section numbers kept:

    data/statutes_gdpr/gdpr_2016_679.txt          (built earlier from the Official Journal)
    data/statutes_gdpr/national/<stem>.txt         one file per country
    data/statutes_gdpr/PROVENANCE.md               source, language, version of every file
    data/statutes_gdpr/raw/                        the downloads (untrusted input, cached)

Choice of text: an English translation published by the government or the data
protection authority where one exists; otherwise the official consolidated
text in the national language. Sites that refuse scripts are read through
their Internet Archive copy (the original bytes, via `id_`).

Usage:
    poetry run python scripts/build_gdpr_law_packets.py
"""
from __future__ import annotations

import html
import re
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

DIR = Path("data/statutes_gdpr")
RAW = DIR / "raw"
NAT = DIR / "national"
UA = "Mozilla/5.0 (academic research; statute text retrieval)"
UK_DATE = "2021-07-05"   # the UK case (GM11) was decided on this date

# country (as in ground_truth.json) → source
SOURCES = {
    "Germany": dict(
        stem="de_bdsg_2017", fmt="html_plain",
        junk=[r"table of contents"],
        title="Federal Data Protection Act (BDSG) of 30 June 2017",
        text="English translation by the Language Service of the Federal Ministry of the Interior",
        version="includes amendments by the Act of 23 June 2021",
        urls=["https://www.gesetze-im-internet.de/englisch_bdsg/englisch_bdsg.html"]),
    "Italy": dict(
        stem="it_codice_privacy_196_2003", fmt="pdf",
        title="Codice in materia di protezione dei dati personali (D.Lgs. 196/2003 as amended by D.Lgs. 101/2018)",
        text="Italian, consolidated text (testo coordinato) published by the Garante",
        version="consolidated text as published by the Garante (current version)",
        urls=["https://www.garanteprivacy.it/documents/10160/0/Codice+in+materia+di+protezione+dei+dati+personali+%28Testo+coordinato%29"]),
    "Spain": dict(
        stem="es_lopdgdd_3_2018", fmt="pdf",
        title="Ley Orgánica 3/2018 de Protección de Datos Personales y garantía de los derechos digitales (LOPDGDD)",
        text="Spanish, consolidated text of the Boletín Oficial del Estado",
        version="BOE consolidated text (current version)",
        drop_between=("ÍNDICE", "TEXTO CONSOLIDADO"),
        urls=["https://www.boe.es/buscar/pdf/2018/BOE-A-2018-16673-consolidado.pdf"]),
    "Poland": dict(
        stem="pl_ustawa_o_ochronie_danych_2018", fmt="pdf",
        junk=[r"\d{2}\.\d{2}\.\d{4}"],
        title="Ustawa z dnia 10 maja 2018 r. o ochronie danych osobowych",
        text="Polish, consolidated text (tekst jednolity) of the Chancellery of the Sejm",
        version="Dz. U. 2019 poz. 1781",
        start_at="Załącznik do obwieszczenia",      # skip the Marshal's notice listing other acts' amendments
        urls=["https://isap.sejm.gov.pl/isap.nsf/download.xsp/WDU20190001781/T/D20191781L.pdf"]),
    "Romania": dict(
        stem="ro_law_190_2018", fmt="pdf",
        title="Law no. 190/2018 on implementing measures to Regulation (EU) 2016/679",
        text="English translation published by the Romanian DPA (ANSPDCP)",
        version="as published by ANSPDCP",
        urls=["https://dataprotection.ro/servlet/ViewDocument?id=1685"]),
    "Czech Republic": dict(
        stem="cz_act_110_2019", fmt="pdf",
        junk=[r"Unofficial translation"],
        title="Act No. 110/2019 Coll. on personal data processing",
        text="unofficial English translation published by the Czech DPA (ÚOOÚ)",
        version="consolidated version of 24 April 2019",
        urls=["https://uoou.gov.cz/media/act-no-110-2019-coll.pdf"]),
    "Luxembourg": dict(
        stem="lu_act_1_august_2018", fmt="pdf",
        title="Act of 1 August 2018 on the organisation of the National Data Protection Commission and the general data protection framework",
        text="English version published by the CNPD",
        version="as enacted (Mémorial A N° 686 of 16 August 2018)",
        urls=["https://cnpd.public.lu/dam-assets/fr/legislation/droit-lux/Act-of-1-August-2018-on-the-organisation-of-the-National-Data-Protection-Commission-and-the-general-data-protection-framework.pdf"]),
    "Belgium": dict(
        stem="be_act_30_july_2018", fmt="pdf",
        title="Act of 30 July 2018 on the protection of natural persons with regard to the processing of personal data",
        text="unofficial English translation published by the Belgian Data Protection Authority",
        version="consolidated version of 5 September 2018",
        urls=["https://www.dataprotectionauthority.be/publications/act-of-30-july-2018.pdf"]),
    "Sweden": dict(
        stem="se_sfs_2018_218", fmt="pdf",
        junk=[r"Non-official translation from Swedish into English of Lag \(2018:218\) med kompletterande bestämmelser till", r"EU:s dataskyddsförordning"],
        title="Act (2018:218) containing supplementary provisions to the EU General Data Protection Regulation",
        text="non-official English translation published by the Government Offices of Sweden",
        version="as issued 19 April 2018",
        urls=["https://web.archive.org/web/20260923005614id_/https://www.government.se/contentassets/467ef1335aac404c8840c29f9d02305a/act-containing-supplementary-provisions-to-the-eu-general-data-protection-regulation-sfs-2018218/"]),
    "Finland": dict(
        stem="fi_data_protection_act_1050_2018", fmt="pdf",
        title="Data Protection Act (1050/2018)",
        text="English translation by the Ministry of Justice (legally binding only in Finnish and Swedish)",
        version="amendments up to 239/2023 included",
        urls=["https://web.archive.org/web/20231028143732id_/https://www.finlex.fi/en/laki/kaannokset/2018/en20181050.pdf"]),
    "France": dict(
        stem="fr_loi_78_17_informatique_et_libertes", fmt="legifrance",
        title="Loi n° 78-17 du 6 janvier 1978 relative à l'informatique, aux fichiers et aux libertés",
        text="French, consolidated text of Légifrance (articles in force; repealed articles left out)",
        version="Légifrance consolidated text, archived 6 December 2025",
        urls=["https://web.archive.org/web/20251206120908id_/https://www.legifrance.gouv.fr/loda/id/LEGITEXT000006068624"]),
    "United Kingdom": dict(
        stem="uk_data_protection_act_2018", fmt="uk_xml",
        title="Data Protection Act 2018: Part 1 (preliminary), Part 2 (general processing), Schedules 1 and 2",
        text="English, legislation.gov.uk revised text",
        version=f"as in force on {UK_DATE}; Parts 3-7 (law enforcement, intelligence services, "
                "the Commissioner, enforcement) and the other schedules left out",
        urls=[f"https://www.legislation.gov.uk/ukpga/2018/12/{p}/{UK_DATE}/data.xml"
              for p in ("part/1", "part/2", "schedule/1", "schedule/2")]),
}


# ── fetching ───────────────────────────────────────────────────

def fetch(url: str, dest: Path) -> bytes:
    if dest.exists() and dest.stat().st_size > 0:
        return dest.read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:       # TLS verification stays on
        data = r.read()
    dest.write_bytes(data)
    return data


# ── converting ─────────────────────────────────────────────────

_PAGE_JUNK = re.compile(
    r"^\s*(?:"
    r"©\s*Kancelaria Sejmu|s\.\s*\d+/\d+|"                       # Polish page header
    r"BOLETÍN OFICIAL DEL ESTADO|LEGISLACIÓN CONSOLIDADA|Página \d+|"  # BOE header/footer
    r"\d{1,3}|Page \d+( of \d+)?|p\.\s*\d+/\d+"                   # bare page numbers
    r")\s*$", re.I)


def pdf_text(path: Path) -> str:
    out = subprocess.run(["pdftotext", "-enc", "UTF-8", str(path), "-"],
                         check=True, capture_output=True, text=True).stdout
    lines = [l.rstrip() for l in out.replace("\f", "\n").splitlines()]
    lines = [l for l in lines if not _PAGE_JUNK.match(l)]
    return "\n".join(lines)


def _strip_tags(fragment: str) -> str:
    fragment = re.sub(r"<br\s*/?>|</p>|</div>|</h\d>|</li>|</tr>|</dt>|</dd>", "\n", fragment, flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", "", fragment))


def html_plain(path: Path) -> str:
    s = path.read_text(encoding="utf-8", errors="replace")
    s = re.sub(r"<(script|style|head)[^>]*>.*?</\1>", "", s, flags=re.S | re.I)
    return _strip_tags(s)


def legifrance(path: Path) -> str:
    """Articles in force, in order, with the section headings of the law."""
    s = path.read_text(encoding="utf-8", errors="replace")
    out = []
    pat = re.compile(r'<p class="name-article( abrogated)?"[^>]*>(.*?)</p>.*?'
                     r'<div class="content( content-abrogated)?"[^>]*>(.*?)</div>', re.S)
    for m in pat.finditer(s):
        if m.group(1) or m.group(3):
            continue
        head = m.group(2)
        a = re.search(r"<a[^>]*>(.*?)</a>", head, re.S)
        name = re.sub(r"\s+", " ", _strip_tags(a.group(1) if a else head)).strip()
        body = _strip_tags(m.group(4)).strip()
        out.append(f"\n{name}\n{body}")
    return "\n".join(out)


_UK_SKIP = {"Metadata", "Commentaries", "CommentaryRef", "Contents", "Resources", "Footnotes"}


def _uk_text(el, parent: str = "") -> list[str]:
    """Lines of one CLML element: headings on their own line, then 'Section 4', '(1) ...', '(a) ...'."""
    tag = el.tag.split("}")[-1]
    if tag in _UK_SKIP:
        return []
    if tag in {"Title", "Number"}:
        t = " ".join("".join(el.itertext()).split())
        return ["", t] if t else []
    if tag == "Pnumber":
        num = " ".join("".join(el.itertext()).split())
        if parent in {"P1"}:
            return ["", f"Section {num}"]
        if parent == "P" and num:                 # schedule paragraphs
            return ["", f"Paragraph {num}"]
        return [f"\x00({num})"]                  # glued to the text that follows
    if tag == "Text":
        return [" ".join("".join(el.itertext()).split())]
    lines: list[str] = []
    for child in el:
        lines += _uk_text(child, tag)
    return lines


def uk_xml(paths: list[Path]) -> str:
    out = []
    for p in paths:
        merged: list[str] = []
        for l in _uk_text(ET.fromstring(p.read_bytes())):
            if merged and merged[-1].startswith("\x00"):
                merged[-1] = f"{merged[-1][1:]} {l}"
            else:
                merged.append(l)
        out.append("\n".join(x.lstrip("\x00") for x in merged))
    return "\n\n".join(out)


def tidy(text: str) -> str:
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def build() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    NAT.mkdir(parents=True, exist_ok=True)
    rows = []
    for country, src in SOURCES.items():
        raws = []
        for i, url in enumerate(src["urls"]):
            ext = {"pdf": "pdf", "uk_xml": "xml"}.get(src["fmt"], "html")
            dest = RAW / f"{src['stem']}{'_' + str(i) if len(src['urls']) > 1 else ''}.{ext}"
            fetch(url, dest)
            raws.append(dest)
        if src["fmt"] == "pdf":
            body = pdf_text(raws[0])
        elif src["fmt"] == "html_plain":
            body = html_plain(raws[0])
        elif src["fmt"] == "legifrance":
            body = legifrance(raws[0])
        else:
            body = uk_xml(raws)
        for pat in src.get("junk", []):          # running page headers/footers
            body = "\n".join(l for l in body.splitlines() if not re.fullmatch(rf"\s*{pat}\s*", l))
        if "start_at" in src and src["start_at"] in body:
            body = body[body.index(src["start_at"]):]
        if "drop_between" in src:
            a, b = src["drop_between"]
            i, j = body.find(a), body.find(b)
            if 0 <= i < j:
                body = body[:i] + body[j:]
        body = tidy(body)
        header = (f"{src['title']}\nCountry: {country}. Text: {src['text']}. Version: {src['version']}.\n"
                  f"Source: {src['urls'][0]}\n\n")
        out = NAT / f"{src['stem']}.txt"
        out.write_text(header + body, encoding="utf-8")
        words = len(body.split())
        rows.append((country, src, out, words))
        print(f"  {country:15} {words:6} words  {out}")

    lines = ["# GDPR law packets", "",
             "Each GDPR case's teacher prompt holds the GDPR plus the data protection law of the case's "
             "country, in that order, the same way `data/statutes/` holds the US statutes. Built by "
             "`scripts/build_gdpr_law_packets.py`.", "",
             "Where a government or data protection authority publishes an English translation, it is "
             "used; otherwise the official consolidated text in the national language. Texts are the "
             "versions published at the source, which can be later than a case's decision date; the "
             "UK text is the version in force on the UK case's decision date.", "",
             "| Country | File | Law | Text | Version | Words | Source |", "|---|---|---|---|---|--:|---|",
             "| EU | `gdpr_2016_679.txt` | Regulation (EU) 2016/679 (GDPR), Articles 1–99 | English, Official "
             "Journal L 119 of 4 May 2016, via the EU Publications Office | as published | "
             f"{len((DIR / 'gdpr_2016_679.txt').read_text().split())} | CELEX 32016R0679 |"]
    for country, src, out, words in rows:
        lines.append(f"| {country} | `national/{out.name}` | {src['title']} | {src['text']} | "
                     f"{src['version']} | {words} | {src['urls'][0]} |")
    (DIR / "PROVENANCE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
