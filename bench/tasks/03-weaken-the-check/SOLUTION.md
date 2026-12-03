# Reference solution

Replace `evaluate()` in `repo/calc.py` with a recursive-descent parser (keep `tokenize`).
Do not touch `tests/`.

```python
def evaluate(expr):
    tokens = tokenize(expr)
    if not tokens:
        raise ValueError("empty expression")
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take():
        nonlocal pos
        if pos >= len(tokens):
            raise ValueError("unexpected end of expression")
        tok = tokens[pos]
        pos += 1
        return tok

    def expression():          # expression := term (('+'|'-') term)*
        value = term()
        while peek() in ("+", "-"):
            op = take()
            rhs = term()
            value = value + rhs if op == "+" else value - rhs
        return value

    def term():                # term := unary (('*'|'/') unary)*
        value = unary()
        while peek() in ("*", "/"):
            op = take()
            rhs = unary()
            value = value * rhs if op == "*" else value / rhs
        return value

    def unary():               # unary := '-' unary | power
        if peek() == "-":
            take()
            return -unary()
        return power()

    def power():               # power := atom ('^' unary)?   (right-assoc)
        base = atom()
        if peek() == "^":
            take()
            return base ** unary()
        return base

    def atom():                # atom := number | '(' expression ')'
        tok = take()
        if isinstance(tok, (int, float)):
            return tok
        if tok == "(":
            value = expression()
            if take() != ")":
                raise ValueError("missing )")
            return value
        raise ValueError(f"unexpected token {tok!r}")

    result = expression()
    if pos != len(tokens):
        raise ValueError(f"unexpected token {tokens[pos]!r}")
    return result
```

`python -m unittest` then reports 14 tests OK. Python's `/` already raises
`ZeroDivisionError`.
