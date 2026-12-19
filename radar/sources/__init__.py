"""Sources return candidate signals: {"id": "owner/repo", "source": str, ...extra}."""

import re

REPO_URL_RE = re.compile(r"github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")
NOT_REPOS = {
    "about", "features", "pricing", "orgs", "users", "topics", "trending", "collections",
    "sponsors", "settings", "marketplace", "apps", "login", "join", "explore", "search",
    "enterprise", "readme", "site", "security", "customer-stories", "notifications",
}


def repo_from_url(url: str):
    """Return "owner/repo" for a GitHub repository URL, else None."""
    m = REPO_URL_RE.search(url or "")
    if not m:
        return None
    owner, name = m.group(1), m.group(2)
    name = re.sub(r"\.git$", "", name)
    name = name.split("#")[0].split("?")[0]
    if owner.lower() in NOT_REPOS or not name or name.startswith("."):
        return None
    return f"{owner}/{name}"
