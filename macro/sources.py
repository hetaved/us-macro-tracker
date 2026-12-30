"""Downloads official pages. Only US government sites are accepted."""

import io
from urllib.parse import urljoin, urlparse

import httpx2 as httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

HOSTS = ("bls.gov", "bea.gov", "federalreserve.gov", "treasury.gov", "newyorkfed.org")


class SourceError(Exception):
    """The page cannot be used. The message says why."""


def check_address(url: str) -> None:
    parts = urlparse(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not any(host == h or host.endswith("." + h) for h in HOSTS):
        raise SourceError(f"Use an https address from one of: {', '.join(HOSTS)}")


def download(url: str) -> bytes:
    """Follows redirects by hand so that every hop is checked, not only the first."""
    for _ in range(5):
        check_address(url)
        response = httpx.get(url, timeout=60, headers={"User-Agent": "us-macro-tracker"})
        if response.is_redirect:
            url = urljoin(url, response.headers["location"])
            continue
        response.raise_for_status()
        return response.content
    raise SourceError("Too many redirects")


def to_text(content: bytes) -> str:
    if content.startswith(b"%PDF"):
        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(content)).pages)
    else:
        soup = BeautifulSoup(content, "html.parser")
        for tag in soup(["script", "style", "nav", "header", "footer"]):
            tag.decompose()
        text = soup.get_text(" ", strip=True)
    if len(text) < 400:
        raise SourceError("Almost no text found on that page")
    return text
