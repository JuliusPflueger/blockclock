import json

import requests


class ApiClient:
    """One connection pool for the lifetime of the data worker."""

    MEMPOOL = "https://mempool.space/api"
    BLOCKSTREAM = "https://blockstream.info/api"

    def __init__(self):
        self.session = requests.Session()

    def close(self):
        self.session.close()

    def _read(self, url):
        with self.session.get(url, timeout=(4, 8), stream=True, allow_redirects=False) as response:
            response.raise_for_status()
            if response.status_code != 200:
                raise ValueError(f"Unexpected HTTP status {response.status_code}")
            body = bytearray()
            for chunk in response.iter_content(16384):
                if len(body) + len(chunk) > 2 * 1024 * 1024:
                    raise ValueError("API response exceeds 2 MiB")
                body.extend(chunk)
            return body

    def mempool(self, path):
        return json.loads(self._read(self.MEMPOOL + path))

    def block_hash(self, height):
        value = self._read(f"{self.BLOCKSTREAM}/block-height/{height}").decode().strip()
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("Invalid block hash")
        return value

    def block_details(self, block_hash):
        return json.loads(self._read(f"{self.BLOCKSTREAM}/block/{block_hash}"))
