"""Domain extension points for required research paths."""

DOMAIN_ROUTES = {
    "general": (),
    "cn-policy": ("cleanup", "revision", "replacement"),
    "engineering": ("version", "replacement"),
    "enterprise": ("restatement",),
}


def routes_for(claim):
    if claim["kind"] == "calculation":
        return ()
    standard = ("original", "counter")
    extension = DOMAIN_ROUTES[claim["domain"]]
    policy = ("cleanup", "revision", "replacement") if claim["kind"] == "policy" else ()
    return tuple(dict.fromkeys(standard + extension + policy))


def needs_official_channel(claim):
    return claim["kind"] == "policy" or claim["domain"] in {"cn-policy", "engineering"}

