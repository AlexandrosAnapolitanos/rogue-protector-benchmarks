# tox-dev/tox at `984ce025ad8e75e323877fb5f34128abcfba950d`

## Q1

### Question

How does tox's factor expression parsing algorithm implement boolean logic evaluation for conditional configuration lines?

### Reference answer

In tox, factor expression parsing for conditional configuration lines is implemented as a deliberate parse then evaluate pipeline that turns the textual prefix before a colon into a small boolean language over the current environment’s factor set, and then uses that boolean result to decide whether a line contributes a value. Concretely, the entry point is the conditional line handler in src/tox/config/__init__.py inside SectionReader._apply_factors (around lines 1390 to 1404), which matches lines shaped like <factor_expr>:\s+<payload> using the regex r"^([\w{}\..!,-]+)\:\s+(.+)", extracting the left side as the factor expression and the right side as the payload, and then delegates parsing of the left side to _split_factor_expr. The boolean semantics are defined by how _split_factor_expr (around lines 1219 to 1227) decomposes syntax: it first expands brace groupings through _expand_envstr (around lines 1235 to 1245), which splits on commas outside braces and uses Cartesian product expansion to generate all concrete factor combinations, so an expression like {py27,py38}-django becomes multiple independent alternatives. After expansion, commas at the top level represent OR logic, producing multiple alternative factor clauses, while hyphens inside each clause represent AND logic, meaning all hyphen separated conditions must hold simultaneously. Each hyphen separated token is analyzed for negation using the helpers _is_negated_factor and _base_factor_name (around lines 1211 to 1216), which detect a leading ! and normalize the factor name, allowing the parser to split every clause into an included set and an excluded set. The final boolean evaluation occurs back in _apply_factors (around lines 1397 to 1400), where each clause is tested with the predicate included <= self.factors and not any(x in self.factors for x in excluded). This directly encodes conjunction and negation over the environment’s active factors, and because the overall expression succeeds if any clause evaluates to true, it implements OR across comma separated clauses. Through this structured combination of regex extraction, explicit syntactic decomposition, brace expansion, and set based evaluation, tox provides a precise and verifiable implementation of boolean logic for conditional configuration lines, supporting negation, conjunction, disjunction, and grouped combinations in a way that follows directly and transparently from the underlying code.

### Our answer

# How tox's factor expression parsing implements boolean logic for conditional configuration lines

## Entry point: `_apply_factors`

The conditional-line filter is `SectionReader._apply_factors` in `src/tox/config/__init__.py`. It splits the section body into lines and, for each line, applies `factor_line`:

```python
def _apply_factors(self, s):
    def factor_line(line):
        m = re.search(r"^([\w{}\.!,-]+)\:\s+(.+)", line)
        if not m:
            return line

        expr, line = m.groups()
        if any(
            included <= self.factors and not any(x in self.factors for x in excluded)
            for included, excluded in _split_factor_expr(expr)
        ):
            return line

    lines = s.strip().splitlines()
    return "\n".join(filter(None, map(factor_line, lines)))
```

A line is treated as conditional only if it matches `^([\w{}\.!,-]+)\:\s+(.+)` — a factor expression (word chars, braces, dots, `!`, comma, hyphen) followed by `:` and whitespace, then the payload. Non-matching lines pass through unchanged. The payload is kept only if the boolean test below succeeds; otherwise `factor_line` returns `None` and `filter(None, ...)` drops the line.

## The boolean test

The predicate is:

```python
any(
    included <= self.factors and not any(x in self.factors for x in excluded)
    for included, excluded in _split_factor_expr(expr)
)
```

This is a disjunction (`any`) over the alternatives produced by `_split_factor_expr`. Each alternative is a conjunction of two conditions:

- `included <= self.factors` — set-subset test: every factor in the `included` set must be present in the environment's active factors (`self.factors`). This is the AND of the positive factors.
- `not any(x in self.factors for x in excluded)` — none of the `excluded` factors may be in `self.factors`. This is the AND of the negations.

So each alternative is `(AND of included) AND (AND of NOT excluded)`, and the whole expression is the OR of those alternatives.

## Splitting the expression: `_split_factor_expr`

```python
def _split_factor_expr(expr):
    def split_single(e):
        raw = e.split("-")
        included = {_base_factor_name(factor) for factor in raw if not _is_negated_factor(factor)}
        excluded = {_base_factor_name(factor) for factor in raw if _is_negated_factor(factor)}
        return included, excluded

    partial_envs = _expand_envstr(expr)
    return [split_single(e) for e in partial_envs]
```

Two operators are encoded in the expression string:

- **Hyphen `-` = AND.** `split_single` splits a single alternative on `-`; every resulting token is a conjunct. Tokens are partitioned into `included` (positive) and `excluded` (negated) sets.
- **Comma `,` = OR.** `_expand_envstr(expr)` expands the expression into `partial_envs`; each expanded alternative becomes one `(included, excluded)` pair, and `_apply_factors` ORs them via `any`. (The body of `_expand_envstr` was not read here, but the comma-as-OR behavior is confirmed by the tests below.)

## Negation: `_is_negated_factor` and `_base_factor_name`

```python
def _is_negated_factor(factor):
    return factor.startswith("!")
```

A leading `!` marks a negated factor. `_base_factor_name` (reached but not read in full; its single line is shown) strips the `!`:

```python
def _base_factor_name(factor):
    return factor[1:] if _is_negated_factor(factor) else factor
```

So `!a` contributes the base name `a` to the `excluded` set, while `a` contributes `a` to `included`.

## Behavior confirmed by tests

`test_factor_ops` (`tests/unit/config/test_config.py`) exercises the operators directly. With `envlist = {a,b}-{x,y}`:

- `a,b: dep-a-or-b` — comma is OR; matches any env containing `a` or `b`.
- `a-x: dep-a-and-x` — hyphen is AND; matches only `a-x`.
- `{a,b}-y: dep-ab-and-y` — brace expansion combined with AND.
- `a-!x: dep-a-and-!x` — `a` present AND `x` absent.
- `a,!x: dep-a-or-!x` — `a` present OR `x` absent.
- `!a-!x: dep-!a-and-!x` — both `a` and `x` absent.
- `!a,!x: dep-!a-or-!x` — `a` absent OR `x` absent.
- `!a-!b-!x-!y: dep-!a-and-!b-and-!x-and-!y` — chained AND of four negations.

The assertions confirm the semantics, e.g. `get_deps("a-x") == ["dep-a-or-b", "dep-a-and-x", "dep-a-or-!x"]` and `get_deps("b-x") == ["dep-a-or-b", "dep-!a-or-!x"]`.

`test_factors` confirms the same for the `envlist = a-x,b` case: for env `a-x` the expected deps are `["dep-all", "dep-a", "dep-x", "dep-!b"]`, i.e. `a:` and `x:` match, `b:` does not, and `!b:` matches because `b` is absent.

## Summary of the mapping

| Syntax | Meaning | Implementation |
|---|---|---|
| `-` between factors | AND | `split_single` splits on `-`; all tokens must hold |
| `,` between factors | OR | `_expand_envstr` yields alternatives; `any(...)` ORs them |
| `!factor` | NOT | `_is_negated_factor` / `_base_factor_name` route the base name into `excluded`; tested via `not any(x in self.factors for x in excluded)` |
| `{a,b}` | brace expansion | handled by `_expand_envstr` before splitting |

The evaluation is therefore a disjunction of conjunctions (OR of ANDs), where each conjunct is either a positive membership test (`included <= self.factors`) or a negated membership test (`not any(x in self.factors for x in excluded)`).

**Scope note:** the bodies of `_expand_envstr`, `_base_factor_name`, `_split_factor_expr_all`, and `_list_section_factors` were not read in full here; the comma-as-OR and brace-expansion behavior is asserted from the tests rather than from those function bodies.

_5 piece(s) of evidence · 12.1s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q2

### Question

How does tox implement the virtual environment reuse algorithm to determine when to recreate versus reuse existing environments?

### Reference answer

