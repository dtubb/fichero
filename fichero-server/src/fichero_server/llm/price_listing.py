"""One fetch of a provider's published model listing, for the price sources that read one (`hf_listing_prices`,
`openrouter_listing_prices`)."""
from __future__ import annotations

import json
import logging
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)

FETCH_TIMEOUT_SECONDS = 10


def fetch_json(url: str, *, what: str, to: str) -> dict[str, Any] | None:
    """The listing at `url`, or None when the project's places do not include a cloud service or the fetch failed
    (no network, a refused request, a page that is not JSON): no prices, not a guess."""
    from fichero_server.core.egress import EgressRefused, check_egress
    from fichero_server.core.tls import https_context

    try:
        check_egress("cloud", what=what, to=to)
    except EgressRefused:
        return None
    try:
        with urllib.request.urlopen(url, timeout=FETCH_TIMEOUT_SECONDS, context=https_context()) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        logger.info("%s not read (%s): its models stay unpriced", to, exc)
        return None
