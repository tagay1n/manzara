"""Shared metadata vocabulary for wire schemas, normalization and validation."""

from typing import Literal, get_args

WorkType = Literal[
    "Article", "Book", "CreativeWork", "HowTo", "Legislation", "NewsArticle",
    "Newspaper", "PublicationIssue", "Report", "ScholarlyArticle", "Thesis",
]
HostWorkType = Literal["Newspaper", "Periodical", "Book", "Collection", "CreativeWork"]
HOST_WORK_TYPES = frozenset(get_args(HostWorkType))
AccessMode = Literal["auditory", "tactile", "textual", "visual"]

SUPPORTED_TYPES = frozenset(get_args(WorkType))
ACCESS_MODES = frozenset(get_args(AccessMode))
SCHEMA_CONTEXT = "https://schema.org"
PUBLICATION_YEAR_PATTERN = r"^[0-9]{4}$"
CREATION_YEAR_PATTERN = r"^[0-9]{4}(-[0-9]{4})?$"
FIELD_WORK_TYPES = {
    "isbn": ("Book",),
    "bookEdition": ("Book",),
    "illustrator": ("Book",),
    "numberOfPages": ("Book", "PublicationIssue"),
}
STANDARD_ROLE_PROPERTIES = {role: role for role in ("author", "editor", "illustrator", "translator")}
SCALARS = {
    "@type": "work_type", "name": "name", "description": "description",
    "dateCreated": "date_created",
    "datePublished": "date_published", "numberOfPages": "page_count", "bookEdition": "edition",
}
RELATIONS = frozenset({*STANDARD_ROLE_PROPERTIES, "publisher", "contributor"})
FIELDS = frozenset(SCALARS) | RELATIONS | {
    "@context", "inLanguage", "isbn", "about", "genre", "audience", "accessMode",
    "accessModeSufficient", "isBasedOn", "isPartOf",
}
