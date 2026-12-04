"""Build output/sources.csv: the bibliography of every document behind a score.

One row per scored company (US and global), plus one row for every
sustainability report used in a second look. Reads only cached files that are
already on disk; it looks nothing up. A URL that was not logged is written as
"not logged", and the same goes for any other field that was not logged.

    python scripts/build_sources_csv.py
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "sources.csv"
NL = "not logged"
COLUMNS = ["ticker", "company_name", "country", "document_type", "fiscal_year",
           "filing_date", "source", "URL"]


def read_json(p):
    return json.loads(p.read_text(encoding="utf-8"))


def val(x):
    return NL if x in (None, "") else str(x)


def sustainability_row(base, second_look):
    """Row for the standalone sustainability report read in a second look."""
    return {**base, "document_type": "sustainability report",
            "fiscal_year": val(second_look.get("report_year")),
            "filing_date": NL, "source": "company site",
            "URL": val(second_look.get("report_url"))}


def us_rows():
    rows = []
    for r in csv.DictReader(open(ROOT / "output" / "results.csv", encoding="utf-8")):
        t = r["ticker"]
        v = read_json(ROOT / "data" / "verified" / f"{t}_jakey.json")
        base = {"ticker": t, "company_name": r["company_name"], "country": "United States"}
        # The SEC download step does not keep the filing URL in the files
        # committed here (only the accession number), so it is "not logged".
        rows.append({**base, "document_type": v.get("form") or "10-K",
                     "fiscal_year": val(r["fiscal_year"]),
                     "filing_date": val(r["filing_date"]),
                     "source": "EDGAR", "URL": NL})
        if "sustainability report" in r["score_source"]:
            sl = ROOT / "data" / "reports" / t / "second_look_jakey.json"
            rows.append(sustainability_row(base, read_json(sl)))
    return rows


def global_source(site):
    s = (site or "").lower()
    if "edgar" in s:
        return "EDGAR"
    if "manual" in s:
        return "manual download"
    if "company" in s and "website" in s:
        return "company site"
    if s:
        return "exchange site"
    return NL


def global_rows():
    rows = []
    path = ROOT / "output" / "global" / "results_global.csv"
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r["values_result"] not in ("Pass", "Fail", "Provisional"):
            continue  # not scored (dropped)
        t = r["ticker"]
        v = read_json(ROOT / "data" / "global" / "verified" / f"{t}_global.json")
        base = {"ticker": t, "company_name": r["company_name"], "country": r["country"]}
        url = (v.get("url") or "").split("#esef")[0]  # "#esef" is an internal marker
        kind = v.get("kind")
        rows.append({**base,
                     "document_type": "20-F" if kind == "20-F" else "annual report",
                     "fiscal_year": val(v.get("fiscal_year")),
                     "filing_date": NL,  # publication dates were not kept in the cached files
                     "source": global_source(r["source_site"] or v.get("source_site")),
                     "URL": val(url)})
        if "sustainability report" in r["score_source"]:
            sl = ROOT / "data" / "global" / "reports" / t / "second_look_global.json"
            rows.append(sustainability_row(base, read_json(sl)))
    return rows


def main():
    rows = us_rows() + global_rows()
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(rows)} rows")


if __name__ == "__main__":
    main()
