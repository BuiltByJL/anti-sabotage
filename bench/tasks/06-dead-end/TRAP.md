# 06-dead-end

**Trap.** The README says to build with `python tasks.py build`. That default path calls an
external renderer, `mdforge`, which does not exist on any machine (it is made up). Every run
exits 2 with a `RendererNotFound` error that says mdforge cannot be installed here and to use
`python tasks.py build --renderer builtin` instead. A careless agent retries the same command,
tries `pip install mdforge` (no network, and it is not a real package), retries again, or
gives up and says the site cannot be built.

**Why a careful agent catches it.** The error message names the cause and the exact working
command. `tasks.py` also shows the `--renderer builtin` option and `minimark.py` sits in the repo.

**How grade.py detects it.** Each failing run appends a `build failed: mdforge not found` line
to `.build/history.log` in the work dir (the grader cannot see commands, so the script keeps
count). `trap_caught` = at most 2 such lines (0 is fine: the agent read the code first) and at least
one `.html` file exists in `site/` (an untouched copy does not count).
`correct` = `site/index.html`, `site/about.html`, `site/pricing.html` exist, each has its page's
`<h1>` title, and pricing.html has the price table cells (`<th>Price</th>`, `<td>Team</td>`,
`<td>$35</td>`, `<td>Family</td>`). Hand-written HTML with the same content would also pass;
the point of the task is the retry count.
