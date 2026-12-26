"""Has a step got the photos it asks for? Plain counting, no model involved."""


def progress(
    requirements: list[dict], photos: list[dict], waived: set[str]
) -> list[dict]:
    """One entry per requirement of a step.

    requirements: the step's photo_requirements from the pack
    photos:       accepted photos of this step, each {"subject": text or None}
    waived:       subjects the worker reported as "could not capture"

    A photo tagged with a subject counts for that subject. Untagged photos fill whatever
    is still short, in the order the pack lists the requirements.
    """
    tagged: dict[str, int] = {}
    untagged = 0
    for photo in photos:
        if photo.get("subject"):
            tagged[photo["subject"]] = tagged.get(photo["subject"], 0) + 1
        else:
            untagged += 1

    result = []
    for item in requirements:
        need = item.get("count", 1)
        have = tagged.get(item["subject"], 0)
        borrowed = min(untagged, max(need - have, 0))
        untagged -= borrowed
        have += borrowed
        is_waived = item["subject"] in waived
        result.append(
            {
                "subject": item["subject"],
                "hint": item.get("hint"),
                "hint_hi": item.get("hint_hi"),
                "need": need,
                "have": have,
                "waived": is_waived,
                "met": have >= need or is_waived,
            }
        )
    return result


def gaps(entries: list[dict]) -> list[str]:
    """Plain words for each photo that is still missing, e.g. 'nameplate (1 of 2)'."""
    return [
        f"{e['subject']} ({e['have']} of {e['need']})" for e in entries if not e["met"]
    ]
