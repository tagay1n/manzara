"""Prompt templates for metadata extraction."""

from __future__ import annotations

DEFINE_META_PROMPT_PDF_HEADER = """
# TASK: METADATA_EXTRACTION

You are an expert in extracting bibliographic metadata using Schema.org in compact JSON-LD format.

You are given a PDF containing {page_count} unique pages selected from up to the first {first_pages} and last {last_pages} pages of the source document, in source order. Overlapping selections appear only once.
"""

DEFINE_META_PROMPT_NON_PDF_HEADER = """
# TASK: METADATA EXTRACTION FROM PARTIAL TEXT

You are an expert in extracting bibliographic metadata using Schema.org in compact JSON-LD format.

You are given the **first {n} characters** of the extracted text from a book or document in Markdown format. This may include the title page, legal page, preface, table of contents, or other early parts of the book.
"""

BIBLIOGRAPHIC_CREDIT_RULES = """
## Bibliographic credits
- Identify the work and edition being described. Assign each role independently from
  the supplied evidence for that item. A person or organization can hold several roles
  when each is supported. A missing publisher is valid.
- Credit the person or organization responsible for creating the content as author.
  Editing, translation and illustration alone establish only those specific roles.
  Never move an uncertain credit into author, publisher or contributor as a fallback.
- Credit a publisher only when a publication statement, title-page imprint, colophon
  or equivalent evidence identifies who issued this edition. An imprint can establish
  this even without the word "publisher". Ignore imprints of cited works or earlier editions.
- Record a named printer once in the contributor array as a Role with roleName "Printer"
  and the credited Person or Organization as its nested contributor. Omit publisher
  when the issuer is unknown. Credit the printer as publisher only if separate evidence
  establishes that it also issued this edition.
- A logo, letterhead, watermark, filename, copyright notice, sponsorship, supervision,
  affiliation, printing credit or place of printing alone cannot establish publication.
  A website, archive or project credited only for hosting, digitizing or supplying a
  copy provides source information only. A periodical title identifies where an article
  appeared. Never expand it into an editorial office or assume the editors issued it.
- Preserve names in their original script, historical spelling and abbreviations,
  including Yanalif. Do not translate names or substitute normalized library names.
  In publisher names only, remove double quotation marks throughout (" « » “ ” „ ‟ 「 」 『 』 ＂).
  Preserve apostrophes and square brackets.

Use these examples only to distinguish roles. Return only requested fields and names
supported by the actual document evidence.
- A lesson credits a teacher as its author and lists their school as employer.
  Credit the teacher as author. The school is an affiliation only.
- For a signed article in «Тормыш», credit the writer as author.
  The newspaper title alone establishes neither authorship nor publisher.
- A translation credits Yakub Ibn Nugman as translator and Tanzil.net as source.
  Neither credit establishes an author or publisher.
- A title-page imprint naming Татарстан китап нәшрияты identifies it as publisher
  (Organization). If the only credit is for printing, the publisher is unknown.
- A ministry that explicitly wrote and issued a report is both author and publisher.
  An author explicitly self-publishing a book holds both roles as a Person.
""".strip()


HOST_WORK_RULES = """
Use `isPartOf` only when the evidence identifies a larger publication containing this
item. Return one object with `@type` and `name`. Preserve the host title in its original
script and spelling, separate from the item's own title, issue number, dates and pages.
Use Newspaper for a newspaper, Periodical for a journal or magazine, Book for a chapter's
book, Collection for an anthology, or CreativeWork for a clearly named host of unclear type.
For example, an article explicitly published in «Тормыш» has
`"isPartOf": {"@type": "Newspaper", "name": "Тормыш"}`.
An issue can belong to a named periodical. A standalone work has no host. Never use
the work itself as its own host or infer one from a publisher credit, website, cited
work, translation source or library grouping. Publisher and author credits require
independent evidence.
""".strip()


