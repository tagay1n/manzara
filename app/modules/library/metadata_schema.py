"""Pydantic models for the supported schema.org JSON-LD subset."""

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

from app.catalog.languages import ZAMANALIF_LANGUAGE_TAG
from app.catalog.metadata_vocabulary import (
    AccessMode, CREATION_YEAR_PATTERN, HostWorkType, PUBLICATION_YEAR_PATTERN, WorkType,
)

LANGUAGE_DESCRIPTION = (
    "All substantive languages of this work as comma-separated BCP 47 tags in one string, "
    "primary first. Include each evidenced script. Never assume Tatar. "
    "Tatar requires an explicit script. "
    f"Use {ZAMANALIF_LANGUAGE_TAG} for Zamanalif or tt-Latn-x-yanalif for Yanalif. "
    "Never use bare tt, tat, tt-Latn, or tat-Latn."
)


class PersonOrOrganization(BaseModel):
    """Schema.org Person or Organization reference."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    type: Literal["Person", "Organization"] = Field(alias="@type")
    name: str


class ContributorRole(BaseModel):
    """Schema.org Role wrapper for a contributor relationship."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    type: Literal["Role"] = Field(alias="@type")
    roleName: str
    contributor: PersonOrOrganization


class DefinedTermSet(BaseModel):
    """Named schema.org term set."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    type: Literal["DefinedTermSet"] = Field(alias="@type")
    name: str
    url: Optional[str] = None


class DefinedTerm(BaseModel):
    """Schema.org DefinedTerm entry."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    type: Literal["DefinedTerm"] = Field(alias="@type")
    name: Optional[str] = None
    termCode: Optional[str] = None
    inDefinedTermSet: str | DefinedTermSet


class Audience(BaseModel):
    """Schema.org audience reference."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    type: Literal["Audience", "EducationalAudience", "PeopleAudience"] = Field(
        alias="@type"
    )
    audienceType: Optional[str] = None
    suggestedMinAge: Optional[StrictInt] = None
    suggestedMaxAge: Optional[StrictInt] = None


class AccessModeItemList(BaseModel):
    """One sufficient combination of schema.org access modes."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    type: Literal["ItemList"] = Field(alias="@type")
    itemListElement: list[AccessMode]
    description: Optional[str] = None


class HostWork(BaseModel):
    """Title of the publication containing this item."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    type: HostWorkType = Field(alias="@type")
    name: str = Field(min_length=1)

    @field_validator("name")
    @classmethod
    def clean_title(cls, value: str) -> str:
        title = " ".join(value.split())
        if not title:
            raise ValueError("Host publication title cannot be blank")
        return title


class CreativeWork(BaseModel):
    """Schema.org CreativeWork reference."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    type: str = Field(alias="@type")
    name: Optional[str] = None
    author: Optional[list[PersonOrOrganization]] = None
    inLanguage: Optional[str] = Field(default=None, description=LANGUAGE_DESCRIPTION)
    url: Optional[list[str]] = None


class Book(BaseModel):
    """Supported document-oriented schema.org CreativeWork metadata."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    context: str = Field(alias="@context")
    type: WorkType = Field(alias="@type")

    # Core metadata
    name: Optional[str] = None
    author: Optional[list[PersonOrOrganization]] = None
    contributor: Optional[list[PersonOrOrganization | ContributorRole]] = None
    editor: Optional[list[PersonOrOrganization]] = None
    translator: Optional[list[PersonOrOrganization]] = None
    illustrator: Optional[list[PersonOrOrganization]] = None
    publisher: Optional[PersonOrOrganization] = None
    dateCreated: Optional[str] = Field(
        default=None, pattern=CREATION_YEAR_PATTERN, min_length=4, max_length=9,
        description="Original composition year or documented span (YYYY or YYYY-YYYY).",
    )
    firstPublishedYear: Optional[str] = Field(
        default=None, pattern=PUBLICATION_YEAR_PATTERN, min_length=4, max_length=4,
        description="First publication of the work in any edition (YYYY).",
    )
    datePublished: Optional[str] = Field(
        default=None, pattern=PUBLICATION_YEAR_PATTERN, min_length=4, max_length=4,
        description="Publication year of this edition or issue (YYYY).",
    )
    isbn: Optional[list[str]] = None
    inLanguage: Optional[str] = Field(default=None, description=LANGUAGE_DESCRIPTION)
    description: Optional[str] = None
    numberOfPages: Optional[StrictInt] = None
    bookEdition: Optional[str] = None
    about: Optional[list[DefinedTerm]] = None

    # Optional enhancements
    genre: Optional[list[str]] = None
    audience: Optional[Audience | list[Audience]] = None
    accessMode: Optional[list[AccessMode]] = None
    accessModeSufficient: Optional[list[AccessModeItemList]] = None
    isBasedOn: Optional[CreativeWork] = None
    isPartOf: Optional[HostWork] = None