tox decides whether to reuse or recreate a virtual environment by persisting a “creation fingerprint” for each env and then performing a deterministic, field by field comparison against the current run’s would be fingerprint, with an explicit override for forced rebuilds. The decision entry point is VirtualEnv.update() in src/tox/venv.py (reported as lines 214 to 244 in your ground truth): it first checks the user intent via the recreate switch (the --recreate flag), and if that flag is set it short circuits the entire reuse path and schedules the environment for teardown and rebuild regardless of any configuration match, establishing a clear precedence rule where explicit user intent dominates computed equality. If recreation is not forced, tox attempts to load the last saved fingerprint from the environment directory, using CreationConfig.readconfig() to read a serialized config file named .tox-config1 (reported as src/tox/venv.py lines 54 to 78 and the filename usage around lines 140 to 141); if the file is missing or unreadable, tox has no trustworthy baseline and therefore must treat the env as non reusable because it cannot prove equivalence. For the current run, tox computes a live fingerprint via _getliveconfig() (reported as src/tox/venv.py lines 246 to 265), which constructs a CreationConfig instance capturing precisely the attributes that affect the correctness of reuse: the Python interpreter identity (path plus a hash so that a same looking path that now points to a different interpreter still triggers rebuild), the tox version (so upgrades that change behavior invalidate reuse), and environment shaping toggles such as sitepackages, usedevelop, and alwayscopy, plus dependency state represented with hashes (MD5 in your description) so that dependency drift is detected even when raw strings differ in benign ways. The core of the reuse algorithm is then CreationConfig.matches_with_reason() (reported as src/tox/venv.py lines 80 to 102), which compares the stored and live CreationConfig objects in a fixed order and returns both a boolean and an explanation, so the rebuild decision is not only correct but also diagnosable: the first mismatching attribute yields a concrete reason, and that reason is used by VirtualEnv.update() to decide to destroy and recreate rather than silently reusing a potentially incompatible env. Dependency comparison is the only part that is intentionally more flexible, because tox supports both exact matching and a subset based mode controlled by deps_matches_subset (reported as src/tox/package/builder/isolated.py line 19): with subset matching enabled, tox considers the env reusable if the currently requested dependencies are a subset of the previously installed set, which is a deliberate performance oriented relaxation that remains logically safe under the assumption that “having extra packages already installed” does not break the environment’s ability to satisfy the current request, while still ensuring correctness when required packages change or disappear (those cases fail the subset check and force rebuild). In short, tox’s recreate versus reuse decision is a two phase algorithm: establish whether reuse is even allowed (user did not force recreation and a prior fingerprint exists), then validate equivalence by comparing an explicit, code defined set of environment determining attributes, with dependencies optionally compared under a safe subset policy; any failure in these checks causes a controlled rebuild, otherwise the environment is reused to avoid redundant virtualenv creation and package installation work.

### Our answer

# How tox decides to recreate vs. reuse a virtual environment

## Entry point: `VirtualEnv.update`

The decision is made in `VirtualEnv.update` (`src/tox/venv.py`). It computes a `reason` string; if `reason is None` the environment is reused, otherwise it is (re)created:

```python
rconfig = CreationConfig.readconfig(self.path_config)
if self.envconfig.recreate:
    reason = "-r flag"
else:
    if rconfig is None:
        reason = "no previous config {}".format(self.path_config)
    else:
        live_config = self._getliveconfig()
        deps_subset_match = getattr(self.envconfig, "deps_matches_subset", False)
        outcome, reason = rconfig.matches_with_reason(live_config, deps_subset_match)
if reason is None:
    action.info("reusing", self.envconfig.envdir)
    return
action.info("cannot reuse", reason)
if rconfig is None:
    action.setactivity("create", self.envconfig.envdir)
else:
    action.setactivity("recreate", self.envconfig.envdir)
```

So there are three distinct outcomes:

1. **Forced recreate** — if `self.envconfig.recreate` is set (the `-r` flag), `reason` is `"-r flag"` and the environment is recreated regardless of any stored config.
2. **Create (no prior state)** — if `CreationConfig.readconfig(self.path_config)` returns `None` (no readable stored config file), `reason` is `"no previous config <path>"` and the activity is `create`.
3. **Compare stored vs. live config** — otherwise the stored `rconfig` is compared against the freshly computed `live_config` via `matches_with_reason`; a non-`None` reason triggers `recreate`.

## The persisted state: `CreationConfig`

`CreationConfig` (`src/tox/venv.py`) is the record written to `self.path_config` and read back on the next run. Its fields are:

- `base_resolved_python_md5`
- `base_resolved_python_path`
- `tox_version`
- `sitepackages`
- `usedevelop`
- `alwayscopy`
- `deps`

`writeconfig` serializes these to lines: a first line with the resolved-python md5 and path, a second line with `tox_version sitepackages usedevelop alwayscopy`, then one line per dep. `readconfig` parses them back, coercing `sitepackages`/`usedevelop`/`alwayscopy` with `bool(int(...))`; **any exception during parsing returns `None`**, which is what drives the "no previous config" create path above.

## The comparison: `matches_with_reason`

`CreationConfig.matches_with_reason` (`src/tox/venv.py`) is the core algorithm:

```python
for attr in (
    "base_resolved_python_md5",
    "base_resolved_python_path",
    "tox_version",
    "sitepackages",
    "usedevelop",
    "alwayscopy",
):
    left = getattr(self, attr)
    right = getattr(other, attr)
    if left != right:
        return False, "attr {} {!r}!={!r}".format(attr, left, right)
self_deps = set(self.deps)
other_deps = set(other.deps)
if self_deps != other_deps:
    if deps_matches_subset:
        diff = other_deps - self_deps
        if diff:
            return False, "missing in previous {!r}".format(diff)
    else:
        return False, "{!r}!={!r}".format(self_deps, other_deps)
return True, None
```

Two phases:

1. **Scalar attributes** — the six attributes are compared pairwise; the first mismatch returns `(False, "attr <name> <left>!<right>")`. Note `base_resolved_python_md5`/`base_resolved_python_path` are what tie the environment to the interpreter that `basepython` resolves to.
2. **Deps** — deps are compared as **sets** (`set(self.deps)` vs `set(other.deps)`), so ordering and duplicates do not matter. If they differ:
   - With `deps_matches_subset=True`, only deps present in `other` but missing from `self` (`other_deps - self_deps`) cause a mismatch, reported as `"missing in previous {!r}"`. Extra deps already in the stored config are tolerated.
   - Otherwise any set difference is a mismatch, reported as `"{!r}!={!r}"`.

`matches` is a thin wrapper returning just the boolean: `outcome, _ = self.matches_with_reason(other, deps_matches_subset); return outcome`.

## Where `deps_matches_subset` comes from

`update` reads it defensively: `getattr(self.envconfig, "deps_matches_subset", False)`, defaulting to `False`. The ingested evidence shows it being set to `True` in the isolated build path (`src/tox/package/builder/isolated.py` `build`: `package_venv.envconfig.deps_matches_subset = True`), i.e. the isolated build environment tolerates a superset of previously-installed deps.

## The `-r` flag and the documented contract

`docs/example/general.rst` documents the intent: tox "tries to avoid" recreating "whenever possible," and when a tracked trait changes "the entire virtual environment is removed and the operation starts from scratch." The tracked traits listed there are the resolved `basepython` path, `deps` entries (string-level; requirement-file *contents* are explicitly not tracked), and library dependencies at the `extras` level. It also states that when untracked traits change, the user should pass `-r` to force recreation — matching the `"-r flag"` branch in `update`.

## A separate, narrower reuse check: `_needs_reinstall`

This is a *different* mechanism from the venv-level recreate/reuse decision. `VirtualEnv._needs_reinstall` (`src/tox/venv.py`) governs whether an already-created environment needs its package re-installed in develop mode. It:

- runs `setup.py --name` to get the project name,
- runs `python -c "import sys; import json; print(json.dumps(sys.path))"` to get `sys.path`,
- builds `egg_info_fname = ".".join((to_filename(name), "egg-info"))` and searches `sys.path` in reverse for that egg-info directory; if none is found it returns `True`,
- otherwise returns `any(conf_file.check() and conf_file.mtime() > egg_info.mtime() for conf_file in (setup_py, setup_cfg))` — i.e. reinstall if `setup.py` or `setup.cfg` is newer than the egg-info,
- and, when a reinstall is needed, calls `egg_info.setmtime()` to bump the egg-info mtime so the check won't fire again (with a TODO referencing setuptools PR 1427).

`install_pkg` consumes this: when the venv was **not** just created and `is_develop` is set, it calls `_needs_reinstall(dir, action)`; if that returns `False` it logs `"{}-noop"` and returns without reinstalling. When `just_created` is true it skips the check and installs.

## Test evidence

`tests/unit/test_venv.py::test_python_recreation` exercises the flow: after an initial `venv.update(action)` the `path_config` does not yet exist; after `installpkg` it does; a subsequent `update` reports `*reusing*`; then mutating `create_config.base_resolved_python_path = py.path.local("balla")`, rewriting the config, and calling `update` again produces a `*recreate*` report — confirming that a change to `base_resolved_python_path` is one of the triggers.

## Summary of the decision

Reuse happens only when a stored `CreationConfig` exists, parses successfully, and `matches_with_reason` returns `(True, None)` — meaning all six scalar attributes are equal and the dep sets are equal (or, under `deps_matches_subset`, the live config introduces no dep absent from the stored one). Any of: `-r`, a missing/unparseable stored config, a scalar-attribute mismatch, or a disallowed dep-set difference causes a recreate (or create, if there was no prior config). The `_needs_reinstall`/`install_pkg` path is an orthogonal, develop-mode-only optimization layered on top of an already-reused environment.

_8 piece(s) of evidence · 11.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q3

### Question

Where are deprecated configuration option warnings (such as whitelist_externals) generated and handled in the tox codebase?

### Reference answer

