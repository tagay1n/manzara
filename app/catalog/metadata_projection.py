"""Pure bibliography row projection, preserving order, omissions and classification."""

from collections import defaultdict

from app.catalog.metadata import compose_metadata
from app.catalog.metadata_records import ClassificationPath, NormalizedMetadata


def _present(values):
    return {key: value for key, value in values.items() if value is not None}


def compose_subject(row):
    termset = row["set_url"] if row["set_is_url"] else _present({
        "@type": "DefinedTermSet", "name": row["set_name"], "url": row["set_url"],
    })
    return _present({"@type": "DefinedTerm", "name": row["name"],
                     "termCode": row["term_code"], "inDefinedTermSet": termset})


def compose_audience(row):
    return _present({"@type": row["kind"], "audienceType": row["audience_type"],
                     "suggestedMinAge": row["min_age"], "suggestedMaxAge": row["max_age"]})


def compose_reference_author(row):
    return _present({"@type": row["kind"], "name": row["name"]})


def compose_reference(row, urls, authors):
    reference = _present({"@type": row["work_type"], "name": row["name"], "inLanguage": row["language"]})
    if row["urls_present"]:
        reference["url"] = urls
    if authors:
        reference["author"] = authors
    return reference


def compose_sufficient_modes(groups, items):
    """Retain ordered modes and empty groups rather than inferring groups from items."""
    by_group = defaultdict(list)
    for item in items:
        by_group[(item["md5"], item["group_position"])].append(item["mode"])
    modes = defaultdict(list)
    for group in groups:
        modes[group["md5"]].append(by_group[(group["md5"], group["position"])])
    return modes


def unmanaged_subjects(subjects):
    def managed(term):
        termset = term.get("inDefinedTermSet")
        return isinstance(termset, dict) and str(termset.get("name") or "").casefold() in {"ddc", "categorypath"}
    return [term for term in subjects if not managed(term)]


def compose_classified_metadata(record: NormalizedMetadata, path: ClassificationPath | None = None) -> dict:
    """Compose without modifying the normalized record or its subject list."""
    schema = compose_metadata(record)
    if path is not None:
        schema['about'] = unmanaged_subjects(record['subjects']) + [
            {'@type': 'DefinedTerm', 'termCode': value,
             'inDefinedTermSet': {'@type': 'DefinedTermSet', 'name': termset}}
            for termset, value in (('DDC', path['ddc']), ('CategoryPath', ' > '.join(path['path_en'])))
        ]
    return schema
