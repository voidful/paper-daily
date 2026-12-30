"""Resolve author lists for title-only matches in daily feeds and searches."""
import unicodedata


def names(authors):
    """Tolerate absent names and the string and object forms used by feeds."""
    if isinstance(authors, (str, dict)):
        authors = [authors]
    if not isinstance(authors, (list, tuple)):
        return []
    result = []
    for author in authors:
        if isinstance(author, dict):
            author = author.get("name")
        if isinstance(author, str) and author.strip():
            result.append(author.strip())
    return result


def signature(row):
    return tuple(" ".join(unicodedata.normalize("NFKC", name).casefold().split())
                 for name in names(row.get("authors")))


def resolve(signatures):
    """A shorter list can stand for just one complete byline, never bridge two.

    Feeds may truncate after a few authors. Compare ordered prefixes only.
    If A+B and A+C both exist, neither A nor the empty list identifies one.
    """
    keys = set(signatures)
    complete = {key for key in keys if not any(
        len(other) > len(key) and other[:len(key)] == key for other in keys)}
    resolved = {}
    for key in keys:
        candidates = [full for full in complete if full[:len(key)] == key]
        resolved[key] = candidates[0] if len(candidates) == 1 else key
    return resolved
