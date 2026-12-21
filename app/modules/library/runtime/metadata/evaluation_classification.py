"""Offer only approved paths relevant to this evaluation batch member."""


def category_choices(source, known: list[dict]) -> list[dict]:
    if not (source.get("meta_extraction_method") or "").strip():
        return []
    choices = []
    for row in known:
        peer = source["publication_id"] in row["targets"]
        if peer or row["common"]:
            choices.append({"id": row["id"], "ddc": row["ddc"], "path": row["path"],
                            "collection_peer": peer})
    return choices
