from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler
from urllib.error import URLError

HOSTS = frozenset(
    (
        "blast.ncbi.nlm.nih.gov",
        "eutils.ncbi.nlm.nih.gov",
        "search.rcsb.org",
        "data.rcsb.org",
    )
)


def validate(url):
    p = urlsplit(url)
    if (
        p.scheme != "https"
        or p.hostname not in HOSTS
        or p.username is not None
        or p.password is not None
        or p.port not in (None, 443)
    ):
        raise URLError("Unapproved research destination")


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate(newurl)
        if urlsplit(req.full_url).hostname != urlsplit(newurl).hostname:
            raise URLError("Cross-host redirect denied")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def urlopen(request, timeout):
    validate(request.full_url)
    return build_opener(SafeRedirect()).open(request, timeout=timeout)