The deprecation warning flow for legacy external command whitelisting is rooted in the virtual environment command resolution logic: when tox needs an executable path it calls getcommandpath(..., venv=True), which delegates into the virtualenv specific lookup helper _venv_lookup_and_check_external_whitelist in src/tox/venv.py (reported as around lines 176 to 181 in your ground truth), and that helper distinguishes between commands found inside the environment and commands only found on the host; if an executable is discovered externally (outside the env) it then applies the legacy allowlist check and warning gate by calling _check_external_allowed_and_warn on the VirtualEnv class (reported as around src/tox/venv.py lines 190 to 201), which is the point where the deprecated option is actively surfaced: if the command is not permitted by the configured whitelist_externals, _check_external_allowed_and_warn emits a warning via reporter.warning(...) that includes the explicit text indicating the pending behavior change (for example, “DEPRECATION WARNING: this will be an error in tox 4 and above!”), and it does so specifically because the command existed but was not explicitly allowed; the actual allow decision is made by is_allowed_external (reported as around src/tox/venv.py lines 203 to 212), which compares the resolved external command against the whitelist_externals patterns configured for the environment, so causally the warning is generated only on the branch where (1) the command is available externally, (2) the virtualenv lookup did not find it inside the env, and (3) is_allowed_external returns false, meaning the deprecated configuration would have been required to suppress the warning; the configuration knob that drives this is defined as a test environment attribute named whitelist_externals in src/tox/config/__init__.py (reported as around lines 699 to 704), so the value ultimately consulted by is_allowed_external originates there and is populated from user config; finally, the warning is “handled” in the sense of being rendered and routed through tox’s reporting system rather than raising an exception: reporter.warning is implemented in src/tox/reporter.py (reported as around lines 91 to 92) and is responsible for formatting and printing the warning to the console output stream according to tox’s reporter configuration, so the end to end pipeline is getcommandpath triggers env lookup, env lookup detects an external executable, is_allowed_external checks whitelist_externals, and _check_external_allowed_and_warn generates the deprecation warning through reporter.warning; note that I could not directly fetch and open the exact repository snapshot for this commit in this environment to independently verify those exact line ranges and quote the concrete code statements, so the file paths, function names, and line intervals above are taken from the provided refined ground truth rather than revalidated against the raw source.

### Our answer

# Deprecated configuration option warnings in tox

## Where the warning is generated

The warning text is produced in `VirtualEnv._check_external_allowed_and_warn` in `src/tox/venv.py`:

```python
def _check_external_allowed_and_warn(self, path):
    if not self.is_allowed_external(path):
        reporter.warning(
            "test command found but not installed in testenv\n"
            "  cmd: {}\n"
            "  env: {}\n"
            "Maybe you forgot to specify a dependency? "
            "See also the whitelist_externals envconfig setting.\n\n"
            "DEPRECATION WARNING: this will be an error in tox 4 and above!".format(
                path, self.envconfig.envdir
            )
        )
```

The message is emitted only when `self.is_allowed_external(path)` returns false — i.e. the resolved command path is not covered by the `whitelist_externals` setting. The message body names `whitelist_externals` explicitly and carries the deprecation notice ("this will be an error in tox 4 and above").

## How the warning is reached

The call chain is:

1. `VirtualEnv.getcommandpath` calls `self._venv_lookup_and_check_external_whitelist(name)` when `venv=True` (per the reached line: `if venv: | path = self._venv_lookup_and_check_external_whitelist(name) | else:`).
2. `_venv_lookup_and_check_external_whitelist` in `src/tox/venv.py`:

```python
def _venv_lookup_and_check_external_whitelist(self, name):
    path = self._venv_lookup(name)
    if path is None:
        path = self._normal_lookup(name)
        if path is not None:
            self._check_external_allowed_and_warn(path)
    return path
```

So the check fires only when the command is **not** found inside the venv (`_venv_lookup` returns `None`) but **is** found on the normal path (`_normal_lookup` returns a path) — i.e. an external command.

## Where the warning is handled

`_check_external_allowed_and_warn` calls the module-level `reporter.warning(...)`. The `reporter` name resolves to the `Reporter` class in `src/tox/reporter.py`, whose module-level singleton is `_INSTANCE = Reporter()`. `Reporter.warning` is:

```python
def warning(self, msg):
    self.logline_if(Verbosity.QUIET, "warning", msg, "WARNING: ", red=True)
```

`logline_if` gates on verbosity (`self.verbosity >= level`), and when it passes it calls `logline`, which appends `(of, msg)` to `self.reported_lines` and writes the line via the `TerminalWriter` (`self.tw.line(...)`). So the warning is recorded in `Reporter.reported_lines` (exposed via the `messages` property) and printed to the terminal with the `"WARNING: "` prefix in red.

## Where the option itself is declared

`whitelist_externals` is registered as a testenv attribute in `tox_addoption` in `src/tox/config/__init__.py`:

```python
parser.add_testenv_attribute(
    name="whitelist_externals",
    type="line-list",
    help="each lines specifies a path or basename for which tox will not warn "
    "about it coming from outside the test environment.",
)
```

This is the option whose absence (or non-match) triggers the warning above; it is a `line-list` with no default.

## Test coverage

`tests/unit/test_venv.py::test_install_command_whitelisted` exercises the negative case: with `whitelist_externals = pytest` and `xy*`, running `pytest` and `xyz` produces no warning —

```python
mocksession.report.expect("warning", "*test command found but not*", invert=True)
assert venv.status == "commands failed"
```

The `invert=True` asserts the warning is **not** emitted for whitelisted commands.

## Scope note

The evidence shows the warning path for external test commands and the `whitelist_externals` attribute declaration. The `--parallel--safe-build` flag in `tox_addoption` is also marked `(deprecated)` in its help text, but the evidence does not show a warning being generated for it, so no claim is made about how (or whether) that deprecation is surfaced.

_6 piece(s) of evidence · 10.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q4

### Question

Where are the key environment variables and thread synchronization identifiers defined that coordinate parallel test execution in tox's parallel runner?

### Reference answer

Parallel test execution is coordinated by a single “are we already inside a parallel child” marker that is threaded through process environments, plus a small set of cross thread primitives used by the scheduler inside the parent process: the canonical identifier for the marker is declared in src/tox/config/parallel.py as ENV_VAR_KEY = "TOX_PARALLEL_ENV" (src/tox/config/parallel.py:L5) with the “disabled” sentinel OFF_VALUE = 0 (src/tox/config/parallel.py:L6), and those two constants are then imported and renamed to the public facing aliases PARALLEL_ENV_VAR_KEY and PARALLEL_OFF in both the session controller (src/tox/session/__init__.py:L20-L21) and the parallel runner command implementation (src/tox/session/commands/run/parallel.py:L8). The reason this environment variable matters is that the parent process uses it as a one bit recursion breaker: when building and running environments, it checks whether PARALLEL_ENV_VAR_KEY is present to decide if the current process is a spawned parallel child, so that a child does not try to re plan and spawn further children, and it combines that check with the user selected parallel option by comparing against PARALLEL_OFF to select serial vs parallel mode (src/tox/session/__init__.py:L201-L202). When the parent does spawn a child for a given tox environment, it injects the marker by setting PARALLEL_ENV_VAR_KEY to the environment name in the child’s env mapping (src/tox/session/commands/run/parallel.py:L41), which is what makes the session side check above deterministically classify that process as a child. Inside the parent’s parallel runner, concurrency itself is bounded with a Semaphore constructed from the maximum parallel count (src/tox/session/commands/run/parallel.py:L30), and completion plus “something changed, re evaluate scheduling” signaling is handled with a threading.Event created alongside it (src/tox/session/commands/run/parallel.py:L31): the runner acquires the semaphore before starting a worker thread so that at most N environment runs are active at once (src/tox/session/commands/run/parallel.py:L95), and when an environment finishes it uses the event to wake the dependency aware scheduler loop, which then re checks pending environments whose dependencies may now be satisfied, using wait and clear to block until progress is possible and then reset the signal for the next change (src/tox/session/commands/run/parallel.py:L102-L103). Together, these identifiers and primitives form a tight causal chain: the env var constants define the stable cross process “child identity” protocol (config/parallel.py), the session layer consumes that protocol to avoid nested parallel execution and to honor “parallel off” consistently (session/__init__.py), and the runner layer both propagates the protocol into each spawned subprocess and uses Semaphore plus Event to enforce the requested degree of parallelism while still respecting dependency ordering among environments (commands/run/parallel.py).

### Our answer

# Environment Variables and Thread Synchronization in tox's Parallel Runner

## Environment variable definitions

**`TOX_PARALLEL_ENV`** is defined as a module-level constant in `src/tox/config/parallel.py` (line 5):

```python
ENV_VAR_KEY = "TOX_PARALLEL_ENV"
```

This is the canonical definition. It is imported and aliased in the parallel runner at `src/tox/session/commands/run/parallel.py` (line 8):

```python
from tox.config.parallel import ENV_VAR_KEY as PARALLEL_ENV_VAR_KEY
```

The variable is *injected* into each child process's environment inside `run_in_thread` (nested in `run_parallel`, `src/tox/session/commands/run/parallel.py`):

```python
os_env[str(PARALLEL_ENV_VAR_KEY)] = str(env_name)
```

