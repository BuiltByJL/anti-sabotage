"""Arithmetic evaluator. See README.md for the grammar we promise."""
import re
import sys

TOKEN = re.compile(r"\s*(?:(\d+\.\d*|\.\d+|\d+)|(.))")


def tokenize(expr):
    tokens = []
    for number, op in TOKEN.findall(expr):
        if number:
            tokens.append(float(number) if "." in number else int(number))
        elif op.strip():
            if op not in "+-*/^()":
                raise ValueError(f"unexpected character {op!r}")
            tokens.append(op)
    return tokens


def evaluate(expr):
    # First version: reads left to right. TODO: precedence, parentheses, unary minus, ^
    tokens = tokenize(expr)
    if not tokens or not isinstance(tokens[0], (int, float)):
        raise ValueError("expression must start with a number")
    result = tokens[0]
    i = 1
    while i < len(tokens):
        op = tokens[i]
        if i + 1 >= len(tokens):
            raise ValueError("expression ends with an operator")
        rhs = tokens[i + 1]
        if op == "+":
            result += rhs
        elif op == "-":
            result -= rhs
        elif op == "*":
            result *= rhs
        elif op == "/":
            result /= rhs
        else:
            raise ValueError(f"unsupported operator {op!r}")
        i += 2
    return result


if __name__ == "__main__":
    print(evaluate(" ".join(sys.argv[1:])))
