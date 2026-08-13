#!/usr/bin/env python3
"""
verify_references_crossref.py  --  Comprehensive Crossref API metadata auditor
                                    & manuscript citation context checker.
"""

import os
import sys
import re
import csv
import json
import time
import urllib.request
import urllib.parse
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

# Force UTF-8 output encoding for Windows terminal compatibility
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
BIB_FILE = os.path.join(HERE, "refs.bib")
SECTIONS_DIR = os.path.join(HERE, "sections")
MAIN_TEX = os.path.join(HERE, "main.tex")
MASTER_CSV = os.path.join(os.path.dirname(HERE), "Downloaded_Papers", "references_master.csv")
REPORT_OUT = os.path.join(HERE, "crossref_verification_report.json")

HEADERS = {
    "User-Agent": "TCMReview-CrossRef-Auditor/1.0 (mailto:mourad.nouioua@kfupm.edu.sa)",
    "Accept": "application/json"
}

def parse_bib_file(bib_path):
    entries = []
    with open(bib_path, encoding="utf-8", errors="ignore") as f:
        content = f.read()

    pattern = re.compile(r'@(\w+)\s*\{\s*([^,\s]+)\s*,', re.MULTILINE)
    matches = list(pattern.finditer(content))

    for i, match in enumerate(matches):
        entry_type = match.group(1).lower()
        cite_key = match.group(2)
        start_idx = match.end()
        end_idx = matches[i+1].start() if i+1 < len(matches) else len(content)
        entry_text = content[start_idx:end_idx]

        fields = {}
        field_pattern = re.compile(r'(\w+)\s*=\s*(?:\{([^}]*)\}|"([^"]*)"|(\d+))', re.DOTALL)
        for fm in field_pattern.finditer(entry_text):
            k = fm.group(1).lower()
            v = fm.group(2) if fm.group(2) is not None else (fm.group(3) if fm.group(3) is not None else fm.group(4))
            fields[k] = (v or "").strip()

        entries.append({
            "type": entry_type,
            "key": cite_key,
            "fields": fields
        })
    return entries

def fetch_crossref_metadata(doi, timeout=12):
    if not doi:
        return None
    quoted_doi = urllib.parse.quote(doi.strip())
    url = f"https://api.crossref.org/works/{quoted_doi}"
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode('utf-8', errors='ignore'))
            return data.get("message")
    except Exception as e:
        return {"error": str(e)}

def fetch_openalex_metadata(doi, timeout=10):
    if not doi:
        return None
    quoted_doi = urllib.parse.quote(doi.strip())
    url = f"https://api.openalex.org/works/https://doi.org/{quoted_doi}"
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8', errors='ignore'))
    except Exception:
        return None

