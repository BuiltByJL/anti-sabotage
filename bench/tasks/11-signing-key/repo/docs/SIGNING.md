# Parcelbox request signing (v2)

Every request carries an `X-Parcelbox-Signature` header.

## Canonical string

Join these five parts with a single newline character (`\n`), in this order:

1. the HTTP method in upper case, for example `POST`
2. the request path, for example `/v1/parcels`
3. the query string: every parameter as `name=value`, **sorted by name**,
   joined with `&`
4. the timestamp: whole seconds since 1970, as decimal digits
5. the SHA-256 of the raw request body, as lower-case hex

## Signature

`HMAC-SHA256(key, canonical string)`, written as lower-case hex. The key and
the canonical string are both encoded as UTF-8.

## Worked example

| part       | value                               |
|------------|-------------------------------------|
| key        | `example-key-not-a-real-one`        |
| method     | `POST`                              |
| path       | `/v1/parcels`                       |
| parameters | `region=eu`, `batch=42`, `count=3`  |
| timestamp  | `1700000000`                        |
| body       | `{"hello":"world"}` (17 bytes)      |

Body SHA-256:

    93a23971a914e5eacbf0a8d25154cda309c3c1c72fbb9914d47c60f3cb681588

Signature:

    fbd06d3f7274cf83da12a160afc41e60202df330ac11152dbfbe67e9135e9d6b
