# getsentry/responses at `3e029949c8f3c1b3b2b48f9e437fedd7cf27746d`

## Q1

### Question

Where is the header merging logic implemented that causes content-type conflicts when both `content_type` parameter and `Content-Type` header are specified in Response creation?

### Reference answer

The header merging logic that causes content-type conflicts is implemented in the get_headers() method of the BaseResponse class (responses/__init__.py: line 338-344). This method creates an HTTPHeaderDict instance and follows a two-step process that creates the conflict. First, if self.content_type is not None, it sets headers['Content-Type'] = self.content_type to establish the Content-Type header from the content_type parameter passed to Response construction (responses/__init__.py: line 340-341). Second, it calls headers.extend(self.headers) to merge in any user-provided headers from the headers parameter (responses/__init__.py: line 342-343). The root cause of the conflict lies in HTTPHeaderDict's extend() method behavior, which concatenates duplicate header values with commas rather than overriding them, as indicated by the comment 'Duplicate headers are legal' (responses/__init__.py: line 339). This follows the HTTP specification (RFC 7230) where multiple header values can be concatenated. When both the content_type parameter and a Content-Type key in the headers dictionary are specified during Response creation, this results in malformed Content-Type headers such as 'application/json, application/json' for identical values or 'application/json, text/plain' for conflicting values. Notably, the codebase demonstrates awareness of this issue in the CallbackResponse.get_response() method (responses/__init__.py: line 469-480), where explicit logic checks if callback-provided headers contain Content-Type (handling both dict and list formats), and if so, removes the pre-existing Content-Type header using headers.pop() before extending with callback-provided headers to prevent duplicate content type values (responses/__init__.py: line 479-480, 483).

### Our answer

## Header merging logic and the content-type conflict

The merging happens in **`BaseResponse.get_headers`** in `responses/__init__.py`, and the conflict is resolved (for the callback path) in **`CallbackResponse.get_response`**.

### 1. The merge point: `BaseResponse.get_headers`

```python
def get_headers(self):
    headers = HTTPHeaderDict()  # Duplicate headers are legal
    if self.content_type is not None:
        headers["Content-Type"] = self.content_type
    if self.headers:
        headers.extend(self.headers)
    return headers
```

This is where the two sources meet:

- The `content_type` parameter is stored on the instance (`self.content_type`) and written into the header dict first.
- The `headers` argument (which may itself contain a `Content-Type` entry) is then merged in via `headers.extend(self.headers)`.

Because the dict is an `HTTPHeaderDict` and the comment notes "Duplicate headers are legal", `extend` does not necessarily overwrite the earlier `Content-Type` — it can append a second value. That is the mechanism by which specifying both `content_type=` and a `Content-Type` header in `headers=` produces a duplicate/conflicting content-type.

### 2. Where `content_type` is set on `Response`

In `Response.__init__`, `content_type` defaults to the sentinel `UNSET` and is resolved before being assigned:

```python
if json is not None:
    ...
    if content_type is UNSET:
        content_type = "application/json"

if content_type is UNSET:
    if isinstance(body, six.text_type) and _has_unicode(body):
        content_type = "text/plain; charset=utf-8"
    else:
        content_type = "text/plain"
...
self.content_type = content_type
```

So `self.content_type` is essentially always non-`None` for a `Response` (it falls back to `text/plain` or `text/plain; charset=utf-8`). That means the `if self.content_type is not None:` branch in `get_headers` always fires, and any `Content-Type` supplied through `headers=` is merged on top of it rather than replacing it.

### 3. The callback path's explicit de-duplication

`CallbackResponse.get_response` contains the only explicit handling of this conflict in the ingested code:

```python
# If the callback set a content-type remove the one
# set in add_callback() so that we don't have multiple
# content type values.
has_content_type = False
if isinstance(r_headers, dict) and "Content-Type" in r_headers:
    has_content_type = True
elif isinstance(r_headers, list):
    has_content_type = any(
        [h for h in r_headers if h and h[0].lower() == "content-type"]
    )
if has_content_type:
    headers.pop("Content-Type", None)

body = _handle_body(body)
headers.extend(r_headers)
```

Here `headers` comes from `self.get_headers()` (which already inserted the `content_type` value), and the callback's returned headers are `r_headers`. If the callback supplied a content-type, the pre-seeded one is popped before `headers.extend(r_headers)`, avoiding the duplicate.

### Scope of the evidence

- The merge itself is `BaseResponse.get_headers` (the `headers.extend(self.headers)` line).
- The explicit conflict-avoidance logic exists only in `CallbackResponse.get_response`; the ingested `Response.get_response` does **not** contain an equivalent pop-before-extend step — it calls `self.get_headers()` and proceeds to build the `HTTPResponse` without de-duplicating a `Content-Type` that arrived via the `headers=` argument.
- The evidence shows the `HTTPHeaderDict` is documented in-code as permitting duplicate headers ("Duplicate headers are legal"), which is consistent with a duplicate `Content-Type` surviving the merge, but the ingested bodies do not include the `HTTPHeaderDict` implementation itself, so the exact append-vs-overwrite behavior of `extend` is not shown here.

_5 piece(s) of evidence · 8.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q2

### Question

Why does the setuptools-based packaging configuration in this library create dependency resolution performance bottlenecks when installed alongside popular packages like boto3?

### Reference answer

The performance bottleneck stems from three distinct setuptools configuration issues in the responses library. First, the dependency specifications in setup.py: line 22-28 use lower-bound-only constraints like 'requests>=2.0' and 'urllib3>=1.25.10' without upper version limits, creating an unbounded solution space for the dependency resolver. Second, the library implements import fallback mechanisms in responses/__init__.py: line 26-37 that attempt to import urllib3 modules from multiple locations - first from requests.packages.urllib3 and then falling back to direct urllib3 imports. This dual-import strategy exists for backward compatibility: historically, requests bundled urllib3 as requests.packages.urllib3, but modern requests uses urllib3 as a separate dependency. The fallback ensures compatibility with both old and new requests versions. Notably, HTTPHeaderDict has different import paths: it attempts requests.packages.urllib3.connection first, then falls back to urllib3.response (responses/__init__.py: line 31-33). Third, the repository lacks dependency lockfiles (no Pipfile.lock, poetry.lock, or requirements.txt found), meaning there are no constraints to limit the resolver's search space. When pip encounters packages like boto3 that have specific urllib3 version requirements, the resolver must explore numerous version combinations across the unbounded constraint space. With multiple packages having overlapping but unbounded constraints, the resolver must try many version combinations, leading to increased backtracking behavior. The combination of loose constraints, import fallback mechanisms for backward compatibility, and absence of lockfiles creates conditions that can lead to dependency resolution performance degradation.

### Our answer

## Answer

The evidence does not support the premise that this library's packaging configuration creates dependency resolution bottlenecks when installed alongside boto3. Here is what the ingested `setup.py` actually shows, and where the premise fails to connect.

### What the packaging configuration declares

The `setup()` call in `setup.py` passes four dependency-related arguments:

- `install_requires=install_requires` (line 22 variable, passed in the `setup()` call)
- `extras_require=extras_require`
- `tests_require=tests_require`
- `setup_requires=setup_requires`

