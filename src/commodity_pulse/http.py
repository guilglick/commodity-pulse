"""Shared HTTP client with retries on transient failures."""

import httpx
import stamina

USER_AGENT = "commodity-pulse/0.2 (+open-data research)"
RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


def make_client(timeout: float) -> httpx.Client:
    """Build an ``httpx.Client`` with sane defaults for public open-data APIs."""
    return httpx.Client(
        timeout=timeout,
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
    )


def _is_transient(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in RETRYABLE_STATUS
    return isinstance(exc, httpx.TransportError)


@stamina.retry(on=_is_transient, attempts=4, wait_initial=1.0, wait_max=20.0)
def get(
    client: httpx.Client, url: str, params: dict[str, str | int] | None = None
) -> httpx.Response:
    """GET ``url`` and raise for HTTP errors, retrying transient ones with exponential backoff."""
    response = client.get(url, params=params)
    response.raise_for_status()
    return response
