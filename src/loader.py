"""
Loads patent application records from the json files and cleans them up
into a simple, consistent shape that the search engine can use.

Data decision:
A record is kept only if it has a title, an abstract, and at least one claim.
Those three fields are what we search over, so a record missing any of them
cannot be searched in a meaningful way. In this dataset all 70 records are
complete, so nothing is actually dropped, but the rule is here so the loader
stays safe on messier data later.
"""

import json
import re
import glob
import os

# Matches a leading claim number like "2 . " or "10. " at the very start of a
# claim so we can strip it. The independent claims have no number and are left
# untouched.
LEADING_CLAIM_NUMBER = re.compile(r"^\s*\d+\s*\.\s*")


def clean_claim(text):
    """Remove the leading claim number so the text reads as plain language."""
    return LEADING_CLAIM_NUMBER.sub("", text).strip()


def build_search_text(record):
    """
    Join the fields we want to search into one block of text.
    We use title, abstract, and claims because those carry the strongest
    signal about what the invention actually is.
    """
    parts = [record.get("title", ""), record.get("abstract", "")]
    parts.extend(record.get("claims", []))
    return "\n".join(parts)


def load_patents(data_dir):
    """
    Read every patents_ipa*.json file in the folder, clean each record, and
    return one flat list of patent dictionaries ready for indexing.
    """
    patents = []
    skipped = 0

    pattern = os.path.join(data_dir, "patents_ipa*.json")
    for path in sorted(glob.glob(pattern)):
        with open(path, "r", encoding="utf-8") as f:
            records = json.load(f)

        for record in records:
            title = record.get("title")
            abstract = record.get("abstract")
            claims = record.get("claims")

            # Skip anything missing the fields we search over.
            if not title or not abstract or not claims:
                skipped += 1
                continue

            cleaned_claims = [clean_claim(c) for c in claims]

            patents.append({
                "doc_number": record.get("doc_number", ""),
                "title": title,
                "abstract": abstract,
                "claims": cleaned_claims,
                "classification": record.get("classification", ""),
                "search_text": build_search_text({
                    "title": title,
                    "abstract": abstract,
                    "claims": cleaned_claims,
                }),
            })

    print(f"Loaded {len(patents)} patents, skipped {skipped} incomplete records.")
    return patents


if __name__ == "__main__":
    # Quick check you can run on its own to see the loader works.
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = os.path.join(here, "data")
    patents = load_patents(data)
    print("First title:", patents[0]["title"])
    print("First classification:", patents[0]["classification"])
