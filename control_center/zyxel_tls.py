"""Use an explicit modem certificate fingerprint for a single HTTPS origin."""

import importlib.util
import re
from urllib.parse import urlsplit


def normalize_fingerprint(value):
    fingerprint = re.sub(r"[:\s]", "", value).lower()
    if fingerprint and not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
        raise ValueError("Vul een SHA-256-certificaatvingerafdruk van 64 hexadecimale tekens in.")
    if value.strip() and not fingerprint:
        raise ValueError("Vul een geldige SHA-256-certificaatvingerafdruk in.")
    return fingerprint


def pinned_client(module, address, fingerprint, username, password, options):
    import requests

    fingerprint = normalize_fingerprint(fingerprint)
    if not fingerprint:
        raise ValueError("Voor deze verbinding is een certificaatvingerafdruk vereist.")
    origin = urlsplit(address)

    class PinnedAdapter(requests.adapters.HTTPAdapter):
        def get_connection_with_tls_context(self, request, verify, proxies=None, cert=None):
            return self.poolmanager.connection_from_host(
                origin.hostname, origin.port or 443, scheme="https",
                pool_kwargs={"assert_fingerprint": fingerprint, "cert_reqs": "CERT_NONE"},
            )

        def cert_verify(self, conn, url, verify, cert):
            # urllib3 authenticates the peer by fingerprint during each TLS handshake.
            pass

    class LocalSession(requests.Session):
        utils = requests.utils

    session = LocalSession()
    session.trust_env = False
    session.adapters.clear()
    session.mount(address + "/", PinnedAdapter())
    try:
        # This version of nr7101 calls module-level requests functions. Give this
        # client its own module instance so no other collector uses this transport.
        spec = module.__spec__
        isolated = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(isolated)
        isolated.requests = session
        return isolated.NR7101(address, username, password, options)
    except BaseException:
        session.close()
        raise