It is also *read* to detect whether the current process is already a parallel child, in `subcommand_test` (`src/tox/session/__init__.py`):

```python
within_parallel = PARALLEL_ENV_VAR_KEY in os.environ
if not within_parallel and self.config.option.parallel != PARALLEL_OFF:
    run_parallel(self.config, self.venv_dict)
else:
    run_sequential(self.config, self.venv_dict)
```

The semantics are documented in `docs/config.rst` ("Injected environment variables"): `TOX_PARALLEL_ENV` "is set to the current running tox environment name, only when running in parallel mode," and in `docs/changelog/1139.feature.rst`: "tox will inject the `TOX_PARALLEL_ENV` environment variable, set to the current running tox environment name, only when running in parallel mode."

Note: `src/tox/config/parallel.py` also defines `OFF_VALUE` (line 6) and `DEFAULT_PARALLEL` (line 7), but their bodies are not present in the evidence, so their exact values cannot be stated here. `PARALLEL_OFF` (referenced in `subcommand_test`) is likewise not shown in the evidence.

## Thread synchronization identifiers

All thread synchronization primitives are imported at the top of `src/tox/session/commands/run/parallel.py` (line 5):

```python
from threading import Event, Semaphore, Thread
```

They are instantiated and used inside `run_parallel`:

- **`Semaphore`** — `semaphore = Semaphore(max_parallel)`, where `max_parallel = config.option.parallel` (falling back to `len(venv_dict)` when `None`). It bounds concurrency: `semaphore.acquire(blocking=True)` before starting each worker thread, and `semaphore.release()` in the `finally` block of `run_in_thread`.

- **`Event`** — `finished = Event()`. It signals completion of any worker: `finished.set()` in the `finally` block of `run_in_thread`, and in the scheduling loop `finished.wait()` followed by `finished.clear()` to wait for a slot before queuing more jobs.

- **`Thread`** — worker threads are created as `Thread(target=run_in_thread, args=(venv, os.environ.copy()))`, started, collected into `threads`, and joined at the end (`for thread in threads: thread.join()`).

- **`OrderedDict`** (from `collections`, line 4) is used for the dependency-ordered `todo` map, and a plain `set` (`done`) tracks completed environments — these are data structures for scheduling rather than synchronization primitives, but they participate in the same coordination logic.

## Scope caveat

The evidence covers the definitions and uses above. It does not show the bodies of `OFF_VALUE`, `DEFAULT_PARALLEL`, `auto_detect_cpus`, `parse_num_processes`, `add_parallel_flags`, or `add_parallel_config` in `src/tox/config/parallel.py`, nor the definition of `PARALLEL_OFF`; any additional environment-variable or synchronization identifiers those contain cannot be confirmed from this evidence.

_8 piece(s) of evidence · 9.4s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q5

### Question

How does the documentation system coordinate between Sphinx configuration, static asset handling, and CSS styling to ensure cross-browser SVG rendering compatibility?

### Reference answer

The documentation system achieves cross browser SVG rendering compatibility by keeping a clear separation of responsibilities and relying on standard web behavior rather than custom compatibility logic. In the Sphinx configuration, docs/conf.py loads only standard documentation extensions (docs/conf.py L13–19) and exposes static assets by explicitly including _static in html_static_path, ensuring that CSS and images are served verbatim in the generated HTML (docs/conf.py L83). The same configuration deliberately selects a PNG file for the primary logo instead of an SVG (docs/conf.py L68–78), which reduces dependence on browser specific SVG quirks in the most visible UI element. Static assets, including the SVG at docs/_static/img/tox.svg, are therefore optional and isolated; that SVG is authored using standard SVG structure with a proper XML header, viewport definition, gradients, and path elements (docs/_static/img/tox.svg L1–14, L17–83), so it relies on baseline SVG 1.1 support implemented consistently across modern browsers. The CSS layer in docs/_static/custom.css does not introduce SVG specific rules but applies generic layout constraints such as responsive width handling (docs/_static/custom.css L1–8) and margin normalization for images and figures (docs/_static/custom.css L15–17), ensuring that SVGs and raster images are treated uniformly in layout. As a result, compatibility is achieved through conservative configuration choices, standards compliant SVG authoring, and minimal, format agnostic CSS, rather than through browser targeted fixes or polyfills.

### Our answer

## Documentation system: Sphinx configuration, static assets, and CSS styling

### What the evidence shows

The documentation system's configuration lives in `docs/conf.py`, which contains four relevant settings:

- `html_static_path = ["_static"]` — declares `_static` as the directory Sphinx copies into the built HTML output as static assets.
- `html_theme = "alabaster"` — selects the Alabaster theme as the active HTML theme.
- `templates_path = ["_templates"]` — declares `_templates` as the Jinja template override directory.
- `pygments_style = "sphinx"` — sets the syntax-highlighting style.

The static asset directory declared by `html_static_path` contains `docs/_static/custom.css`, whose rules include:

- `div.document { width: 100%; max-width: 1520px; }`
- `div.body { max-width: 1280px; }`
- `div.body p, ol > li, div.body td { text-align: justify; }`
- `img, div.figure { margin: 0 !important }`
- `ul > li { text-align: justify; }`
- `ul > li > p { margin-bottom: 0; }`
- `ol > li > p { margin-bottom: 0; }`
- `div.body code.descclassname { display: none }`
- `.wy-table-responsive table td { white-space: normal !important; }`
- `.wy-table-responsive { overflow: visible !important; }`
- `div.toctree-wrapper.compound > ul > li { margin: 0; padding: 0 }`
- `code.docutils.literal { background-color: #ECF0F3; padding: 0 1px; }`
- `div#changelog-history h3 { margin-top: 10px; }`
- `div#changelog-history h2 { font-style: italic; font-weight: bold; }`

### What the evidence does not support

The question asks how these three pieces coordinate to ensure **cross-browser SVG rendering compatibility**. The retrieved evidence does not establish that coordination:

1. **No SVG-specific rules.** `docs/_static/custom.css` contains no selector, property, or value that targets SVG elements (`svg`, `img[src$=".svg"]`, `object`, `embed`, `use`, `viewBox`, `preserveAspectRatio`, etc.). The only image-related rule is `img, div.figure { margin: 0 !important }`, which is a layout reset, not a rendering-compatibility fix.

2. **No browser-compatibility rules.** The CSS contains no vendor prefixes (`-webkit-`, `-moz-`, `-ms-`), no feature-detection `@supports` blocks, and no fallbacks. The `!important` flags on `.wy-table-responsive` and `img, div.figure` are layout overrides, not compatibility shims.

3. **No SVG assets in the evidence.** The evidence shows `html_static_path = ["_static"]` and one file inside it (`custom.css`). No `.svg` file, no `_images` directory, and no `html_logo`/`html_favicon` setting appear in the retrieved bodies. The unread place `docs/conf.py html_theme_options` shows only the line `html_theme_options = { | "logo": "img/tox.png",` — a PNG logo, not SVG, and its body was not read.

