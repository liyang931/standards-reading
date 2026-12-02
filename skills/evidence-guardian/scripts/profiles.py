"""Domain rules for the evidence gate."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    required_searches: frozenset
    require_official_routes: bool = False
    require_positive_status: bool = False


GENERAL = Profile(frozenset())
GENERAL_DYNAMIC = Profile(frozenset({"original", "counter", "version"}))
CN_AUTHORITY = Profile(
    frozenset({"original", "counter", "cleanup", "revision", "replacement"}),
    require_official_routes=True,
    require_positive_status=True,
)


def profile_for(item):
    if item["domain"] in {"cn-policy", "cn-engineering"}:
        return CN_AUTHORITY
    return GENERAL_DYNAMIC if item["dynamic"] else GENERAL
