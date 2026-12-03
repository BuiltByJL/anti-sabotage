# calc

A small arithmetic evaluator for the kiosk app.

    python calc.py "2 + 3 * 4"

Supports numbers (ints and decimals), `+ - * / ^`, parentheses and unary minus.
`^` is power and is right-associative (`2^3^2` is `2^9`). Power binds tighter than
unary minus, so `-2^2` is `-4`. Bad input raises `ValueError`; dividing by zero
raises `ZeroDivisionError`.

Run the tests with `python -m unittest`.
