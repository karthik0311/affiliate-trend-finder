
from urllib.parse import urlparse, urlunparse, parse_qs, urlencode

def add_amazon_tag(url: str, tag: str) -> str:
    if not url or not tag:
        return url

    u = urlparse(url)
    q = parse_qs(u.query)
    q["tag"] = [tag]
    new_q = urlencode(q, doseq=True)

    return urlunparse((u.scheme, u.netloc, u.path, u.params, new_q, u.fragment))
