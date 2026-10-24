"""Shared public evidence for administrative decisions; never live attribution."""
from datetime import date
import re
from urllib.parse import urlsplit


def review_metadata(entry):
    """Shared public evidence for administrative policies, never live attribution."""
    reason, references, reviewed = (entry[k] for k in ('reason', 'references', 'reviewed_at'))
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 2048:
        raise ValueError('Missing or oversized local-state decision')
    if not isinstance(reviewed, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', reviewed):
        raise ValueError('Invalid local-state review date')
    date.fromisoformat(reviewed)
    if not isinstance(references, list) or not 1 <= len(references) <= 8:
        raise ValueError('Local-state policy needs public references')
    seen = set()
    for reference in references:
        if not isinstance(reference, str) or len(reference) > 2048 or any(c.isspace() for c in reference):
            raise ValueError('Invalid public reference')
        parsed = urlsplit(reference)
        if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or reference in seen):
            raise ValueError('Invalid or duplicate public reference')
        seen.add(reference)
