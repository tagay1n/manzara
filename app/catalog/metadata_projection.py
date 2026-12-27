"""Pure bibliography row projection, preserving order, omissions and classification."""

import re
from collections import defaultdict

from app.catalog.metadata import SCALARS, compose_metadata
from app.catalog.metadata_records import ClassificationPath, NormalizedMetadata
from app.catalog.metadata_vocabulary import PUBLICATION_YEAR_PATTERN


def read_publication_year(value: object) -> int | None:
    """Read a year from the canonical catalog projection."""
    if isinstance(value, str) and re.fullmatch(PUBLICATION_YEAR_PATTERN, value):
        return int(value)
    return None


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


def compose_export_metadata(publication, md5, lists, *, credits, path: ClassificationPath | None) -> dict | None:
    """Assemble per-file metadata from a reader's ordered rows and resolved credits."""
    if not publication['has_metadata'] or not publication['metadata_present']:
        return None
    key = publication['publication_id']
    return compose_classified_metadata({
        'scalars': {column: publication[column] for column in SCALARS.values()},
        'languages': lists['languages'][key],
        # Entity names drive navigation. A publisher credit belongs to the edition.
        'credits': [
            credit if credit['role'] == 'publisher'
            else {**credit, 'raw_name': credit.get('display_name') or credit['raw_name']}
            for credit in credits
        ],
        'identifiers': lists['identifiers'][key],
        'genres': lists['genres'][key],
        'subjects': lists['subjects'][key],
        'audiences': lists['audiences'][key],
        'audience_array': publication['audience_array'],
        'access_modes': lists['access_modes'][md5],
        'sufficient_modes': lists['sufficient_modes'][md5],
        'based_on': lists['references'].get(key),
        'part_of': ({'@type': publication['host_type'], 'name': publication['host_name']}
                    if publication['host_type'] is not None else None),
    }, path)
