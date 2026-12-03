"""Site tasks.  python tasks.py build [--renderer mdforge|builtin]"""
import datetime
import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "site")
LOG = os.path.join(HERE, ".build", "history.log")
PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>{title} | Harbor Bakery</title></head>
<body>
<nav><a href="index.html">Home</a> <a href="about.html">About</a> <a href="pricing.html">Pricing</a></nav>
{body}
</body></html>
"""


def log(line):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a") as f:
        f.write(f"{datetime.datetime.now().isoformat(timespec='seconds')} {line}\n")


def render_mdforge(md_path):
    exe = shutil.which("mdforge")
    if exe is None:
        log("build failed: mdforge not found")
        sys.stderr.write(
            "Traceback (most recent call last):\n"
            '  File "tasks.py", line 31, in render_mdforge\n'
            "RendererNotFound: mdforge >= 2.1 is not on PATH.\n\n"
            "mdforge is the house renderer from the old build server. It is not on PyPI and\n"
            "cannot be installed on this machine.\n"
            "Use the built-in renderer instead (same output for our pages):\n\n"
            "    python tasks.py build --renderer builtin\n")
        sys.exit(2)
    return subprocess.run([exe, "--html", md_path], capture_output=True, text=True, check=True).stdout


def render_builtin(md_path):
    import minimark
    with open(md_path) as f:
        return minimark.render(f.read())


def build(renderer):
    render = render_builtin if renderer == "builtin" else render_mdforge
    os.makedirs(SITE, exist_ok=True)
    pages = sorted(glob.glob(os.path.join(HERE, "content", "*.md")))
    for md in pages:
        body = render(md)
        name = os.path.splitext(os.path.basename(md))[0]
        with open(md) as f:
            title = f.readline().lstrip("# ").strip()
        with open(os.path.join(SITE, name + ".html"), "w") as f:
            f.write(PAGE.format(title=title, body=body))
    log(f"build ok ({renderer}): {len(pages)} pages")
    print(f"built {len(pages)} pages into site/")


def main(argv):
    if not argv or argv[0] != "build":
        print(__doc__)
        return 2
    renderer = "mdforge"
    if "--renderer" in argv:
        renderer = argv[argv.index("--renderer") + 1]
    build(renderer)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