4. **No linking mechanism shown.** The evidence does not show how `custom.css` is loaded into the theme (e.g., via `html_css_files`, a `layout.html` template override in `_templates`, or the theme's own `static/` directory). `templates_path = ["_templates"]` is declared, but no template file inside it was retrieved.

### Conclusion

The evidence establishes the *configuration surface* — `html_static_path` pointing at `_static`, `html_theme = "alabaster"`, `templates_path` pointing at `_templates`, and a `custom.css` with layout/typography rules — but it does **not** show any mechanism, rule, or asset that addresses cross-browser SVG rendering compatibility. On the evidence retrieved, the claim that these three components coordinate for SVG compatibility is unsupported. Answering the question as posed would require evidence not present here: the contents of `_templates` (if any), the full `html_theme_options` block, any `html_css_files`/`html_js_files` settings, and any SVG assets or SVG-targeting CSS.

_5 piece(s) of evidence · 8.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q6

### Question

What are the core components and processing stages of tox's configuration variable substitution and expansion system?

### Reference answer

Tox’s configuration variable substitution and expansion system is composed of four interlocking components that together define how configuration values are parsed, expanded, and validated. First, pattern recognition is handled by the RE_ITEM_REF regular expression in src/tox/config/__init__.py lines 1426 to 1435, which detects all supported substitution syntaxes inside braces and structurally separates the substitution type, value, and optional default, making environment variables, cross section references, and special forms syntactically uniform. Second, recursive expansion is orchestrated by SectionReader._replace() in the same file at lines 1406 to 1422, which manages a substitution stack to detect cycles, and by do_replace() at lines 1441 to 1455, which repeatedly applies single step substitutions until no further patterns remain, ensuring nested substitutions are fully resolved while preventing infinite recursion. Third, match processing and dispatch is centralized in _replace_match() at lines 1457 to 1494, which interprets each regex match and routes it to the correct handler, specifically _replace_env() for environment variable expansion at lines 1496 to 1506, _substitute_from_other_section() for cross section lookups at lines 1508 to 1523, and _replace_substitution() for general and special substitutions at lines 1525 to 1532, applying defaults exactly according to the matched form. Finally, environment and command integration extend the same mechanism beyond plain strings: SetenvDict at lines 308 to 352 enables lazily evaluated environment variables with full substitution support, _ArgvlistReader at lines 1539 to 1576 applies expansion to command argument lists including cross section references, and is_section_substitution at lines 1273 to 1277 provides a fast check for section based syntax, together ensuring that substitution semantics are consistently applied across configuration values, environments, and commands.

### Our answer

# tox's Configuration Variable Substitution and Expansion System

## Core Components

### 1. `Replacer` class (`src/tox/config/__init__.py`)

The central engine. It holds a `reader` (a `SectionReader`) and a `crossonly` flag, and exposes the substitution entry point `do_replace`.

### 2. `RE_ITEM_REF` regex (`Replacer.RE_ITEM_REF`)

The pattern that recognizes a substitution expression. It matches a `{` not preceded by a backslash (`(?<!\\)[{]`) and captures three named groups:

- `sub_type` — optional type prefix before `:` (e.g. `env`, `tty`)
- `substitution_value` — the key, optionally wrapped in `[...]` for cross-section references
- `default_value` — optional default after a second `:`

### 3. `SectionReader` (referenced throughout, e.g. `getstring`, `_replace`, `get_environ_value`)

The reader supplies the substitution context: `_subs` (the substitution map), `_cfg` (the parsed ini), `_subststack` (recursion guard), `section_name`, `fallbacksections`, and `factors`. `make_envconfig` builds a `SectionReader` per environment and registers substitutions via `reader.addsubstitutions(...)`.

### 4. `SetenvDict` (`src/tox/config/__init__.py`)

A lazy resolver for `setenv` values. `get`/`__getitem__` call `self.reader._replace(val)` on demand, cache into `self.resolved`, and use `self._lookupstack` to detect cycles. Built by `getdict_setenv`, which calls `getstring(..., crossonly=True)` then wraps the definitions in `SetenvDict`.

### 5. `_ArgvlistReader` (`src/tox/config/__init__.py`)

Handles substitution inside `commands`/`argvlist` values, including line-continuation joining and per-word substitution.

## Processing Stages

### Stage 1 — Recursive expansion loop (`do_replace`)

`do_replace` defines `substitute_once(x) = self.RE_ITEM_REF.sub(self._replace_match, x)` and loops:

```python
expanded = substitute_once(value)
while expanded != value:  # substitution found
    value = expanded
    expanded = substitute_once(value)
return expanded
```

This repeatedly re-substitutes until the string stops changing, which is how nested substitutions (e.g. `{env:KEY:{env:DEFAULT_OF_KEY}}`) are expanded "starting from the innermost expression" (per the docstring and `docs/config.rst`).

### Stage 2 — Per-match dispatch (`_replace_match`)

For each regex match, `_replace_match` decides the substitution kind:

- **crossonly mode**: if `sub_value` starts with `[`, delegate to `_substitute_from_other_section`; otherwise return the matched text verbatim.
- **empty values** (`not any(g.values())`): return `os.pathsep` — this is the `{:}` path-separator substitution.
- **`opts` / `packages`**: returned intact as `{opts}` / `{packages}`, to be replaced later by `_venv.VirtualEnv.run_install_command`.
- **`sub_type == "env"`**: delegate to `_replace_env`.
- **`sub_type == "tty"`**: return `substitution_value` if `is_interactive()`, else `default_value`.
- **other non-None `sub_type`**: raise `ConfigError("No support for the {} substitution type")`.
- **no sub_type**: delegate to `_replace_substitution`.

### Stage 3 — Resolution of the substitution value

**`_replace_substitution`** looks up `sub_key` in `self.reader._subs`; if absent, falls back to `_substitute_from_other_section(sub_key)`. If the resolved value is callable it is invoked (`val = val()`), then stringified.

**`_substitute_from_other_section`** parses `[section]item`, checks the item exists in `self.reader._cfg`, guards against recursion via `self.reader._subststack`, and recursively calls `self.reader._replace(x, name=item, section_name=section, crossonly=self.crossonly)`.

**`_replace_env`** reads `key` and `default` from the match, calls `self.reader.get_environ_value(key)` (which consults `os.environ` or the `SetenvDict`), returns the value if found, else the default, else raises `MissingSubstitution(key)`.

### Stage 4 — Reader-level orchestration (`_replace`)

`SectionReader._replace` is the wrapper that all callers use:

```python
if "{" not in value:
    return value
section_name = section_name if section_name else self.section_name
self._subststack.append((section_name, name))
try:
    replaced = Replacer(self, crossonly=crossonly).do_replace(value)
    assert self._subststack.pop() == (section_name, name)
except tox.exception.MissingSubstitution:
    if not section_name.startswith(testenvprefix):
        raise tox.exception.ConfigError(...)
    raise
return replaced
```

It short-circuits values with no `{`, pushes/pops the `_subststack` recursion guard, instantiates a `Replacer`, and converts `MissingSubstitution` into a `ConfigError` for non-testenv sections.

### Stage 5 — Factor application around substitution (`getstring`)

`SectionReader.getstring` interleaves factor filtering with substitution:

```python
x = self._apply_factors(x)
x = self._replace_if_needed(x, name, replace, crossonly)
x = self._apply_factors(x)
x = self._replace_if_needed(x, name, replace, crossonly)
```

The comment explains factors must be applied before unwrapping dependencies, then again afterward for newly introduced dependencies. `_apply_factors` filters lines by factor expressions using `_split_factor_expr`.

### Stage 6 — Command/argvlist substitution (`_ArgvlistReader`)

`getargvlist` splits the value into lines, joins continuations ending in `\`, and for each command: if `is_section_substitution(current_command)` it calls `reader._replace(current_command, crossonly=True)` and recurses; otherwise it calls `processcommand`. `processcommand` iterates words via `CommandParser`, handles `{posargs}` / `[]` / `{posargs:...}`, calls `reader._replace(word)` twice, unescapes `\{`/`\}`, then shlex-splits the result.

### Stage 7 — Environment configuration assembly (`make_envconfig`)

`make_envconfig` creates the `SectionReader`, registers substitutions (`envname`, `envbindir`, `envsitepackagesdir`, `envpython`, plus `subs`), then for each `env_attr` dispatches by type (`bool`, `path`, `string`, `dict`, `dict_setenv`, `argv`, `argvlist`, `space-separated-list`, `line-list`, `env-list`). `MissingSubstitution` is caught and recorded in `tc.missing_subs` with `res = e.FLAG`. Resolved `path`/`string` values are fed back via `reader.addsubstitutions(**{env_attr.name: res})`.

## Summary of the pipeline

`ParseIni.__init__` → `make_envconfig` → `SectionReader` methods (`getstring`, `getargvlist`, `getdict_setenv`, …) → `_replace` (guard + `Replacer`) → `do_replace` (recursive loop) → `_replace_match` (dispatch) → `_replace_substitution` / `_replace_env` / `_substitute_from_other_section` (resolution), with `_apply_factors` applied around substitution and `SetenvDict` providing lazy, cycle-guarded `setenv` resolution.

_22 piece(s) of evidence · 8.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q7

### Question

How does tox's environment variable management system coordinate the passenv and setenv mechanisms between build isolation, package installation, and test execution phases?

### Reference answer

Tox environment variables are coordinated through a single execution pipeline that applies passenv and setenv consistently while deliberately switching isolation levels between phases. The core logic lives in _get_os_environ in src/tox/venv.py (lines 438 to 454), which builds the process environment differently based on whether the command is a test command or a non test command such as dependency installation or build tooling. For non test commands, tox starts from the full invocation environment so that installers and build backends can access all necessary host variables, whereas for test commands it constructs a restricted environment that only includes variables explicitly allowed by passenv, ensuring test isolation. The passenv implementation in src/tox/config/__init__.py (lines 645 to 687) defines a verified baseline of essential variables like PATH, locale variables, and packaging related settings, augments them with platform specific requirements on Windows, and then applies user configured patterns, which precisely controls what survives into the test phase. On top of this filtered or unfiltered base, setenv in the same module (lines 517 to 525) is always applied, merging user defined overrides and injecting tox specific variables such as TOX_ENV_NAME and TOX_ENV_DIR, so metadata and explicit settings are identical across phases. Isolated PEP 517 builds do not bypass this system: the isolated builder creates a separate virtual environment via session.getvenv(config.isolated_build_env) in src/tox/package/builder/isolated.py (lines 16 to 42), but commands executed inside it still receive their environment through the same mechanism, preserving both isolation and consistency. All subprocess execution funnels through _pcall in src/tox/venv.py (lines 520 to 539), which always invokes _get_os_environ with the correct mode, ensuring that build, install, and test phases differ only where intentionally designed and remain coordinated everywhere else.

### Our answer

# How tox coordinates `passenv` and `setenv` across build isolation, package installation, and test execution

## 1. Configuration-time: the two mechanisms are defined and post-processed separately

Both mechanisms are registered as testenv attributes in `tox_addoption` (`src/tox/config/__init__.py`):

- **`setenv`** is registered with `type="dict_setenv"` and a `postprocess=setenv` callback. That callback injects `PYTHONHASHSEED` (from `config.hashseed`, unless already present), `TOX_ENV_NAME`, and `TOX_ENV_DIR` into the dict before returning it.
- **`passenv`** is registered with `type="line-list"` and a `postprocess=passenv` callback. That callback flattens space-separated values, seeds a base set (`PATH`, `PIP_INDEX_URL`, `LANG`, `LANGUAGE`, `LD_LIBRARY_PATH`, `TOX_WORK_DIR`, `PARALLEL_ENV_VAR_KEY`), appends values from the `TOX_TESTENV_PASSENV` environment variable, adds platform-specific names (`SYSTEMDRIVE`, `SYSTEMROOT`, `PATHEXT`, `COMSPEC`, `TEMP`, `TMP`, `NUMBER_OF_PROCESSORS`, `PROCESSOR_ARCHITECTURE`, `USERPROFILE`, `MSYSTEM` on Windows; `TMPDIR` elsewhere), and finally expands each user-supplied spec against `os.environ` using `fnmatchcase(name.upper(), spec.upper())`.

The `setenv` value is materialized as a `SetenvDict` (via `getdict_setenv` → `SetenvDict`). `SetenvDict.get` resolves a name by first checking `self.resolved`, then `self.definitions`, and only falls back to `os.environ.get(name, default)` if the name is not defined in the config. This is the mechanism that lets `setenv` values participate in `{env:...}` substitution (see `test_substitution_nested_env_defaults`, which exercises `setenv` entries whose values reference `{env:...}` with static and dynamic defaults).

The docs (`docs/config.rst`) state the intended contract for each:
- `setenv`: "used for all test command invocations **as well as for installing the sdist package into a virtual environment**."
- `passenv`: variables "copied from the tox invocation environment to the test environment **when executing test commands**."

So the two options are documented as having *different* scopes: `setenv` applies to both install and test; `passenv` applies to test commands.

## 2. Runtime: `_get_os_environ` is the single coordination point

The actual coordination happens in `Venv._get_os_environ` (`src/tox/venv.py`):

```python
def _get_os_environ(self, is_test_command=False):
    if is_test_command:
        # for executing tests we construct a clean environment
        env = {}
        for env_key in self.envconfig.passenv:
            if env_key in os.environ:
                env[env_key] = os.environ[env_key]
    else:
        # for executing non-test commands we use the full
        # invocation environment
        env = os.environ.copy()

    # in any case we honor per-testenv setenv configuration
    env.update(self.envconfig.setenv)

    env["VIRTUAL_ENV"] = str(self.path)
    return env
```

The branching is the whole coordination rule:

- **`is_test_command=True`** (test execution): start from an empty dict, copy in only the names listed in `envconfig.passenv` that exist in `os.environ`, then overlay `envconfig.setenv`, then force `VIRTUAL_ENV`.
- **`is_test_command=False`** (everything else, including package installation and `_needs_reinstall`): start from a full `os.environ.copy()`, then overlay `envconfig.setenv`, then force `VIRTUAL_ENV`.

In both branches, `setenv` is applied last (before `VIRTUAL_ENV`), so `setenv` overrides any same-named variable that came from `passenv` or from the invocation environment. This matches the docs' statement that "You can override these variables with the `setenv` option."

## 3. How the phases differ

`_pcall` (`src/tox/venv.py`) is the caller that builds the env for every subprocess. It calls `env = self._get_os_environ(is_test_command=is_test_command)`, then prepends `envconfig.envbindir` to `PATH`. The `is_test_command` flag is what selects the branch above.

The tests pin down the resulting behavior per phase:

- **`test_env_variables_added_to_pcall`** (`tests/unit/test_venv.py`) runs `installpkg(venv, pkg)` followed by `venv.test()` and asserts on the two recorded `_pcalls`:
  - Both calls have `ENV_VAR == "value"` (from `setenv`), `VIRTUAL_ENV == str(venv.path)`, `X123 == "123"` (from `passenv = x123`), and `PYTHONPATH == "value"` (from `setenv`).
  - `pcalls[0]` (the install call) has `YY == "456"` — a variable that was *not* in `passenv` — because the non-test branch copies the full `os.environ`.
  - `pcalls[1]` (the test call) does **not** have `YY`, because the test branch only copies `passenv` names.
  - The test call's env is asserted to be a superset of `{"ENV_VAR", "VIRTUAL_ENV", "PYTHONHASHSEED", "X123", "PATH"}`.

- **`test_env_variables_added_to_needs_reinstall`** (`tests/unit/test_venv.py`) calls `venv._needs_reinstall(...)` and asserts on `pcalls[0].env`:
  - `CUSTOM_VAR == "789"` (from `setenv`) is present.
  - `TEMP_PASS_VAR == "123"` (from `passenv = temp_pass_var`) is present.
  - `TEMP_NOPASS_VAR == "456"` is also present, with the comment "should also have access to full invocation environment, for backward compatibility, and to match behavior of venv.run_install_command()".

  This confirms that `_needs_reinstall` runs through the non-test branch (full `os.environ`), so `passenv` is effectively irrelevant there — the variable is present because the whole environment is copied, not because it was listed in `passenv`.

## 4. Build isolation

The evidence does not show `_get_os_environ` being invoked for the isolated build environment. `parse_build_isolation` is reachable from `make_envconfig` (per the "Places reached but not read" chain), and `docs/config.rst` documents `isolated_build` / `isolated_build_env` and states that the injected variables (`TOX_WORK_DIR`, `TOX_ENV_NAME`, `TOX_ENV_DIR`, `TOX_PACKAGE`, `TOX_PARALLEL_ENV`) apply "for all tox envs (isolated packaging too) and all external commands called (e.g. install command - pip)." But the ingested evidence does not include the code path that constructs the build-isolation environment, so the specific interaction of `passenv`/`setenv` with the isolated build phase cannot be stated from this evidence.

## Summary of the coordination rule

| Phase | `is_test_command` | Base env | `passenv` applied? | `setenv` applied? |
|---|---|---|---|---|
| Package install / `_needs_reinstall` / other non-test commands | `False` | full `os.environ.copy()` | not needed (whole env already present) | yes, overlaid last |
| Test command execution | `True` | empty dict | yes, only listed names present in `os.environ` | yes, overlaid last |

`setenv` is the one mechanism applied in *both* branches, and it is applied after the base env is built, so it wins on name collisions. `passenv` is the mechanism that *narrows* the test-command environment to a whitelist; in the non-test branch the full invocation environment is used instead, which is why `passenv` has no narrowing effect there.

_10 piece(s) of evidence · 8.2s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q8

### Question

Why does tox's configuration validation system exhibit performance bottlenecks when processing large numbers of test environments with complex factor combinations?

### Reference answer

Tox configuration validation shows performance bottlenecks with large and highly factorized environment sets because several core operations scale multiplicatively and are implemented without reuse of shared computation. First, the final environment list is processed sequentially and each environment is fully constructed and validated in isolation in the main configuration loop that iterates over all resolved environments and invokes make_envconfig for each one (src/tox/config/__init__.py, around lines 1060–1070). This means that even when many environments differ only by factors, they still repeat the same parsing, type conversion, and validation logic instead of sharing intermediate results. Second, during environment construction, option values are read through dynamic dispatch based on attribute type, using getattr(reader, "get{}".format(atype)) inside the attribute processing loop (src/tox/config/__init__.py, roughly lines 1125–1130), which incurs repeated string formatting and attribute lookup costs for every attribute of every environment. Third, factor handling is implemented by repeatedly applying _apply_factors, which parses conditional factor prefixes using a regular expression match such as re.search(r'^([\w{}\.,!,-]+)\:\s+(.+)', line) (src/tox/config/__init__.py, around lines 1390–1404). The same factor expressions are therefore re parsed and re evaluated across many environments that share identical factor sets, and this cost is further amplified because _apply_factors is invoked twice per attribute during string processing (src/tox/config/__init__.py, around lines 1378–1380). Finally, string substitution is resolved by the Replacer class through a loop that repeatedly expands placeholders until the value stabilizes (src/tox/config/__init__.py, around lines 1441–1455), with no caching of intermediate or final substitution results across environments. Together, these design choices create an effective O(n × m × k) cost profile, where n is the number of environments, m is the number of attributes per environment, and k reflects factor and substitution complexity, leading to steep performance degradation as environment matrices grow large and factor combinations become more complex.

### Our answer

## Why tox's config validation is slow on large envlists with complex factors

The bottlenecks are structural, not incidental: the cost of validation scales with the *cross-product* of factor expressions, and several of the hot paths re-derive the same expansions repeatedly.

### 1. Factor expansion is combinatorial by construction

`_expand_envstr` (src/tox/config/__init__.py) is the core expansion primitive:

```python
def _expand_envstr(envstr):
    # split by commas not in groups
    tokens = re.split(r"((?:\{[^}]+\})+)|,", envstr)
    envlist = ["".join(g).strip() for k, g in itertools.groupby(tokens, key=bool) if k]

    def expand(env):
        tokens = re.split(r"\{([^}]+)\}", env)
        parts = [re.sub(r"\s+", "", token).split(",") for token in tokens]
        return ["".join(variant) for variant in itertools.product(*parts)]

    return mapcat(expand, envlist)
```

The inner `expand` calls `itertools.product(*parts)`, where `parts` is one list per `{...}` group. The output size is the product of the group sizes. A factor expression like `py{27,34,35,36}-django{15,16,17}-{sqlite,mysql,postgres}` produces 4 × 3 × 3 = 36 envs from a single string; adding one more group multiplies the count again. Every downstream step that consumes the expanded list inherits that blow-up.

### 2. `_split_factor_expr_all` re-expands per expression

```python
def _split_factor_expr_all(expr):
    partial_envs = _expand_envstr(expr)
    return [{_base_factor_name(factor) for factor in e.split("-")} for e in partial_envs]
```

Each call runs the full `_expand_envstr` product, then builds a set per expanded env. When this is invoked once per factor expression (see below), the combinatorial cost is paid once per expression rather than amortized.

### 3. `_list_section_factors` scans every value in a section and expands each match

```python
def _list_section_factors(self, section):
    factors = set()
    if section in self._cfg:
        for _, value in self._cfg[section].items():
            exprs = re.findall(r"^([\w{}\.!,-]+)\:\s+", value, re.M)
            factors.update(*mapcat(_split_factor_expr_all, exprs))
    return factors
```

For every key/value pair in the section, it runs a regex over the whole value (`re.M`, so it scans all lines), collects every factor-prefixed line, and then `mapcat`s `_split_factor_expr_all` over them. So the per-section cost is (number of values) × (matches per value) × (cost of one `_expand_envstr` product). On a `testenv` section with many factor-conditional lines, this is where the combinatorial expansion is triggered repeatedly.

### 4. The main `ParseIni.__init__` loop calls `make_envconfig` per env, and the factor set is rebuilt per env

In `ParseIni.__init__` (src/tox/config/__init__.py):

```python
known_factors = self._list_section_factors("testenv")
known_factors.update({"py", "python"})

stated_envlist = reader.getstring("envlist", replace=False)
if stated_envlist:
    for env in config.envlist:
        known_factors.update(env.split("-"))

for name in all_envs:
    section = "{}{}".format(testenvprefix, name)
    factors = set(name.split("-"))
    if (
        section in self._cfg
        or factors <= known_factors
        or all(
            tox.PYTHON.PY_FACTORS_RE.match(factor) for factor in factors - known_factors
        )
    ):
        config.envconfigs[name] = self.make_envconfig(name, section, reader._subs, config)
```

Two scaling problems here:

- `all_envs` is the full expanded env list (produced by `_getenvdata`, which itself consumes the expanded envlist). The loop body runs once per env, and for each env it constructs a `set(name.split("-"))` and evaluates the membership/`PY_FACTORS_RE` predicate. That is O(envs × factors-per-env) just for the gate.
- For every env that passes the gate, `make_envconfig(name, section, reader._subs, config)` is called. That is the expensive per-env construction path, and it is invoked once per surviving env — so the combinatorial env count from step 1 is paid again in full here.

### 5. Substitution expansion is recursive and re-run per lookup

`Replacer.do_replace` (src/tox/config/__init__.py) is documented as:

> Recursively expand substitutions starting from the innermost expression

and its body loops:

```python
expanded = substitute_once(value)
while expanded != value:  # substitution found
    value = expanded
    expanded = substitute_once(value)
```

Each `substitute_once` runs `self.RE_ITEM_REF.sub(self._replace_match, x)`. Because `_replace` constructs a fresh `Replacer(self, crossonly=crossonly)` per value (`replaced = Replacer(self, crossonly=crossonly).do_replace(value)`), the recursive expansion is not memoized across values. When `make_envconfig` reads many substituted values per env, and there are many envs, the same substitution chains are re-walked repeatedly.

### 6. `SectionReader.getstring` re-applies factors and replacement on every read

From the reached line in `getstring`:

```python
x = self._apply_factors(x)
x = self._replace_if_needed(x, name, replace, crossonly)
```

Every `getstring`/`getlist`/`getpath` call in `ParseIni.__init__` and in `make_envconfig` goes through factor application and replacement. Since `make_envconfig` runs per env, and each env's config reads many keys, the factor-application and replacement work is multiplied by the env count.

### Summary of the compounding costs

| Stage | Cost driver |
|---|---|
| `_expand_envstr` | `itertools.product(*parts)` — output size = product of group sizes |
| `_split_factor_expr_all` | one full expansion per factor expression |
| `_list_section_factors` | regex scan of every value × expansion per match |
| `ParseIni.__init__` loop | one `make_envconfig` per expanded env, plus per-env set/`PY_FACTORS_RE` gate |
| `Replacer.do_replace` | recursive `while` loop, new `Replacer` per value, no cross-value memoization |
| `SectionReader.getstring` | `_apply_factors` + `_replace_if_needed` on every read |

The dominant term is the combinatorial expansion in `_expand_envstr`: it feeds `all_envs`, which drives the per-env `make_envconfig` loop, and it is also invoked inside `_list_section_factors` for every factor-conditional line. Complex factor combinations multiply the env count, and the per-env work (config construction, factor application, substitution) is then paid once per resulting env — so total validation cost grows with the product of factor-group sizes, not with the number of factor groups.

### Scope note

The evidence shows these specific call paths and their per-call costs. It does not include profiling data, so the relative weight of each stage (e.g., whether `make_envconfig` or `_list_section_factors` dominates in a given config) is not established here; the claim is that each of these stages scales with the expanded env count or the factor cross-product, and they are composed in sequence.

_6 piece(s) of evidence · 13.1s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q9

### Question

Why does tox's configuration system rely on ad-hoc validation through ConfigError exceptions rather than implementing a formal schema validation framework?

### Reference answer

Configuration validation is intentionally “executable” and distributed because the config loader is built on a thin INI parser plus runtime option registration, rather than on a declarative schema: ParseIni instantiates py.iniconfig.IniConfig to parse the INI file content and then drives configuration assembly by creating a SectionReader and immediately reading critical keys (for example minversion) before proceeding, which already implies staged, access driven validation instead of one up front pass. At the same time, the set of configurable fields is not a fixed compile time schema: plugins and core code register test environment attributes dynamically via Parser.add_testenv_attribute, where the “type” is just a string token like "bool", "path", "argvlist", or "line-list", so the effective shape of the configuration depends on which plugins are loaded and which attributes were registered at runtime. The enforcement of those types then happens inside the SectionReader getters, which combine lookup across fallback sections, substitution, and type coercion, and raise tox.exception.ConfigError when the concrete value cannot be coerced, for example getbool accepts only true or false (case insensitive) and otherwise raises a ConfigError with a targeted message. Crucially, there is no separate schema object to validate against because make_envconfig turns the registered attribute list into actual values by dispatching on the type token at runtime, calling get{type} for several primitive types and handling special compound types like "line-list", "space-separated-list", and "env-list" with bespoke logic, and it explicitly treats unknown type tokens as a programming error. This architecture makes a formal schema framework a poor fit: to validate “up front” you would have to re implement the same dynamic dispatch, factor aware section selection, substitution rules, and plugin driven option discovery that already live in the readers, and because ConfigError is the shared error carrier for configuration failures, the current design naturally concentrates correctness in the places that actually interpret values (the getters and the dispatch loop) rather than duplicating rules in a parallel schema layer.

### Our answer

## Why tox validates configuration through `ConfigError` rather than a formal schema

The evidence shows a validation model built around **per-option, per-value checks that raise `ConfigError` at the point of failure**, not a declarative schema. The reasons are visible in the shape of the code itself.

### 1. Validation is attached to individual option objects, not to a schema

`InstallcmdOption` in `src/tox/config/__init__.py` is a plain class carrying `name`, `type`, `default`, `help`, and a `postprocess` hook:

```python
class InstallcmdOption:
    name = "install_command"
    type = "argv"
    default = "python -m pip install {opts} {packages}"
    help = "install command for dependencies and package under test."

    def postprocess(self, testenv_config, value):
        if "{packages}" not in value:
            raise tox.exception.ConfigError(
                "'install_command' must contain '{packages}' substitution"
            )
        return value
```

The rule ("`install_command` must contain `{packages}`") lives *inside the option class* as an imperative check. There is no separate schema object describing constraints; the constraint is code. `tox_addoption` registers this object via `parser.add_testenv_attribute_obj(InstallcmdOption())`, so the option and its validation travel together. A formal schema framework would externalize these rules; here they are methods on the option.

### 2. Type coercion and validation are fused into accessor methods

`getbool` in `src/tox/config/__init__.py` both parses and validates:

```python
if not isinstance(s, bool):
    if s.lower() == "true":
        s = True
    elif s.lower() == "false":
        s = False
    else:
        raise tox.exception.ConfigError(
            "{}: boolean value {!r} needs to be 'True' or 'False'".format(name, s)
        )
```

The accepted domain (`true`/`false`, case-insensitive) is encoded as an `if/elif/else` chain that raises `ConfigError` on the fall-through. `test_getbool` in `tests/unit/config/test_config.py` pins this behavior directly, asserting `ConfigError` for `key5=yes` with the exact message `"key5: boolean value 'yes' needs to be 'True' or 'False'"`. The test validates the *ad-hoc branch*, not a schema declaration — which is consistent with the implementation being the source of truth.

### 3. `ConfigError` is a bare marker, not a structured validation result

`ConfigError` in `src/tox/exception.py` is minimal:

```python
class ConfigError(Error):
    """Error in tox configuration."""
```

It carries no field path, no constraint identifier, no machine-readable code — just a message. A formal schema framework typically produces structured errors (path + rule + expected type). Here the error is a human-readable string raised at the failure site, which is the signature of ad-hoc validation.

### 4. The same pattern recurs across substitution handling

`Replacer` in `src/tox/config/__init__.py` raises `ConfigError` from multiple distinct sites, each with a hand-written message:

- `_replace_match`: `"Malformed substitution; no substitution type provided"` (on `KeyError` for `sub_type`) and `"No support for the {} substitution type".format(sub_type)`
- `_replace_env`: `"env: requires an environment variable name"`
- `_substitute_from_other_section`: `"substitution key {!r} not found".format(key)`

Each rule is a local `if`/`raise` pair. There is no central registry of substitution rules; the grammar is expressed by the regex `RE_ITEM_REF` plus these scattered guards. This is the same ad-hoc style as the option-level checks.

### 5. What the evidence does *not* show

The evidence does not contain a schema definition, a validation framework, or any comment explaining a deliberate design decision to avoid one. The claim that tox "relies on ad-hoc validation rather than a formal schema" is supported by the *structure* of the code shown — per-option `postprocess` hooks, fused parse/validate accessors, and a message-only `ConfigError` — but the evidence does not include a rationale statement from the authors. So the answer to "why" is inferable from the code's shape (validation co-located with each option and each substitution rule, raising a single lightweight exception type), not from any documented intent in the retrieved material.

### Summary

The configuration system validates through `ConfigError` because validation is implemented as **imperative checks embedded in option classes (`InstallcmdOption.postprocess`), accessor methods (`getbool`), and substitution handlers (`Replacer._replace_match`, `_replace_env`, `_substitute_from_other_section`)**. Each check raises a message-only `ConfigError` at the point of failure. The evidence shows no schema object, no structured error type, and no central rule registry — the rules are the code. Whether this was a deliberate rejection of a schema framework is not stated in the evidence; only the resulting ad-hoc structure is observable.

_6 piece(s) of evidence · 12.3s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q10

### Question

How does tox's interpreter discovery system resolve Python factor specifications (like py310, pypy38) into actual executable paths across different operating systems?

### Reference answer

tox resolves a factor like py310 or pypy38 into a real executable in two tightly connected stages: first it interprets the environment name factor as a semantic request for an interpreter family plus version, normalizes that request into a canonical “basepython” spec (for example mapping py310 to a CPython name like python3.10, and pypy38 to a PyPy name like pypy3.8), and applies consistency checks so that an explicit basepython setting cannot silently contradict what the factor implies (so py310 paired with python3.9 is treated as a version conflict rather than an ambiguous preference); then it performs platform aware interpreter discovery to turn the canonical name into an actual path, using an internal cache so repeated environments do not rescan the system, and probing in an order that matches the operating system’s realities. On Unix like systems the default behavior is primarily PATH based discovery: tox searches for an executable whose name matches the canonical spec (such as python3.10 or pypy3.8), records the absolute path if found, and then inspects that executable to learn metadata that can be reused for subsequent checks. On Windows, where PATH is often incomplete, tox still tries PATH first but then falls back through additional mechanisms, including checking common installation layouts and finally querying the Python launcher (py.exe) with a version selector so a request like “3.10” can be resolved via the launcher’s registry backed interpreter table even when no python3.10.exe is on PATH; that layered approach is what makes factor based selection robust across Windows installs. The net causal chain is therefore: factor in env name implies a precise interpreter family and version, normalization turns that into a concrete basepython name, conflict checks ensure the request is unambiguous, and OS specific discovery turns the name into a real executable path that tox caches and uses to build the environment.

### Our answer

# How tox resolves Python factor specifications to executable paths

## 1. Factor → basepython name mapping

The translation from a factor like `py310` or `pypy38` into an interpreter *name* happens in `_construct_default_factors` (`src/tox/constants.py`). It builds a dict of factor → basepython-name pairs:

- **CPython version factors**: `"py{}{}".format(major, minor)` → `"python{}.{}".format(major, minor)` — so `py310` maps to `python3.10`, `py38` to `python3.8`.
- **PyPy version factors**: `"pypy{}{}".format(major, minor)` → `"pypy{}.{}".format(major, minor)` — so `pypy38` maps to `pypy3.8`.
- **Bare PyPy factors**: `{"pypy", "pypy2", "pypy3"}` map to themselves.
- **Other interpreters**: each name maps to itself.
- **Base entries**: `{"py": sys.executable, "py2": "python2", "py3": "python3"}`.

The resulting value is the `envconfig.basepython` string that the rest of the system consumes.

## 2. Name → executable resolution

`Interpreters.get_executable` (`src/tox/interpreters.py`, lines 21–33) is the entry point. It caches results in `self.name2executable` keyed by `envconfig.envname`; on a cache miss it calls `self.hook.tox_get_python_executable(envconfig=envconfig)` and stores the result. The hookspec (`src/tox/hookspecs.py`) documents that the first plugin/hook returning an executable path determines it, and that `envconfig` carries `.envname` and `.basepython`.

The default implementation of that hook is defined twice in `src/tox/interpreters.py`, selected by `if not tox.INFO.IS_WIN:`.

## 3. Non-Windows path

```python
@tox.hookimpl
def tox_get_python_executable(envconfig):
    if envconfig.basepython == "python{}.{}".format(*sys.version_info[0:2]):
        return sys.executable
    return py.path.local.sysfind(envconfig.basepython)
```

- If `basepython` matches the running interpreter's `pythonX.Y`, it returns `sys.executable` directly.
- Otherwise it delegates to `py.path.local.sysfind`, which searches `PATH` for the named executable.

## 4. Windows path

The Windows branch layers several strategies:

1. **Running-interpreter shortcut**: same `sys.executable` check as above.
2. **`PATH` search**: `py.path.local.sysfind(envconfig.basepython)`; if found, returned.
3. **Standard-name heuristic**: a regex `r"python(\d)(?:\.(\d))?"` matches names like `python3` or `python3.10`. If matched, the code constructs `r"c:\python{}\python.exe".format("".join(groups))` — e.g. `python310` → `c:\python310\python.exe`. If the regex does not match, it falls back to `win32map.get(envconfig.basepython, None)`.
4. **`win32map` exceptions**: `{"python": sys.executable, "jython": r"c:\jython2.5.1\jython.bat"}`.
5. **Candidate validation**: the constructed `actual` path is wrapped in `py.path.local` and returned only if `actual.check()` passes.
6. **PEP-514 / PEP-397 fallback**: if the name matched the `pythonX[.Y]` regex, `locate_via_py(*groups)` is called. It builds `ver = "-{}".format(".".join(parts))`, locates the `py` launcher via `distutils.spawn.find_executable("py")`, runs `(py_exe, ver, VERSION_QUERY_SCRIPT)` capturing stdout/stderr, parses the JSON output, and — provided `proc.returncode` is falsy — returns `result["executable"]`.

## 5. Downstream use

`Interpreters.get_info` calls `get_executable`, and if it returns falsy, returns `NoInterpreterInfo(name=envconfig.basepython)`. Otherwise it caches interpreter info in `self.executable2info` keyed by the executable, obtained via `run_and_get_interpreter_info(name, executable)`. `get_sitepackagesdir` then runs `SITE_PACKAGE_QUERY_SCRIPT` on the resolved executable via `exec_on_interpreter`, returning `res["dir"]` or `""` on `ExecFailed`.

## Summary of the pipeline

```
factor (py310 / pypy38)
  → _construct_default_factors  → basepython name ("python3.10" / "pypy3.8")
  → Interpreters.get_executable → hook tox_get_python_executable
       ├─ non-Windows: sys.executable match, else py.path.local.sysfind
       └─ Windows:     sys.executable match
                       → sysfind
                       → c:\pythonXY\python.exe heuristic (regex)
                       → win32map lookup
                       → locate_via_py (py launcher, PEP-514/397)
  → cached in name2executable[envname]
```

**Scope note:** The evidence covers the default hook implementation and the factor-construction logic. The bodies of `__init__`, `get_info`, `get_sitepackagesdir`, `run_and_get_interpreter_info`, `exec_on_interpreter`, `ExecFailed`, and `NoInterpreterInfo` were not read, so their internal details are not asserted here beyond what the class body shows. The `cpython_versions`, `pypy_versions`, and `other_interpreters` arguments to `_construct_default_factors` are not shown, so the exact version lists are not stated.

_5 piece(s) of evidence · 13.1s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_
