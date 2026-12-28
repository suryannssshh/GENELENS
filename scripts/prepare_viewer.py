"""Prepare only the verified browser bundle and license. No npm scripts run."""

import base64
import hashlib
import io
import tarfile
from pathlib import Path
from urllib.request import HTTPSHandler, HTTPRedirectHandler, build_opener

URL = "https://registry.npmjs.org/3dmol/-/3dmol-3.0.0.tgz"
INTEGRITY = "GP7Q9w3zLe+MQh9M5uHWGpz8sTp23g9G0f+bCMGCchzy5/4TgjRMY7du+XWYYSNzu9YCJ1jUFJZYIM6ja0/c0Q=="
BUNDLE = "im1q6KeE/I9CzisqKyDaaKEOraUbZkj2RCRtmq8lpMuZJTjPhLB1xXd8ZzMhxX3R"
STATIC = Path(__file__).resolve().parents[1] / "genelens" / "static"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def prepare(data, directory):
    if hashlib.sha512(data).digest() != base64.b64decode(INTEGRITY):
        raise ValueError("Unexpected 3Dmol package checksum")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as package:
        script = package.extractfile("package/build/3Dmol-min.js").read()
        license_text = package.extractfile("package/LICENSE").read()
    if hashlib.sha384(script).digest() != base64.b64decode(BUNDLE):
        raise ValueError("Unexpected viewer script checksum")
    (directory / "3dmol-license.txt").write_bytes(license_text)
    (directory / "3dmol-3.0.0.min.js").write_bytes(script)


if __name__ == "__main__":
    with build_opener(HTTPSHandler(), NoRedirect()).open(URL, timeout=30) as response:
        prepare(response.read(8_000_000), STATIC)