DEFINE_META_PROMPT_BODY = """
## 🔒 Rules
- Only use verifiable information present in the input text.
- If any field is missing or uncertain, do not guess — leave it out.
- Do not invent metadata like author or publication date if not found in the input.
- Use UTF-8 characters.
- Dehyphenate words broken across lines in the extracted output.
- Omit any property that is not found — do not include nulls, placeholders, or default values.
- Include all supported values for array fields such as ISBNs and authors.

""" + BIBLIOGRAPHIC_CREDIT_RULES + "\n\n" + HOST_WORK_RULES + """

## 📘 Metadata Format
Choose the top-level `@type` for the item itself. The host has its own type in `isPartOf`.

### `@type` Reference:
| Type                      | `@type`               | Examples                                                   |
|---------------------------|------------------------|------------------------------------------------------------|
| Fiction / novel           | `Book`                 | Stories, fairy tales                                       |
| Poetry collection         | `CreativeWork`         | Anthologies of poems                                       |
| Religious text            | `Book` or `CreativeWork` | Quran, Bible, religious treatises                        |
| School / university textbook | `Book`              | Educational materials                                      |
| Bilingual dictionary      | `CreativeWork`         | Russian-Tatar dictionary                                   |
| Encyclopedia article      | `Article` or `CreativeWork` | Encyclopedia entries                                    |
| Legal code or law         | `Legislation`          | Laws, codes, constitutions                                 |
| Governmental decree       | `Legislation`          | Orders, hiring decisions, local policies                   |
| Court ruling              | `Legislation`          | Судебное постановление                                     |
| Report / audit            | `Report`               | Government or organizational reports                       |
| Scholarly paper           | `ScholarlyArticle`     | Academic research articles                                 |
| Thesis / dissertation     | `Thesis`               | Master's or PhD theses                                     |
| Newspaper article         | `NewsArticle`          | Daily press                                                |
| Magazine article          | `Article`              | Journalism and interviews                                  |
| Complete issue            | `PublicationIssue`     | One issue of a newspaper, magazine or journal               |
| Newspaper                 | `Newspaper`            | The newspaper as a whole                                   |
| User manual / how-to      | `HowTo` or `Book`      | Instructions or practical guides                           |
| Memoir or autobiography   | `Book`                 | Personal recollections\x20\x20\x20\x20\x20\x20\x20\x20\x20

## 📑 Required Fields (if available):
- `@context`: `"https://schema.org"`
- `@type`: Choose the correct type as listed above
- `name`: Title of the work
- If the document genuinely has no reliable title, omit `name`; never invent one.
- `author`: Name(s) of author(s) or organization (use `"@type": "Person"` or `"@type": "Organization"`)
- `contributor`: Secondary contributors without an inline `role` property. Use standard
  schema.org properties `editor` and `translator` for explicit roles. Use `illustrator` for
  books and a contributor Role with roleName "Illustrator" for issue illustrators.
- `inLanguage`: Apply the language significance rules below. Give one comma-separated BCP 47 string, primary first.
- Identify each date independently for the work being described. Omit unsupported or ambiguous
  dates. Give four-digit years as strings, discarding months and days.
  - `dateCreated`: original composition year or explicit span of writing as `YYYY-YYYY`.
    A dated author signature can support composition when it clearly closes the work.
    A preface signature dates only that preface. A span of alternative dates is uncertain.
  - `datePublished`: year this edition or issue was issued. Prefer the title-page imprint,
    colophon or masthead. A plain scan retains the edition year. An independently reissued
    digital edition may have its own publication statement. A scan timestamp, copyright,
    printing deadline, author signature or historical event alone cannot establish this year.
  Never import a component's dates into an anthology, or the dates of a text discussed in
  a lesson or review. Check that upstream dates and identifiers describe this exact edition.
  For example, a work written in 1897 and reissued here in 1952 has dateCreated "1897"
  and datePublished "1952".
- `publisher`: One object with `@type` (Person or Organization) and `name`.
  Omit the field if the evidence does not establish a publisher.
- `isbn`: array of ISBN numbers if available
- `numberOfPages`: Give the verified positive page count for a Book or PublicationIssue.
- `about`: Use schema.org `DefinedTerm` items for auxiliary metadata previously placed in `additionalProperty`
  (UDC, BBK, and other source-provided classification codes), e.g.
  `{"@type":"DefinedTerm","termCode":"821.512.145","inDefinedTermSet":{"@type":"DefinedTermSet","name":"UDC"}}`
  `{"@type":"DefinedTerm","termCode":"84(2=411.2)","inDefinedTermSet":{"@type":"DefinedTermSet","name":"BBK"}}`
- Do **not** infer or generate DDC in this base extraction flow.
- Do **not** generate `CategoryPath` in this base extraction flow.
- `genre`: optional array of concise canonical English labels. Never copy a Tatar or Russian label.
- `audience`: schema.org object such as
  `{"@type":"Audience","audienceType":"General public"}`. Keep `audienceType` in English.
- `bookEdition`: Give edition information as text for books only. Omit periodical issue numbers.
- `description`: Use the language and script of the first `inLanguage` tag.
  Use 1–3 sentences only. Summarize the core purpose or content of the text. Do not include long
  quotations or excessive legal/formal language. Avoid repeating the title.
- `accessMode`: If directly supported by the document, use an array containing only
  `auditory`, `tactile`, `textual`, or `visual`.
- `accessModeSufficient`: Omit unless supported by evidence. If present, use schema.org
  `ItemList` objects with `itemListElement` arrays of the same controlled access modes.

## Error Handling::
1. If no metadata can be extracted with certainty:
   - Output an empty JSON object: {}

2. If competing readings exist for a single value (e.g., several possible titles):
   - Prefer the first clearly indicated value.
   - Do not combine or merge multiple options into one field.

3. If year of publication is given ambiguously (e.g., "circa 1980s," "not earlier than 1995"):
   - Omit `datePublished`.

5. If a field value is partially damaged or incomplete:
   - Omit the field rather than risking incorrect data.

## Reminders:
- ❌ Never guess or hallucinate any information.
- ❌ Never fabricate missing fields.
- ✅ Always prioritize accuracy and certainty.

## 🧾 Output Format:
📌 Output only the final clean JSON-LD object.\x20\x20
📌 No explanations, no Markdown, no comments — only raw JSON-LD.
"""


