# Fernhill Pottery shipping prices

`shipping.quote(weight_kg, order_cents, express=False)` gives the shipping
price in cents. The numbers are in `rates.json`.

Two of us work in this repo: Dana looks after the carrier contract and the
shop site pulls from `origin`.

Run the tests with `python -m unittest`.