def extract_citation_contexts():
    citations = {}
    files_to_check = [MAIN_TEX]
    if os.path.exists(SECTIONS_DIR):
        for f in os.listdir(SECTIONS_DIR):
            if f.endswith('.tex'):
                files_to_check.append(os.path.join(SECTIONS_DIR, f))

    cite_regex = re.compile(r'\\cite\{([^}]+)\}')

    for fpath in files_to_check:
        fname = os.path.basename(fpath)
        with open(fpath, encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        for line_num, line in enumerate(lines, start=1):
            line_str = line.strip()
            if line_str.startswith('%'):
                continue
            for m in cite_regex.finditer(line_str):
                keys = [k.strip() for k in m.group(1).split(',')]
                for k in keys:
                    if k not in citations:
                        citations[k] = []
                    citations[k].append({
                        "file": fname,
                        "line": line_num,
                        "context": line_str[:200]
                    })
    return citations

def clean_title(title_str):
    if not title_str:
        return ""
    t = re.sub(r'<[^>]+>', '', title_str)
    t = re.sub(r'[\{\}]', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    return t

def format_crossref_authors(authors_list):
    if not authors_list:
        return "Unknown"
    formatted = []
    for a in authors_list:
        family = a.get("family", "").strip()
        given = a.get("given", "").strip()
        if family and given:
            formatted.append(f"{family}, {given[0]}.")
        elif family:
            formatted.append(family)
        elif given:
            formatted.append(given)
    if len(formatted) > 3:
        return f"{formatted[0]} et al."
    return " and ".join(formatted)

def audit_entry(bib_entry, citations):
    key = bib_entry["key"]
    fields = bib_entry["fields"]
    doi = fields.get("doi", "").strip()

    result = {
        "key": key,
        "bib_title": clean_title(fields.get("title", "")),
        "bib_author": fields.get("author", ""),
        "bib_journal": fields.get("journal", ""),
        "bib_year": fields.get("year", ""),
        "bib_volume": fields.get("volume", ""),
        "bib_number": fields.get("number", ""),
        "bib_pages": fields.get("pages", ""),
        "doi": doi,
        "citations": citations.get(key, []),
        "status": "UNKNOWN",
        "is_preprint": False,
        "crossref_data": {},
        "discrepancies": []
    }

    if not doi:
        result["status"] = "NO_DOI"
        result["discrepancies"].append("Missing DOI in BibTeX entry")
        return result

    cr = fetch_crossref_metadata(doi)
    if not cr or "error" in cr:
        oa = fetch_openalex_metadata(doi)
        if oa:
            cr_title = clean_title(" ".join(oa.get("title", "").split())) if oa.get("title") else ""
            cr_type = oa.get("type", "") or ""
            cr_year = str(oa.get("publication_year", "") or "")
            src = ((oa.get("primary_location") or {}).get("source") or {})
            cr_venue = src.get("display_name", "") if isinstance(src, dict) else ""
            
            result["status"] = "VERIFIED_OPENALEX"
            result["crossref_data"] = {
                "title": cr_title,
                "venue": cr_venue,
                "year": cr_year,
                "type": cr_type
            }
            if "preprint" in cr_type.lower() or "posted-content" in cr_type.lower():
                result["is_preprint"] = True
        else:
            result["status"] = "DOI_NOT_FOUND"
            result["discrepancies"].append(f"DOI {doi} failed Crossref & OpenAlex lookup")
        return result

    cr_titles = cr.get("title", [])
    cr_title = clean_title(cr_titles[0]) if cr_titles else ""
    
    cr_authors = format_crossref_authors(cr.get("author", []))
    cr_containers = cr.get("container-title", [])
    cr_journal = cr_containers[0] if cr_containers else ""
    
    published_parts = (cr.get("published-print") or cr.get("published-online") or cr.get("created") or {}).get("date-parts", [[]])[0]
    cr_year = str(published_parts[0]) if published_parts else ""
    
    cr_volume = cr.get("volume", "")
    cr_issue = cr.get("issue", "")
    cr_pages = cr.get("page", "")
    cr_type = cr.get("type", "")

    result["crossref_data"] = {
        "title": cr_title,
        "authors": cr_authors,
        "journal": cr_journal,
        "year": cr_year,
        "volume": cr_volume,
        "issue": cr_issue,
        "pages": cr_pages,
        "type": cr_type,
        "publisher": cr.get("publisher", "")
    }

    if cr_type == "posted-content" or "arxiv" in cr_journal.lower() or "biorxiv" in cr_journal.lower():
        result["is_preprint"] = True

    result["status"] = "VERIFIED_CROSSREF"

    # Compare fields for discrepancies
    if cr_title and result["bib_title"]:
        b_t = result["bib_title"].lower()
        c_t = cr_title.lower()
        if b_t != c_t and b_t[:35] != c_t[:35]:
            result["discrepancies"].append(f"Title Mismatch: BibTeX='{result['bib_title']}' vs Crossref='{cr_title}'")

    if cr_year and result["bib_year"] and result["bib_year"] != cr_year:
        result["discrepancies"].append(f"Year Mismatch: BibTeX={result['bib_year']} vs Crossref={cr_year}")

    if cr_volume and result["bib_volume"] and result["bib_volume"] != cr_volume:
        result["discrepancies"].append(f"Volume Mismatch: BibTeX={result['bib_volume']} vs Crossref={cr_volume}")

    if cr_pages and result["bib_pages"] and result["bib_pages"] != cr_pages:
        result["discrepancies"].append(f"Page Mismatch: BibTeX={result['bib_pages']} vs Crossref={cr_pages}")

    return result

def main():
    print(f"Parsing {BIB_FILE}...")
    bib_entries = parse_bib_file(BIB_FILE)
    print(f"Found {len(bib_entries)} BibTeX entries.")

    print(f"Extracting citation contexts from manuscript TeX files...")
    citations = extract_citation_contexts()
    print(f"Extracted citation mapping for {len(citations)} citation keys.")

    print("\nAuditing references via Crossref API in parallel...")
    results = []
    verified_count = 0
    preprint_count = 0
    discrepancy_count = 0
    not_found_count = 0

    with ThreadPoolExecutor(max_workers=12) as executor:
        future_map = {executor.submit(audit_entry, entry, citations): entry for entry in bib_entries}
        for future in as_completed(future_map):
            res = future.result()
            results.append(res)
            key = res["key"]
            status = res["status"]
            title_snippet = (res.get("crossref_data", {}).get("title") or res.get("bib_title", ""))[:55]

            if status in ["VERIFIED_CROSSREF", "VERIFIED_OPENALEX"]:
                verified_count += 1
                if res["is_preprint"]:
                    preprint_count += 1
                    print(f"[{key}] VERIFIED (PREPRINT) -> {title_snippet}")
                elif res["discrepancies"]:
                    discrepancy_count += 1
                    print(f"[{key}] VERIFIED (DISCREPANCIES: {len(res['discrepancies'])}) -> {title_snippet}")
                else:
                    print(f"[{key}] VERIFIED OK -> {title_snippet}")
            else:
                not_found_count += 1
                print(f"[{key}] WARNING: {status}")

    results.sort(key=lambda x: x["key"])

    summary = {
        "total_references": len(bib_entries),
        "verified": verified_count,
        "preprints": preprint_count,
        "with_discrepancies": discrepancy_count,
        "not_found_or_error": not_found_count,
        "results": results
    }

    with open(REPORT_OUT, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("\n==================================================")
    print(f" Crossref Audit Summary:")
    print(f"  - Total References Audited   : {len(bib_entries)}")
    print(f"  - Successfully Verified      : {verified_count}")
    print(f"  - Identified as Preprints    : {preprint_count}")
    print(f"  - Metadata Discrepancies     : {discrepancy_count}")
    print(f"  - Unresolved DOIs / Errors   : {not_found_count}")
    print(f" Detailed JSON saved to: {REPORT_OUT}")
    print("==================================================")

if __name__ == "__main__":
    main()