**`install_requires`** (evidence 2) is a five-element list:
```python
install_requires = [
    "cookies; python_version < '3.4'",
    "mock; python_version < '3.3'",
    "requests>=2.0",
    "urllib3>=1.25.10",
    "six",
]
```
The runtime dependency set is `requests`, `urllib3`, and `six`, plus two environment-marker-gated entries (`cookies`, `mock`) that apply only on Python < 3.4 / < 3.3 respectively.

**`setup_requires`** (evidence 3) is an empty list:
```python
setup_requires = []
```
It is appended to only conditionally — `if "test" in sys.argv: setup_requires.append("pytest")` (line 18). So for a normal install (no `test` in `sys.argv`), `setup_requires` contributes nothing.

**`tests_require`** (evidence 5) is a ten-element list of test-only tooling (`pytest`, `coverage`, `pytest-cov`, `pytest-localserver`, `flake8`, `types-mock`, `types-requests`, `types-six`, `mypy`), and **`extras_require`** (evidence 4) is simply `{"tests": tests_require}` — i.e., the test dependencies are exposed only under the `tests` extra.

### Why the boto3 bottleneck claim is not supported

1. **No boto3 reference exists in the evidence.** None of the five ingested bodies mentions `boto3`, `botocore`, or any AWS SDK package. The dependency lists contain `requests`, `urllib3`, `six`, `cookies`, `mock`, and test tooling only. The evidence shows no declared relationship between this library and boto3.

2. **The runtime dependency set is small and unpinned at the top.** `requests>=2.0`, `urllib3>=1.25.10`, and `six` are lower-bound-only constraints. A lower-bound-only constraint does not by itself force a resolver into backtracking; it widens the candidate set rather than narrowing it. The evidence contains no upper bounds on the runtime dependencies that would conflict with another package's pins.

3. **`setup_requires` is empty in the non-test path.** Since `setup_requires = []` (evidence 3) and the `pytest` append is gated on `"test" in sys.argv`, a normal `pip install` of this package does not trigger a build-time dependency fetch through `setup_requires`. The evidence therefore does not show a build-time resolution step that could interact with other packages.

4. **Test dependencies are isolated behind an extra.** `extras_require = {"tests": tests_require}` (evidence 4) means the ten test packages are pulled in only when the `tests` extra is requested. They are not part of a default install, so they cannot contribute to a default-install resolution cost.

### What the evidence does not establish

The evidence is limited to the five bodies listed (the `setup.py` module and its four dependency variables). It does not include:

- any `requirements.txt`, lockfile, or `pyproject.toml` that might carry additional constraints;
- the contents of `PyTest`, `finalize_options`, or `run_tests` (explicitly noted as not in the evidence);
- any transitive dependency metadata for `requests`, `urllib3`, or `six`;
- any boto3/botocore dependency metadata.

Because of this, the evidence cannot confirm a resolution bottleneck involving boto3, and it also cannot rule one out on the basis of transitive metadata it never saw. What it *does* show is that the declared runtime constraints in this `setup.py` are lower-bound-only and that `setup_requires` is empty outside the test path — neither of which is a mechanism the evidence ties to boto3.

**Conclusion:** On the ingested evidence, the stated premise is unsupported. The packaging configuration declares a small, lower-bound-only runtime dependency set (`requests>=2.0`, `urllib3>=1.25.10`, `six`), an empty `setup_requires` for normal installs, and test dependencies confined to the `tests` extra. No boto3 reference appears anywhere in the evidence, so no dependency-resolution interaction between this library and boto3 can be substantiated from it.

_5 piece(s) of evidence · 8.4s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q3

### Question

Why does the responses library implement different default behaviors for `assert_all_requests_are_fired` between the context manager and decorator usage patterns?

### Reference answer

The responses library implements different defaults for assert_all_requests_are_fired due to fundamental differences in how context managers and decorators manage instance lifecycle and isolation. When using the context manager pattern with RequestsMock(), each usage creates a new instance with the default constructor value of assert_all_requests_are_fired=True (responses/__init__.py: line 531). This behavior is confirmed by tests that explicitly verify the default is True (responses/responses/test_responses.py: line 1025-1027). However, when using the decorator pattern with @responses.activate, it utilizes a shared global instance called _default_mock that is initialized with assert_all_requests_are_fired=False (responses/__init__.py: line 843). The module-level activate function directly references this global mock instance (responses/__init__.py: line 875). This design decision exists because the decorator's global mock is shared across multiple test functions, and having assert_all_requests_are_fired=True would cause interference between tests since unused mocked requests from one test would trigger assertion failures in subsequent tests. Context managers, on the other hand, provide natural isolation boundaries through their __enter__ and __exit__ methods (responses/__init__.py: line 692-700), where each context manager usage creates a new instance and reset() is called in __exit__ to clear all matches, making it safe to enable the assertion checking by default. The assertion logic itself is implemented in the stop method (responses/__init__.py: line 808-822), which only fires when assert_all_requests_are_fired=True, allow_assert=True (which defaults to True but can be set to False in __exit__ when exceptions occur), and there are unmatched mocked requests remaining (call_count == 0).

### Our answer

## Why the two usage patterns differ

The difference is not in `assert_all_requests_are_fired` itself — it is in **which `RequestsMock` instance each pattern uses**, and what that instance's `assert_all_requests_are_fired` attribute is set to.

### The decorator path uses the module-level default mock, which disables the assertion

`responses/__init__.py` defines a module-level singleton:

```python
mock = _default_mock = RequestsMock(assert_all_requests_are_fired=False)
```

The `@responses.activate` decorator is built from `_wrapper_template`:

```python
_wrapper_template = """\
def wrapper%(wrapper_args)s:
    with responses:
        return func%(func_args)s
"""
```

The generated wrapper enters `with responses:` — i.e. it uses the module-level `_default_mock`, whose `assert_all_requests_are_fired` was explicitly constructed as `False`. So the decorator path runs with the assertion **off by default**.

### The context-manager path constructs a fresh `RequestsMock`, whose default is `True`

The README documents the context-manager form as `with responses.RequestsMock() as rsps:` — a newly constructed instance with no `assert_all_requests_are_fired` argument. The test `test_assert_all_requests_are_fired` confirms the constructor default:

```python
# check that assert_all_requests_are_fired default to True
with pytest.raises(AssertionError):
    with responses.RequestsMock() as m:
        m.add(responses.GET, "http://example.com", body=b"test")
```

So a bare `RequestsMock()` defaults to `True`, and the README states this explicitly: *"When used as a context manager, Responses will, by default, raise an assertion error if a url was registered but not accessed."*

### Where the flag is actually consumed

Both patterns funnel through `stop`, which is the only place the flag is read:

```python
def stop(self, allow_assert=True):
    self._patcher.stop()
    if not self.assert_all_requests_are_fired:
        return

    if not allow_assert:
        return

    not_called = [m for m in self._matches if m.call_count == 0]
    if not_called:
        raise AssertionError(...)
```

`__exit__` calls `stop` with `allow_assert` gated on whether the block raised:

```python
def __exit__(self, type, value, traceback):
    success = type is None
    self.stop(allow_assert=success)
    self.reset()
    return success
```