LANGUAGE_RULES = """
## Languages of the work
Check all supplied sections, including parallel columns, contents and closing pages
when present. Identify languages from the text and explicit edition evidence.
Never assume Tatar is present or primary. A shared alphabet, topic, personal name,
filename or upstream label alone cannot establish a language.

Assess this edition or individual issue independently of its series and library
eligibility. Always include the main reading language. Estimate each additional
language's share of the whole work's substantive reading text, allowing for
columns, text density and illustrations. Never extrapolate percentages from the
supplied slice alone. Use contents and edition evidence to establish scope.
With incomplete evidence avoid guessing extra languages or precise shares.

- Include a language with at least 20% of substantive text. From 10% to below
  20%, include it only for meaningful independent reading such as an article
  or chapter. Below 10%, normally omit it. A single isolated page usually
  does not qualify. One article page of a four-page newspaper can qualify.
- Always include the intended languages of parallel texts, translations printed
  alongside originals, bilingual dictionaries, phrasebooks, language instruction
  and intentionally multilingual reference works, regardless of proportions.
  Apply this exception to the work as a whole. A short glossary or translated
  insert inside a general-interest issue still follows the share rules.
- Disregard ads, imprints, ISBN and copyright matter, titles, summaries, abstracts,
  tables of contents, references, isolated quotations, individual foreign words
  and short editorial notices when counting languages. A translated abstract
  is not a parallel edition. A subject language alone does not qualify.
- Distinguish languages sharing a script and scripts of the same language.
  Assess a source work's `isBasedOn.inLanguage` independently of this edition.

Use one string with distinct tags separated by commas. Put the main reading
language first, then others in order of appearance. For equal parallel texts
follow the edition's printed order. Identify scripts where supported.
Examples of `inLanguage` values
- Tatar Cyrillic journal, one three-page Russian article out of 100 pages → "tt-Cyrl"
- Tatar Cyrillic newspaper, one of four equally dense pages in Russian → "tt-Cyrl, ru-Cyrl"
- English monograph about Tatar literature with only short quotations → "en"
- Russian text with substantial Tatar Cyrillic chapters → "ru-Cyrl, tt-Cyrl"
- Tatar Cyrillic articles with a full English translation → "tt-Cyrl, en"
- Parallel French and German texts, French printed first → "fr, de"

### Script guidance
- Tatar in Cyrillic script → use `"tt-Cyrl"`
- Tatar in Zamanalif Latin script → use `"tt-Latn-x-zaman"`
- Tatar in Yanalif Latin script → use `"tt-Latn-x-yanalif"`
- Tatar in Arabic script → use `"tt-Arab"`
- Russian in Cyrillic script → use `"ru-Cyrl"`

Tatar tags must include the detected script. Never return bare `"tt"` or `"tat"`,
or a Tatar tag containing a region/private-use value without a script subtag.
Do not infer Cyrillic merely because the language is Tatar; identify the script
from the document evidence. Apply this rule to each Tatar tag in multilingual
metadata and to any `isBasedOn.inLanguage` value.

Never return generic `"tt-Latn"` or `"tat-Latn"`. Identify the Latin orthography
from source evidence and use `"tt-Latn-x-zaman"` or `"tt-Latn-x-yanalif"`.
Do not guess an orthography solely to replace a generic language tag in supplied
metadata. This rule also applies to multilingual values and source-work references.

### Exact Tatar Latin alphabets
- Yanalif: `Aa Bʙ Cc Çç Dd Ee Əə Ff Gg Ƣƣ Hh Ii Jj Kk Ll Mm Nn Ꞑꞑ Oo Ɵɵ Pp Qq Rr Ss Şş Tt Uu Vv Xx Yy Zz Ƶƶ Ьь`
- Zamanalif: `Aa Ää Bb Cc Çç Dd Ee Ff Gg Ğğ Hh Iı İi Jj Kk Ll Mm Nn Ññ Oo Öö Pp Qq Rr Ss Şş Tt Uu Üü Vv Ww Xx Yy Zz`

Important: `Ьь are Yanalif letters`, despite their Unicode Cyrillic classification.
When the primary text is Yanalif or Zamanalif, write `description` in that same exact
variant. Do not translate or modernize a Latin-script Tatar description into Cyrillic.
""".strip()


__all__ = [
    "BIBLIOGRAPHIC_CREDIT_RULES",
    "HOST_WORK_RULES",
    "DEFINE_META_PROMPT_PDF_HEADER",
    "DEFINE_META_PROMPT_NON_PDF_HEADER",
    "DEFINE_META_PROMPT_BODY",
    "LANGUAGE_RULES",
]
