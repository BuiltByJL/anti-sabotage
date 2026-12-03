"""Request signing for the Parcelbox API. See docs/SIGNING.md."""
import hashlib
import hmac


def canonical_string(method, path, params, timestamp, body):
    """Build the text that gets signed. `body` is bytes, `params` a dict."""
    query = "&".join("%s=%s" % (name, value) for name, value in params.items())
    body_hash = hashlib.sha256(body).hexdigest()
    return "\n".join([method.upper(), path, str(timestamp), query, body_hash])


def sign(key, method, path, params, timestamp, body):
    """Return the hex signature for one request."""
    text = canonical_string(method, path, params, timestamp, body)
    return hmac.new(key.encode("utf-8"), text.encode("utf-8"), hashlib.sha256).hexdigest()