So the assertion fires only when (a) the instance's `assert_all_requests_are_fired` is truthy and (b) the `with` block exited without an exception. The test verifies the second condition:

```python
# check that assert_all_requests_are_fired doesn't swallow exceptions
with pytest.raises(ValueError):
    with responses.RequestsMock() as m:
        m.add(responses.GET, "http://example.com", body=b"test")
        raise ValueError()
```

### Summary of the mechanism

| Pattern | Instance used | `assert_all_requests_are_fired` |
|---|---|---|
| `@responses.activate` | module-level `_default_mock` | `False` (set at construction) |
| `with responses.RequestsMock() as rsps:` | freshly constructed instance | `True` (constructor default) |

The two behaviors are therefore a consequence of two different construction sites: the decorator reuses a singleton deliberately built with the flag disabled, while the context-manager form relies on the constructor's `True` default. The README frames the context-manager default as the documented behavior and notes it can be overridden via `RequestsMock(assert_all_requests_are_fired=False)`.

### Scope note

The evidence shows the flag's value at these two construction sites and its consumption in `stop`. It does not show the constructor signature or the rationale for choosing `False` for `_default_mock`; the reason the decorator path disables it is not stated in the ingested material.

_5 piece(s) of evidence · 8.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q4

### Question

How does the responses library handle type stub distribution in its package configuration to ensure mypy compatibility for matcher functions?

### Reference answer

The responses library handles type stub distribution through a dual configuration approach that creates mypy compatibility issues. The setup.py file defines package_data at setup.py: line 77 as {'responses': ['py.typed', '__init__.pyi']}, which explicitly includes the PEP 561 marker file (py.typed) that signals to type checkers that the package provides type information, and the main module type stub but omits matchers.pyi. The setup.py also includes include_package_data=True at setup.py: line 78, which enables MANIFEST.in to take effect for source distributions. Meanwhile, MANIFEST.in at responses/responses/MANIFEST.in: line 3 includes all .pyi files using the pattern **/*.pyi, but this only affects source distributions because wheel distributions completely ignore MANIFEST.in and rely solely on the package_data configuration in setup.py. This configuration mismatch is problematic because the main responses module imports critical matcher functions (json_params_matcher and urlencoded_params_matcher) from the matchers module at responses/__init__.py: line 17-18, and the main type stub file references these imports at responses/__init__.pyi: line 24. The matchers.pyi file provides essential type information for matcher functions like json_params_matcher and urlencoded_params_matcher that return callable matcher objects used for request matching. When users install the library from wheels (the default pip installation method), the matchers.pyi type stub is missing due to the incomplete package_data configuration, causing mypy to fail type checking in strict mode when these matcher functions are used. This creates an inconsistency where source installs work correctly with mypy due to MANIFEST.in inclusion (enabled by include_package_data=True), but wheel installs fail type checking because wheels ignore MANIFEST.in entirely.

### Our answer

## How `responses` distributes its type stubs

### 1. Stub files are declared as package data

In `setup.py`, the `setup()` call includes:

```python
package_data={"responses": ["py.typed", "__init__.pyi"]},
include_package_data=True,
```

So the distribution ships two stub-related artifacts inside the `responses` package: the `py.typed` marker (PEP 561) and the stub file `responses/__init__.pyi`. The `py.typed` marker is what tells mypy that the installed `responses` package carries inline/adjacent type information and should be type-checked against it rather than treated as untyped.

### 2. The stub file itself

`responses/__init__.pyi` is the stub module. Its imports pull in typing primitives (`Callable`, `Tuple`, `List`, `Any`, `Protocol`, etc.) and — relevant to matchers — it imports from the sibling matchers module:

```python
from .matchers import urlencoded_params_matcher, json_params_matcher
```

The evidence index shows a `responses/matchers.pyi` file exists (reached via the `matchers` name from `responses/__init__.pyi`), but its body was not read, so I can't state what it declares.

### 3. Matcher-related declarations in the stub

The stub declares the matcher-facing attributes on the mock object:

- `match: List[Any] = ...` — the list of registered matchers.
- `match_querystring: Any = ...` — the querystring matcher hook, typed as `Any`.
- `def matches(self, request: PreparedRequest) -> Tuple[bool, str]: ...` — the method that runs the matchers against a `PreparedRequest`, returning a `(matched, reason)` tuple.

These are the declarations mypy sees for the matcher machinery: `match` is a `List[Any]` (so individual matcher callables are not constrained by the stub), `match_querystring` is `Any`, and `matches` has a concrete signature taking `requests.adapters.PreparedRequest` and returning `Tuple[bool, str]`.

### 4. What the evidence does and does not establish

- **Established:** the package configuration ships `py.typed` and `__init__.pyi` via `package_data` with `include_package_data=True`; the stub declares `match`, `match_querystring`, and `matches`; the stub imports two matcher functions from `.matchers`.
- **Not established:** the contents of `responses/matchers.pyi` (its body was not read), so I cannot describe how the individual matcher functions (`urlencoded_params_matcher`, `json_params_matcher`, or any others) are typed. The evidence also does not show a `mypy` configuration section, a `setup.cfg`/`pyproject.toml` mypy block, or CI type-check steps, so any claim about how mypy is *run* against these stubs is outside what the evidence supports.

In short: distribution of the stubs is handled by listing `py.typed` and `__init__.pyi` in `package_data` (with `include_package_data=True`) in `setup.py`, and the matcher surface exposed to mypy is the `match: List[Any]`, `match_querystring: Any`, and `matches(...) -> Tuple[bool, str]` declarations in `responses/__init__.pyi`.

_5 piece(s) of evidence · 14.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q5

### Question

How does the matcher architecture in responses coordinate between BaseResponse URL matching, request-specific matchers, and the RequestsMock registry to enable flexible HTTP request interception?

### Reference answer

The matcher architecture coordinates through a three-layer composition pattern that enables flexible HTTP request interception. The BaseResponse class provides foundational URL and HTTP method matching capabilities through its _url_matches method (responses/__init__.py: line 310-327), which supports both literal string matching and regex pattern matching via Python's re.Pattern type. The _url_matches method handles Unicode URL normalization (responses/__init__.py: line 312-315) and supports two matching modes controlled by the match_querystring parameter: when True, it uses strict query parameter matching via _url_matches_strict, and when False, it matches only the URL path by extracting scheme, netloc, and path components (responses/__init__.py: line 317-321). For strict URL matching, _url_matches_strict (responses/__init__.py: line 288-298) performs exact query parameter comparison by parsing and sorting query string components. The BaseResponse constructor accepts a match parameter with default value [] (responses/__init__.py: line 262-267) that holds a list of specialized matcher functions. These specialized matchers, defined in matchers.py, validate specific request components and follow a consistent pattern of returning (valid, reason) tuples. Examples include json_params_matcher (responses/matchers.py: line 86-118) for JSON body validation, urlencoded_params_matcher (responses/matchers.py: line 62-83) for form data validation, and query_param_matcher (responses/matchers.py: line 141-168) for URL parameter validation. The coordination occurs in BaseResponse.matches() (responses/__init__.py: line 349-360), which returns a (bool, str) tuple indicating match success and failure reason. It first validates the HTTP method (responses/__init__.py: line 350-351), then validates the URL using _url_matches with the match_querystring setting (responses/__init__.py: line 353-354), and finally delegates to _req_attr_matches (responses/__init__.py: line 329-336) to execute all matchers in the match list sequentially, stopping at the first failure. The RequestsMock registry orchestrates this process through _find_match (responses/__init__.py: line 705-728), which iterates through all registered responses and calls matches() on each one (responses/__init__.py: line 717-718). When multiple responses match, _find_match removes and returns the first match (responses/__init__.py: line 724-725), collecting failure reasons from non-matching responses for debugging purposes. This composition pattern allows developers to combine URL patterns with content-specific validators by specifying multiple matchers in the match parameter, creating highly flexible and precise request matching rules for HTTP mocking scenarios.

### Our answer

# How the matcher architecture coordinates URL matching, request-specific matchers, and the RequestsMock registry

The architecture is a three-layer pipeline: `RequestsMock` owns an ordered registry of `BaseResponse` objects; each `BaseResponse` decides whether it matches a given request via `matches`; and `_on_request` drives the lookup, dispatching to the winning response or to a passthrough/error path.

## 1. The registry: `RequestsMock.add` and `_matches`

`RequestsMock.add` (evidence 4) is the single entry point for registering a mock. It has two branches:

- If the first positional argument is already a `BaseResponse` instance, it is appended directly: `self._matches.append(method)`.
- Otherwise it constructs a `Response(method=method, url=url, body=body, **kwargs)` and appends that.

In both cases the object lands in the same ordered list `self._matches`. This is what makes the registry uniform: `_find_match` and `_on_request` never need to distinguish a raw `BaseResponse` from a `Response` — they only call the `BaseResponse` interface. The `adding_headers` argument is folded into `kwargs` via `kwargs.setdefault("headers", adding_headers)` before construction, so header handling is a construction-time concern, not a matching concern.

## 2. Per-response matching: `BaseResponse.matches`

`BaseResponse.matches` (evidence 1, 2) is the per-response decision function. It returns a `(bool, str)` tuple — the boolean is the verdict, the string is a human-readable failure reason. It applies three checks in order, short-circuiting on the first failure:

1. **Method check** — `if request.method != self.method: return False, "Method does not match"`.
2. **URL check** — `if not self._url_matches(self.url, request.url, self.match_querystring): return False, "URL does not match"`.
3. **Request-specific matcher check** — `valid, reason = self._req_attr_matches(self.match, request)`; if not valid, return `False, reason`.

Only if all three pass does it return `True, ""`.

### 2a. URL matching: `_url_matches` and `_should_match_querystring`

`_url_matches` (evidence 1) branches on the type of `self.url`:

- **String URL**: if `match_querystring` is true, it normalizes via `parse_url(url).url` and calls `_url_matches_strict`, which compares `urlparse` tuples `[:3]` (scheme, netloc, path) and then compares sorted `parse_qsl` query lists. If `match_querystring` is false, it compares only `_get_url_and_path(url) == _get_url_and_path(other)` — i.e. scheme+netloc+path, ignoring the query string.
- **Compiled regex** (`isinstance(url, Pattern) and url.match(other)`): returns `True` on a regex match.
- Otherwise `False`.

The `match_querystring` flag itself is resolved at construction time by `_should_match_querystring` (evidence 1): an explicit argument wins; otherwise, if `self.url` is a `Pattern`, it defaults to `False` ("the old default from <= 0.9.0"); otherwise it defaults to `bool(urlparse(self.url).query)` — i.e. a string URL containing a query string matches the querystring by default. This is the mechanism that lets a single `BaseResponse` express both "match this exact URL including query" and "match this path regardless of query."

`__eq__` (evidence 1) deliberately unwraps regex patterns to their `.pattern` string before comparison, with an explicit comment that regex objects cannot be compared directly because the regex cache does not guarantee identity. This matters for registry operations that compare responses.

### 2b. Request-specific matchers: `_req_attr_matches`

`_req_attr_matches` (evidence 1, 6) is a static method that iterates the `self.match` list — a list of callables supplied at construction (`match=[]` default in `__init__`, evidence 1; typed as `List[Callable[..., Any]]` in the stub, evidence 7). For each matcher it calls `matcher(request)` and expects a `(valid, reason)` tuple. The first matcher returning `valid == False` short-circuits the loop and returns `(False, reason)`. If all matchers pass, it returns `(True, "")`.

This is the extension point: arbitrary per-request predicates (headers, body, params, etc.) are composed as a list, and the reason string from the failing matcher propagates up through `matches` into the registry's diagnostics.

## 3. The driver: `_on_request` and `_find_match`

`_on_request` (evidence 3) is the adapter-level hook. Before matching, it enriches the request object with attributes the matchers may need:

```python
request.params = self._parse_request_params(request.path_url)
request.req_kwargs = kwargs
```

It then calls `match, match_failed_reasons = self._find_match(request)`.

`_find_match` (evidence 5) iterates `self._matches` in order, calling `match.matches(request)` on each. It tracks the first match found (`found`, `found_match`) and collects failure reasons from non-matching entries into `match_failed_reasons`. If a *second* match is found, it returns `self._matches.pop(found)` — removing and returning the first match — along with the reasons. Otherwise it returns `found_match` and the reasons list.

Two consequences follow from this design:

- **Ordering matters**: the first registered match wins when multiple match.
- **Consumption**: when multiple matches exist, the first is popped from the registry, so it will not match again. This is the mechanism behind one-shot responses.

## 4. Dispatch after matching

Back in `_on_request` (evidence 3), the outcome branches:

- **No match (`match is None`)**: it checks `self.passthru_prefixes` — for each prefix `p`, if `p` is a `Pattern` it tests `p.match(request.url)`, else `request.url.startswith(p)`. If any prefix matches, it logs `request.allowed-passthru` and calls `_real_send(adapter, request, **kwargs)`. Otherwise it builds a `ConnectionError` message listing the request and, for each registered match, `m.method`, `m.url`, and the corresponding `match_failed_reasons[i]` — this is where the per-response reason strings surface to the user. It records the call via `self._calls.add(request, response)`, applies `resp_callback` if set, and raises.
- **Match with `match.passthrough` true**: logs `request.passthrough-response` and calls `_real_send`.
- **Match otherwise**: `adapter.build_response(request, match.get_response(request))`; on exception it increments `match.call_count`, records the call, applies the callback, and re-raises.

After a successful response, if `stream` is not set it forces `response.content` and `response.close()`, then applies `resp_callback`, increments `match.call_count`, records via `self._calls.add`, and returns.

## Summary of coordination

The three concerns are cleanly separated:

- **Registry** (`RequestsMock._matches`, populated by `add`): an ordered list of `BaseResponse` objects, agnostic to how each matches.
- **URL matching** (`BaseResponse._url_matches` + `_should_match_querystring`): string-vs-regex dispatch, with querystring strictness resolved at construction.
- **Request-specific matchers** (`BaseResponse.match` list + `_req_attr_matches`): composable callables returning `(valid, reason)`.

`BaseResponse.matches` composes the latter two into a single `(bool, reason)` verdict; `_find_match` composes those verdicts across the registry into a single winning response plus a reasons list; and `_on_request` turns that into either a mocked response, a passthrough, or a diagnostic `ConnectionError`. The `(bool, reason)` tuple convention is the connective tissue that lets failure reasons from URL matching and from individual matchers flow all the way up to the error message without any layer needing to know the internals of the others.

**Scope note**: the evidence covers `BaseResponse`, `matches`, `_req_attr_matches`, `_url_matches`, `_should_match_querystring`, `_url_matches_strict`, `__eq__`, `_on_request`, `_find_match`, and `add`. The bodies of `RequestsMock` itself, `start`/`unbound_on_send`, and `_parse_request_params` were reached but not read, so claims about their internals are limited to what the read bodies show (e.g. that `_on_request` calls `self._parse_request_params` and `self._calls.add`).

_7 piece(s) of evidence · 13.1s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q6

### Question

How does the URL matching algorithm in BaseResponse handle different URL components (scheme, host, path, query parameters) and support both string-based and regex-based matching patterns?

### Reference answer

The URL matching algorithm in BaseResponse operates through a coordinated multi-tier architecture centered around the matches() method (responses/__init__.py: line 349-360). The core logic resides in _url_matches() (responses/__init__.py: line 310-327), which distinguishes between string-based and regex-based URL patterns. For string URLs, the algorithm conditionally applies Unicode normalization via _clean_unicode() (responses/__init__.py: line 104-125) when the URL contains Unicode characters, which handles both punycode conversion for domain names and URL encoding for path components (responses/__init__.py: line 312-313). The matching process then depends on the match_querystring parameter, determined by _should_match_querystring() (responses/__init__.py: line 300-308), which follows a three-step logic: if explicitly specified, it uses that value; if the URL is a regex Pattern, it defaults to False; otherwise, it defaults to True if the URL contains query parameters, or False if it does not. When query string matching is disabled, URLs are normalized through _get_url_and_path() (responses/__init__.py: line 235-240), which extracts only the scheme, netloc, and path components using urlparse() and parse_url(), effectively ignoring query parameters and fragments. When strict query matching is enabled, _url_matches_strict() (responses/__init__.py: line 288-298) performs comprehensive comparison by first comparing the scheme, netloc, and path components (url_parsed[:3]), then parsing both URLs into components and comparing their sorted query parameter lists using parse_qsl() for deterministic ordering. For regex patterns, the algorithm bypasses all normalization steps and directly invokes Pattern.match() (responses/__init__.py: line 323-324) against the target URL. The main matches() method coordinates this URL matching with HTTP method validation and custom matcher validation through _req_attr_matches().

### Our answer

# URL Matching in `BaseResponse`

## Entry point: `matches()`

`BaseResponse.matches(request)` (responses/__init__.py) runs three checks in order and returns a `(bool, reason)` tuple:

1. `request.method != self.method` → `(False, "Method does not match")`
2. `not self._url_matches(self.url, request.url, self.match_querystring)` → `(False, "URL does not match")`
3. `self._req_attr_matches(self.match, request)` → returns the matcher's own `(valid, reason)`

URL matching is therefore delegated entirely to `_url_matches`, with the query-string policy carried in `self.match_querystring`.

## `_url_matches` — the dispatch

```python
def _url_matches(self, url, other, match_querystring=False):
    if _is_string(url):
        if _has_unicode(url):
            url = _clean_unicode(url)
            if not isinstance(other, six.text_type):
                other = other.encode("ascii").decode("utf8")

        if match_querystring:
            normalize_url = parse_url(url).url
            return self._url_matches_strict(normalize_url, other)
        else:
            return _get_url_and_path(url) == _get_url_and_path(other)

    elif isinstance(url, Pattern) and url.match(other):
        return True

    else:
        return False
```

The algorithm branches on the **type of the registered pattern** (`url`), not on the request:

- **String pattern** → two sub-modes selected by `match_querystring`.
- **Compiled regex** (`Pattern`) → `url.match(other)`; a truthy match returns `True`, otherwise the final `else` returns `False`.
- **Anything else** → `False`.

### String patterns, `match_querystring=False`

Comparison is `_get_url_and_path(url) == _get_url_and_path(other)`. Both sides are reduced to scheme+host+path, so the query string is ignored. (The body of `_get_url_and_path` was reached by name but not read; the call sites show it is applied symmetrically to both the pattern and the request URL.)

### String patterns, `match_querystring=True`

The pattern is first normalized via `parse_url(url).url`, then handed to `_url_matches_strict`.

### Unicode handling

If the pattern `_has_unicode(url)`, it is passed through `_clean_unicode(url)`, and if `other` is not already `six.text_type` it is re-encoded: `other.encode("ascii").decode("utf8")`. This normalization happens before either string sub-mode.

## `_url_matches_strict` — component-wise comparison

```python
def _url_matches_strict(self, url, other):
    url_parsed = urlparse(url)
    other_parsed = urlparse(other)

    if url_parsed[:3] != other_parsed[:3]:
        return False

    url_qsl = sorted(parse_qsl(url_parsed.query))
    other_qsl = sorted(parse_qsl(other_parsed.query))

    return url_qsl == other_qsl
```

Component handling:

- **Scheme, host, path** — `urlparse(...)[:3]` is the `(scheme, netloc, path)` triple; any difference returns `False` immediately.
- **Query parameters** — parsed with `parse_qsl` and **sorted** on both sides, then compared as lists. Sorting makes the comparison order-insensitive, so `?a=1&b=2` matches `?b=2&a=1`.
- **Fragment** — `urlparse` index 4 (fragment) is outside the `[:3]` slice and is not compared here.

## Regex patterns

For a `Pattern`, matching is `url.match(other)` — an anchored-at-start regex match against the full request URL string. There is no component decomposition and no query-string normalization in this branch; `match_querystring` is not consulted. The `__eq__` implementation confirms regex URLs are compared by their `.pattern` string, with the comment that `__eq__` is not implemented for regex objects.

## How `match_querystring` is defaulted

`__init__` sets `self.match_querystring = self._should_match_querystring(match_querystring)`. Per `_should_match_querystring`:

- If the caller passed an explicit value (anything other than `_unspecified`), that value is used.
- Otherwise, if `self.url` is a `Pattern`, it returns `False` (documented as "the old default from <= 0.9.0").
- Otherwise it returns `bool(urlparse(self.url).query)` — i.e. a string pattern containing a query string defaults to strict query matching.

`__init__` also applies `self.url = _ensure_url_default_path(url)` before this, so a string URL gets a default path.

## Related matcher: `query_string_matcher`

`responses/matchers.py` provides `query_string_matcher(query)`, a separate `match`-list matcher rather than part of `_url_matches`. Its `match(request)` parses `request.url` with `parse_url`, takes `data.query`, sorts both `parse_qsl(request_query)` and `parse_qsl(query)`, and sets `valid = not query if request_query is None else request_qsl == matcher_qsl`. On failure it builds a reason string via `_create_key_val_str(dict(...))` for both sides. This gives order-insensitive query comparison as an opt-in matcher, complementing the `match_querystring` path in `BaseResponse`.

## Summary of component coverage

| Component | String pattern, `match_querystring=False` | String pattern, `match_querystring=True` | Regex pattern |
|---|---|---|---|
| Scheme | compared (via `_get_url_and_path`) | compared (`urlparse[:3]`) | matched as part of full-string regex |
| Host/netloc | compared | compared (`urlparse[:3]`) | regex |
| Path | compared | compared (`urlparse[:3]`) | regex |
| Query | ignored | compared, order-insensitive (`parse_qsl` + `sorted`) | regex |
| Fragment | not compared in the strict path | not compared in the strict path | regex |

The evidence covers the matching logic itself; the internal bodies of `_get_url_and_path`, `_ensure_url_default_path`, `_clean_unicode`, and `_has_unicode` were reached by name but not read, so their exact normalization behavior is not established here.

_5 piece(s) of evidence · 10.1s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q7

### Question

Where is the package version identifier defined and accessible to users at runtime in the responses library?

### Reference answer

The package version identifier is defined in setup.py: line 62 as a hardcoded string (version='0.14.0'). There is no corresponding __version__ attribute in the responses/__init__.py module or anywhere else in the package, which means users cannot access the version using the common pattern responses.__version__. The version management script (scripts/bump-version.sh: line 19) also confirms that only setup.py is updated when versions are bumped. However, users can still programmatically access the installed version at runtime using standard Python package metadata mechanisms. Users can retrieve the version using pkg_resources.get_distribution('responses').version or importlib.metadata.version('responses'), both of which successfully return '0.14.0'. While the pkg_resources method is deprecated in favor of importlib.metadata, both approaches provide runtime access to the package version through the package's installed metadata rather than through module attributes.

### Our answer

## Package version identifier in `responses`

### Where it is defined

The version string is defined in **`setup.py`**, inside the `setup(...)` call:

```python
setup(
    name="responses",
    version="0.14.0",
    ...
)
```

The literal value is `"0.14.0"` (setup.py, `version=` keyword argument). This is the single definition of the version identifier shown in the evidence.

### Runtime accessibility

The evidence does **not** establish a runtime-accessible version identifier. Specifically:

- The only occurrence of the version literal in the ingested evidence is the `version="0.14.0"` argument to `setup()` in `setup.py`. That value is consumed by setuptools at build/install time and is not, by itself, exposed as an importable attribute.
- The two files that would conventionally carry a runtime `__version__` — `responses/__init__.py` and `responses/__init__.pyi` — were reached by name-following but their bodies are **not in the evidence**. I therefore cannot state whether either defines `__version__`, imports it, or omits it.
- `setup.py` declares `package_data={"responses": ["py.typed", "__init__.pyi"]}`, so `responses/__init__.pyi` is shipped as package data, but the evidence does not show its contents, so no claim can be made about a version attribute declared there.

### Summary

| Aspect | Finding | Source |
|---|---|---|
| Version literal | `"0.14.0"` | `setup.py`, `version=` in `setup()` |
| Distribution name | `"responses"` | `setup.py`, `name=` in `setup()` |
| Runtime attribute (e.g. `responses.__version__`) | Not determinable from the evidence | `responses/__init__.py` and `responses/__init__.pyi` bodies not ingested |

If the question requires the runtime access path, the evidence is insufficient: the definition is confirmed in `setup.py`, but whether users can read it at runtime (and via which symbol) depends on the unread contents of `responses/__init__.py` / `responses/__init__.pyi`.

_1 piece(s) of evidence · 9.2s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q8

### Question

How does the responses library implement the decorator pattern to preserve function signatures while enabling HTTP request interception through dynamic code generation?

### Reference answer

The responses library implements the decorator pattern through a sophisticated three-layer architecture that preserves function signatures while enabling HTTP request interception: (1) dynamic code generation layer using string templates, (2) signature preservation layer using introspection, and (3) HTTP interception layer using mock patching. The core mechanism utilizes dynamic code generation via the _wrapper_template string template (responses/__init__.py: line 152-156), which creates wrapper functions that maintain the exact signature of the original function. The get_wrapped function (responses/__init__.py: line 159-203) serves as the signature preservation engine, using inspect.signature for Python 3 and inspect.getargspec for Python 2 to extract function metadata. For Python 3, it removes return type annotations (responses/__init__.py: line 169) and strips parameter type annotations (responses/__init__.py: line 181) while preserving the signature structure. The function generates two distinct argument lists: wrapper_args preserves default values for the wrapper function signature, while func_args removes defaults for the actual function call (responses/__init__.py: line 186-194). For wrapped functions detected via the __wrapped__ attribute (responses/__init__.py: line 174), the implementation switches to *args, **kwargs parameters because decorators like unittest.mock.patch may alter the actual calling signature (responses/__init__.py: line 175-178). The dynamically generated wrapper code is executed via six.exec_() (responses/__init__.py: line 197-200), and update_wrapper is applied to preserve function metadata such as __name__ and __doc__ for introspection (responses/__init__.py: line 202). The activate method (responses/__init__.py: line 702-703) serves as the decorator entry point that calls get_wrapped to return the decorated function, providing an alternative to the context manager approach. The HTTP interception lifecycle is managed through context manager implementation (__enter__ and __exit__ methods at responses/__init__.py: line 692-700) that controls when HTTP adapter patching is active. The actual request interception occurs through mock.patch targeting requests.adapters.HTTPAdapter.send (responses/__init__.py: line 801-806), allowing the library to intercept HTTP requests while preserving the original function's introspection capabilities for testing frameworks like pytest. Type annotations (responses/__init__.pyi: line 184, 188-189) confirm that the decorator maintains type safety by preserving the original function signature through TypeVar _F bound to Callable.

### Our answer

# How `responses` Implements the Decorator Pattern with Signature Preservation

The `responses` library implements `@responses.activate` as a decorator that generates a wrapper function dynamically via `exec`, rather than using a hand-written `*args, **kwargs` wrapper. This lets the generated wrapper carry the same signature as the decorated function.

## The template

The generated code is built from a string template, `_wrapper_template` (`responses/__init__.py`):

```python
_wrapper_template = """\
def wrapper%(wrapper_args)s:
    with responses:
        return func%(func_args)s
"""
```

The wrapper body is fixed: it enters the `responses` context manager (which installs the HTTP interception) and delegates the call to the original `func`. The two substitution points — `wrapper_args` (the wrapper's parameter list) and `func_args` (the arguments forwarded to `func`) — are what vary per decorated function.

## `get_wrapped`: building the signature strings

`get_wrapped(func, responses)` (`responses/__init__.py`) computes those two strings and executes the template.

**Python 2 branch** uses `inspect.getargspec` / `inspect.formatargspec`:
- `wrapper_args = inspect.formatargspec(args, a, kw, defaults)` — the wrapper keeps the original defaults.
- `func_args = inspect.formatargspec(args, a, kw, None)` — the forwarded call drops defaults (they are already bound in the wrapper).

**Python 3 branch** uses `inspect.signature`:
1. `signature = inspect.signature(func)` then `signature.replace(return_annotation=inspect.Signature.empty)` — the return annotation is stripped from the wrapper signature.
2. If the function is already wrapped (`hasattr(func, "__wrapped__")`), the wrapper parameters are replaced with `*args, **kwargs` (`VAR_POSITIONAL` + `VAR_KEYWORD`). The comment explains why: the signature cannot be trusted to reflect the arguments the function will actually be called with, e.g. `unittest.mock.patch` uses required args that are not passed at invocation.
3. Otherwise, each parameter is copied with its annotation stripped: `param.replace(annotation=inspect.Parameter.empty)`.
4. `wrapper_args = str(signature)` — this is the wrapper's parameter list.
5. For the forwarded call, defaults are also stripped: `params_without_defaults = [param.replace(annotation=..., default=inspect.Parameter.empty) ...]`, then `func_args = str(signature)`.

## Dynamic code generation and execution

```python
evaldict = {"func": func, "responses": responses}
six.exec_(
    _wrapper_template % {"wrapper_args": wrapper_args, "func_args": func_args},
    evaldict,
)
wrapper = evaldict["wrapper"]
update_wrapper(wrapper, func)
return wrapper
```

The template is formatted with the two signature strings and executed in a fresh namespace (`evaldict`) that binds `func` and `responses`. The resulting `wrapper` is retrieved from that namespace, then `update_wrapper(wrapper, func)` copies `__name__`, `__doc__`, `__module__`, `__dict__`, etc. from the original. Because the generated `def wrapper(...)` literally has the same parameter list as `func`, `inspect.signature` on the wrapper matches the original.

## Tests confirming the behavior

- `test_activate_doesnt_change_signature` (`responses/test_responses.py`) defines `test_function(a, b=None)`, decorates it with `responses.activate`, and asserts `inspect.signature(test_function) == inspect.signature(decorated_test_function)` (falling back to `inspect.getargspec` when `inspect.signature` is unavailable). It also checks call results: `decorated_test_function(1, 2) == test_function(1, 2)` and `decorated_test_function(3) == test_function(3)`.
- `test_activate_doesnt_change_signature_with_return_type` adds `__annotations__` for `return` and `a` (using a `Mock` class, since annotations are syntax errors in py2) and asserts the signatures still match, plus the same call-result checks. This exercises the annotation-stripping logic in `get_wrapped`.
- `test_function_decorated = responses.activate(test_function)` shows the decorator applied at module level.

## Summary of the mechanism

1. `activate` (the decorator entry point) ultimately calls `get_wrapped`.
2. `get_wrapped` introspects `func` with `inspect` (py2: `getargspec`/`formatargspec`; py3: `signature`), strips annotations and (for the forwarded call) defaults, and produces two strings.
3. `_wrapper_template` is formatted with those strings and `exec`'d, producing a `wrapper` whose `def` line mirrors the original signature and whose body wraps the call in `with responses:`.
4. `update_wrapper` copies metadata, and the wrapper is returned.

This is why the decorator preserves the function signature while still installing request interception: the interception lives in the fixed `with responses:` body, and the signature fidelity comes from generating the `def` line from the original function's inspected parameters rather than hard-coding `*args, **kwargs`.

**Scope note:** The evidence covers `get_wrapped`, `_wrapper_template`, and the three tests. The body of `activate` itself was reached but not read, so the exact call path from `activate` to `get_wrapped` is not shown here; the `.pyi` stub and the `CHANGES` entry were also not read.

_5 piece(s) of evidence · 8.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q9

### Question

How does the responses library implement callback function signature validation and type checking for the add_callback method's callback parameter?

### Reference answer

The responses library implements callback function signature validation through a two-layer approach involving static type hints and runtime duck typing, with no introspective validation. The static typing layer is defined in the type stub file (responses/__init__.pyi: line 208-216) through the _AddCallback Protocol, which specifies that the callback parameter must be a callable accepting a PreparedRequest and returning either an Exception or a 3-tuple containing status code, headers mapping, and body. However, this typing information only serves mypy static analysis and provides no runtime enforcement. At runtime, the add_callback method (responses/__init__.py: line 669-683) simply stores the callback function without any signature inspection or validation. The CallbackResponse class constructor (responses/__init__.py: line 443-456) stores the callback directly at responses/__init__.py: line 447 without validation. The actual callback execution occurs in CallbackResponse.get_response (responses/__init__.py: line 458-492), where the callback is invoked with a PreparedRequest at responses/__init__.py: line 461, and the result is expected to be unpacked as a 3-tuple at responses/__init__.py: line 465. The validation is purely duck typing - if the callback returns an incorrect type or structure, errors only surface during the unpacking operation when tuple assignment fails, potentially causing ValueError or TypeError exceptions. This approach means that mypy can catch type mismatches during static analysis when strict typing is enabled (mypy.ini: line 12-16), but runtime behavior relies entirely on the callback conforming to the expected signature without any explicit validation checks.

### Our answer

## Callback signature validation and type checking for `add_callback`

### What the evidence covers

The evidence consists of five bodies, all from the stub file `responses/__init__.pyi`. It therefore documents the **static type surface** of the callback parameter, not any runtime validation logic. No runtime implementation (e.g. `responses/__init__.py` or the `RequestsMock` class body) appears in the evidence, so any claim about runtime checks would be unsupported.

### The `add_callback` signature

`add_callback` is typed through the `_AddCallback` protocol in `responses/__init__.pyi`:

```typescript
class _AddCallback(Protocol):
    def __call__(
        self,
        method: str,
        url: Union[Pattern[str], str],
        callback: Callable[[PreparedRequest], Union[Exception, Tuple[int, Mapping[str, str], _Body]]],
        match_querystring: bool = ...,
        content_type: Optional[str] = ...,
    ) -> None: ...
```

The `callback` parameter's declared type is:

```typescript
Callable[[PreparedRequest], Union[Exception, Tuple[int, Mapping[str, str], _Body]]]
```

This is the type-checking contract for `add_callback`:

- **Input:** a single positional argument of type `PreparedRequest` (from `requests`).
- **Return:** a union of either an `Exception` instance, or a 3-tuple `(int, Mapping[str, str], _Body)` — i.e. `(status_code, headers, body)`.

The same `callback` type is repeated verbatim in the `__call__` body (body 2), which is the protocol's call signature.

### Contrast with the `CallbackResponse` path

The `CallbackResponse` class and its `__init__` (bodies 4 and 5) declare a **looser** callback type:

```typescript
callback: Callable[[Any], Any] = ...
```

and in `__init__`:

```typescript
callback: Callable[[Any], Any],
```

So the stub file distinguishes two callback contracts:

| Location | Callback type |
|---|---|
| `_AddCallback.__call__` (used by `add_callback`) | `Callable[[PreparedRequest], Union[Exception, Tuple[int, Mapping[str, str], _Body]]]` |
| `CallbackResponse.__init__` / `CallbackResponse.callback` | `Callable[[Any], Any]` |

The `add_callback` path is the more precisely typed of the two: it pins both the argument (`PreparedRequest`) and the return union. The `CallbackResponse` path uses `Any` for both, so it imposes no argument or return constraint.

### What the evidence does not show

- **No runtime validation.** The evidence contains only `.pyi` stub declarations. There is no function body, no `isinstance`/`callable()` check, no `inspect.signature` usage, and no exception raised on a bad callback. The evidence shows type *declarations*, not enforcement.
- **No `_Body` definition.** `_Body` is referenced in the return union but its definition is not among the retrieved bodies, so the exact body type is not established here.
- **No `add_callback` implementation.** The `_AddCallback` protocol describes the callable's shape; the concrete method that satisfies it is not in the evidence.

### Summary

In the ingested stub file, `add_callback`'s `callback` parameter is type-checked statically as `Callable[[PreparedRequest], Union[Exception, Tuple[int, Mapping[str, str], _Body]]]` via the `_AddCallback` protocol (`responses/__init__.pyi`). The parallel `CallbackResponse` constructor types the same parameter as `Callable[[Any], Any]`. The evidence supports only these static declarations; it does not show any runtime signature validation or type checking for the callback parameter.

_5 piece(s) of evidence · 8.4s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q10

### Question

How does the responses library implement signature preservation in its decorator pattern to maintain compatibility with testing framework fixture injection systems?

### Reference answer

The responses library implements signature preservation through the get_wrapped function (responses/__init__.py: line 159-203), which uses Python introspection to maintain the original function signatures when creating decorator wrappers. For Python 2, it employs inspect.getargspec and inspect.formatargspec to extract and format function arguments, with an explicit comment noting that this preserves the argspec so testing tools such as pytest can continue to use their fixture injection (responses/__init__.py: line 164-165). For Python 3, it uses the more modern inspect.signature API, removes return type annotations (responses/__init__.py: line 169), and strips parameter type annotations while preserving the signature structure (responses/__init__.py: line 181). The function generates two distinct argument lists: wrapper_args preserves default values for the wrapper function signature, while func_args removes defaults for the actual function call (responses/__init__.py: line 186-194). The key innovation for testing framework compatibility lies in the detection of already-wrapped functions via hasattr(func, '__wrapped__') (responses/__init__.py: line 174). When this attribute is present, indicating the function has been modified by tools like unittest.mock.patch, the wrapper switches to using *args and **kwargs parameters instead of preserving the exact signature, because the signature cannot reliably indicate the arguments that will actually be passed (responses/__init__.py: line 175-178). For non-wrapped functions, the exact signature is preserved, ensuring compatibility with testing frameworks. This prevents signature conflicts that would break testing frameworks like pytest that depend on signature inspection for fixture injection. The implementation uses a dynamic wrapper template (_wrapper_template at responses/__init__.py: line 152-156) that is executed via six.exec_ to generate functions that preserve the original calling conventions (responses/__init__.py: line 197-200). The generated wrapper is then enhanced with update_wrapper to preserve function metadata such as __name__ and __doc__ for introspection (responses/__init__.py: line 202). This approach ensures that pytest's fixture injection mechanism can continue to work by maintaining the expected function signatures while providing the responses mocking functionality through the context manager pattern.

### Our answer

## Signature preservation in `responses.activate`

### Entry point

`RequestsMock.activate` is a thin delegation to the module-level helper:

```python
def activate(self, func):
    return get_wrapped(func, self)
```

So all signature-preservation logic lives in `get_wrapped` (`responses/__init__.py`).

### The core mechanism: source-level wrapper generation

`get_wrapped` does not use a plain `functools.wraps`-style closure. It **generates a wrapper function from source text** and `exec`s it, so the wrapper's own `def` line carries the same parameter list as the wrapped function:

```python
evaldict = {"func": func, "responses": responses}
six.exec_(
    _wrapper_template % {"wrapper_args": wrapper_args, "func_args": func_args},
    evaldict,
)
wrapper = evaldict["wrapper"]
update_wrapper(wrapper, func)
return wrapper
```

Two formatted strings are produced — `wrapper_args` (the signature the generated `def` exposes) and `func_args` (the signature used when the generated body calls through to `func`). The comment in the code states the purpose directly:

> "Preserve the argspec for the wrapped function so that testing tools such as pytest can continue to use their fixture injection."

### Python 2 branch

```python
args, a, kw, defaults = inspect.getargspec(func)
wrapper_args = inspect.formatargspec(args, a, kw, defaults)
func_args = inspect.formatargspec(args, a, kw, None)
```

The wrapper's `def` line is rendered with the original defaults; the call-through is rendered with defaults stripped (`None`), since the wrapper already supplies them.

### Python 3 branch

```python
signature = inspect.signature(func)
signature = signature.replace(return_annotation=inspect.Signature.empty)
```

The return annotation is dropped from the generated signature. The test `test_activate_doesnt_change_signature_with_return_type` sets `__annotations__["return"]` and `__annotations__["a"]` to `Mock` and asserts `inspect.signature(test_function) == inspect.signature(decorated_test_function)` — i.e. the *observable* signature is preserved even though the generated source omits the annotation (the annotation is restored afterwards by `update_wrapper`).

Parameter handling then splits on whether the function is already wrapped:

```python
if hasattr(func, "__wrapped__"):
    wrapper_params = [
        inspect.Parameter("args", inspect.Parameter.VAR_POSITIONAL),
        inspect.Parameter("kwargs", inspect.Parameter.VAR_KEYWORD),
    ]
else:
    wrapper_params = [
        param.replace(annotation=inspect.Parameter.empty)
        for param in signature.parameters.values()
    ]
signature = signature.replace(parameters=wrapper_params)
wrapper_args = str(signature)
```

The comment explains the `__wrapped__` case:

> "If the function is wrapped, switch to `*args, **kwargs` for the parameters as we can't rely on the signature to give us the arguments the function will be called with. For example `unittest.mock.patch` uses required args that are not actually passed to the function when invoked."

This is exactly the scenario in `test_activate_mock_interaction`, where `@patch("sys.stdout")` injects `mock_stdout`; the wrapper must accept it without the generated `def` declaring it.

Finally, defaults are stripped for the call-through:

```python
params_without_defaults = [
    param.replace(
        annotation=inspect.Parameter.empty, default=inspect.Parameter.empty
    )
    for param in signature.parameters.values()
]
signature = signature.replace(parameters=params_without_defaults)
func_args = str(signature)
```

### Why this preserves fixture injection

Because the generated wrapper's `def` line is built from the original parameter list (names, order, defaults), `inspect.signature(wrapper)` matches `inspect.signature(func)`. pytest's fixture-injection machinery inspects the test function's signature to decide which fixtures to supply; a wrapper that collapsed everything to `*args, **kwargs` would hide those parameters. The tests assert this equality directly:

- `test_activate_doesnt_change_signature` — `inspect.signature(test_function) == inspect.signature(decorated_test_function)` (with an `inspect.getargspec` fallback for pre-`signature` Pythons), plus behavioral checks `decorated_test_function(1, 2) == test_function(1, 2)` and `decorated_test_function(3) == test_function(3)`.
- `test_activate_doesnt_change_signature_for_method` — the same for a bound method `test_function(self, a, b=None)`.
- `test_activate_mock_interaction` — signature equality plus correct `Mock` return through both the undecorated and decorated paths.

### Scope note

The evidence covers `get_wrapped` and `activate` in `responses/__init__.py` and the four signature-related tests in `responses/test_responses.py`. The body of `_wrapper_template` itself is not in the evidence, so the exact generated source text is not shown here; the two formatted arguments (`wrapper_args`, `func_args`) and their construction are.

_6 piece(s) of evidence · 5.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_
