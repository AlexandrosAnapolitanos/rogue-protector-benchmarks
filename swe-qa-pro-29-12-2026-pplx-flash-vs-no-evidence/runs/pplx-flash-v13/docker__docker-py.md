# docker/docker-py at `b2a18d7209f827d83cc33acb80aa31bf404ffd4b`

## Q1

### Question

What are the core components and mechanisms of docker-py's API version compatibility system?

### Reference answer

Docker-py's API version compatibility system is built on five interconnected core components that ensure robust version management and backward compatibility. The system starts with Version Constants that establish the supported API range through DEFAULT_DOCKER_API_VERSION ('1.41') and MINIMUM_DOCKER_API_VERSION ('1.21') defined in docker/constants.py. These constants serve as the foundation for all version-related operations throughout the library. The Auto-Detection Mechanism is implemented through the _retrieve_server_version() method in the APIClient class, which automatically detects the Docker daemon's API version when version='auto' is specified during client initialization. This method makes a version() API call and extracts the ApiVersion field from the response, with comprehensive error handling for missing keys or connection failures. The Version Comparison Utilities provide robust semantic version comparison through three key functions in utils.py: compare_version() uses packaging.version.Version for accurate semantic versioning comparisons, while version_lt() and version_gte() offer convenient boolean comparison operations. These utilities handle complex version string parsing and ensure consistent comparison logic across the entire codebase. The Validation and Error Handling component centers around the InvalidVersion exception class defined in errors.py, which is raised when API versions below the minimum threshold are detected or when unsupported features are accessed on older API versions. The system performs validation at multiple points: during client initialization to ensure the negotiated version meets minimum requirements, and throughout individual API method calls to prevent access to version-incompatible features. Additionally, the system includes a Decorator-Based Enforcement mechanism through the minimum_version decorator in docker/utils/decorators.py, which provides a clean way to annotate API methods with their minimum required version, automatically raising InvalidVersion exceptions when called with incompatible client versions. This comprehensive system is extensively integrated throughout all API modules, with hundreds of version checks ensuring that users receive clear error messages when attempting to use features not supported by their Docker daemon version.

### Our answer

# docker-py's API Version Compatibility System

## Core components

**1. Version state on the client — `APIClient.__init__` (docker/api/client.py)**

The negotiated API version is stored as `self._version`. It is resolved in `__init__` after adapter mounting:

- If `version is None` or `version.lower() == 'auto'`, the client calls `self._retrieve_server_version()`.
- Otherwise `self._version = version` (the caller-supplied string).
- The result must be a `str`, else `DockerException('Version parameter must be a string or None...')`.
- A floor check rejects too-old versions: `if utils.version_lt(self._version, MINIMUM_DOCKER_API_VERSION): raise InvalidVersion('API versions below {} are no longer supported by this library.')`.

`_version` is also declared in `__attrs__` (`requests.Session.__attrs__ + ['_auth_configs', '_general_configs', '_version', 'base_url', 'timeout']`), and exposed via the `api_version` property.

**2. Auto-detection — `APIClient._retrieve_server_version` (docker/api/client.py)**

```python
try:
    return self.version(api_version=False)["ApiVersion"]
except KeyError:
    raise DockerException('Invalid response from docker daemon: key "ApiVersion" is missing.')
except Exception as e:
    raise DockerException(f'Error while fetching server API version: {e}')
```

It queries the daemon's `version` endpoint (with `api_version=False`, i.e. without pinning a version) and reads the `ApiVersion` field.

**3. Per-method gating — `minimum_version` decorator (docker/utils/decorators.py)**

```python
def minimum_version(version):
    def decorator(f):
        @functools.wraps(f)
        def wrapper(self, *args, **kwargs):
            if utils.version_lt(self._version, version):
                raise errors.InvalidVersion(
                    '{} is not available for version < {}'.format(f.__name__, version)
                )
            return f(self, *args, **kwargs)
        return wrapper
    return decorator
```

This is the coarse-grained mechanism: a method decorated with `@minimum_version('X.Y')` raises `errors.InvalidVersion` when the client's `self._version` is below `X.Y`, otherwise it delegates to the wrapped function.

**4. Per-parameter gating — `_check_api_features` (docker/api/service.py)**

This is the fine-grained mechanism, used for service/task creation where individual fields within a request body have different minimum versions. It takes `version` plus the request components (`task_template`, `update_config`, `endpoint_spec`, `rollback_config`) and raises `errors.InvalidVersion` for any field present in the payload that the target version does not support. It uses a local helper:

```python
def raise_version_error(param, min_version):
    raise errors.InvalidVersion(
        '{} is not supported in API version < {}'.format(param, min_version)
    )
```

The checks are grouped by feature area and each is guarded by `utils.version_lt(version, '<min>')`:

- **`update_config`**: `MaxFailureRatio` and `Monitor` require ≥ 1.25; `FailureAction == 'rollback'` requires ≥ 1.28; `Order` requires ≥ 1.29.
- **`rollback_config`**: the whole object requires ≥ 1.28; `Order` requires ≥ 1.29.
- **`endpoint_spec`**: `Ports[].PublishMode` requires ≥ 1.32.
- **`task_template`**: `ForceUpdate` requires ≥ 1.25; `Placement.Platforms` requires ≥ 1.30 and `Placement.Preferences` requires ≥ 1.27; within `ContainerSpec`, `TTY`/`Hostname`/`Hosts`/`Groups`/`DNSConfig`/`Healthcheck` require ≥ 1.25, `ReadOnly`/`StopSignal` require ≥ 1.28, `Configs`/`Privileges` require ≥ 1.30, `Isolation` requires ≥ 1.35, `Init` requires ≥ 1.38; within `Resources`, `GenericResources` requires ≥ 1.32.

## Mechanisms summary

The system combines four cooperating pieces:

1. **Version acquisition** — explicit string, or `'auto'` resolved by `_retrieve_server_version` hitting the daemon's `version` endpoint and reading `ApiVersion`.
2. **Version validation** — type check (must be `str`) and a lower bound against `MINIMUM_DOCKER_API_VERSION`, both in `__init__`.
3. **Coarse gating** — the `minimum_version` decorator compares `self._version` against a per-method minimum and raises `errors.InvalidVersion`.
4. **Fine gating** — `_check_api_features` inspects the actual request payload field-by-field and raises `errors.InvalidVersion` naming the offending parameter and its minimum version.

All comparisons route through `utils.version_lt` (docker/utils/utils.py), and all failures raise `errors.InvalidVersion` (docker/errors.py), a subclass of `DockerException`.

## Scope note

The evidence covers the client-side version state, auto-detection, the `minimum_version` decorator, and `_check_api_features`. The bodies of `utils.version_lt`, `errors.InvalidVersion`, and the `api_version` property were reached by name but not read, so their exact implementations are not asserted here. The evidence shows these four components; it does not establish that they are the only version-compatibility mechanisms in the library.

_5 piece(s) of evidence · 17.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q2

### Question

Where does error information flow from HTTP responses through the various API layers until it reaches the container model exception handling?

### Reference answer

Error information flows through a three-layer transformation process in the Docker SDK. At the HTTP layer, API methods in docker/api/client.py use the _raise_for_status method (lines 265-270) which catches requests.exceptions.HTTPError exceptions from failed HTTP requests and delegates to create_api_error_from_http_exception in docker/errors.py (lines 22-39). This transformation function extracts error details from the HTTP response JSON or content, determines the appropriate exception type based on status code and error message content, and raises APIError for general errors, NotFound for 404 responses, or ImageNotFound for image-specific 404 errors (lines 32-38). The APIError class (lines 42-88) inherits from both requests.exceptions.HTTPError and DockerException, preserving the original HTTP error context while adding Docker-specific error formatting and status code checking methods. At the container model layer in docker/models/containers.py, these API exceptions are handled contextually - ImageNotFound exceptions are caught specifically during container operations like run() to trigger image pulling, while ContainerError exceptions (docker/errors.py lines 133-148) are created for containers that exit with non-zero status codes, wrapping the container object, exit status, command, image, and stderr output into a comprehensive container-specific exception. This layered approach ensures that HTTP-level errors are properly transformed into meaningful, context-aware exceptions that preserve error details while adding Docker and container-specific metadata throughout the error handling chain.

### Our answer

# Error Information Flow: HTTP Response → Container Model Exception Handling

## 1. HTTP response enters the API client

The transport layer is `docker/api/client.py`. Two entry points consume a `requests` response object:

- **`_result(self, response, json=False, binary=False)`** — the synchronous path. It asserts `not (json and binary)`, then calls `self._raise_for_status(response)` before returning `response.json()`, `response.content`, or `response.text`.
- **`_stream_helper(self, response, decode=False)`** — the streaming path. For a chunked response (`response.raw._fp.chunked`), it yields raw chunks; when `decode=True` it wraps itself via `yield from json_stream(self._stream_helper(response, False))`. For a **non-chunked** response it falls through to `yield self._result(response, json=decode)` — the comment in the source states this is the case where "we probably encountered an error immediately."

So both paths converge on `_result`, and `_result` is the single place where status is checked.

## 2. Status check → typed API error

**`_raise_for_status(self, response)`** in `docker/api/client.py`:

```python
try:
    response.raise_for_status()
except requests.exceptions.HTTPError as e:
    raise create_api_error_from_http_exception(e) from e
```

`requests` raises its own `HTTPError` for 4xx/5xx; the client catches it and re-raises a Docker-specific error, chaining the original via `from e`.

## 3. HTTPError → APIError / NotFound / ImageNotFound

**`create_api_error_from_http_exception(e)`** in `docker/errors.py` extracts the error payload:

```python
response = e.response
try:
    explanation = response.json()['message']
except ValueError:
    explanation = (response.content or '').strip()
```

It then selects the exception class:

- default `cls = APIError`
- if `response.status_code == 404`: lowercases the explanation and checks for any fragment in `_image_not_found_explanation_fragments`; if matched → `ImageNotFound`, otherwise → `NotFound`.

Finally it raises: `raise cls(e, response=response, explanation=explanation) from e`.

## 4. The exception object carries the error data

**`APIError(requests.exceptions.HTTPError, DockerException)`** in `docker/errors.py` stores the payload in `__init__`:

```python
super().__init__(message)
self.response = response
self.explanation = explanation
```

`__str__` reconstructs a human-readable message from the stored response: for client errors it formats `'{status_code} Client Error for {url}: {reason}'`, for server errors `'{status_code} Server Error for {url}: {reason}'`, and appends `' ("{explanation}")'` when an explanation is present. Classification helpers are `is_client_error()` (400 ≤ status < 500), `is_server_error()` (500 ≤ status < 600), `is_error()` (either), and the `status_code` property (returns `self.response.status_code`, or `None` if no response).

## 5. Container model layer: `build` in `docker/models/images.py`

The model method `build` calls the low-level API and then interprets the stream:

```python
resp = self.client.api.build(**kwargs)
if isinstance(resp, str):
    return self.get(resp)
last_event = None
image_id = None
result_stream, internal_stream = itertools.tee(json_stream(resp))
for chunk in internal_stream:
    if 'error' in chunk:
        raise BuildError(chunk['error'], result_stream)
    if 'stream' in chunk:
        match = re.search(r'(^Successfully built |sha256:)([0-9a-f]+)$', chunk['stream'])
        if match:
            image_id = match.group(2)
    last_event = chunk
if image_id:
    return (self.get(image_id), result_stream)
raise BuildError(last_event or 'Unknown', result_stream)
```

Two distinct error channels reach this layer:

- **Transport/HTTP-level errors** — raised earlier by `_raise_for_status` → `create_api_error_from_http_exception` → `APIError`/`NotFound`/`ImageNotFound`. The `build` docstring documents these as `docker.errors.APIError` ("If the server returns any other error").
- **In-stream errors** — a decoded chunk containing the key `'error'` is converted to `BuildError(chunk['error'], result_stream)`. If the stream ends without an image id, `BuildError(last_event or 'Unknown', result_stream)` is raised. The docstring documents `docker.errors.BuildError` for "an error during the build."

## Summary of the chain

```
HTTP response
  └─ APIClient._result / _stream_helper (non-chunked fallback)
       └─ APIClient._raise_for_status
            └─ requests.exceptions.HTTPError
                 └─ create_api_error_from_http_exception  (docker/errors.py)
                      ├─ explanation = response.json()['message']  (or response.content)
                      └─ cls = APIError | NotFound | ImageNotFound
                           └─ APIError.__init__ stores response + explanation
                                └─ raised into the caller
                                     └─ ImageCollection.build (docker/models/images.py)
                                          ├─ HTTP-level: APIError propagates
                                          └─ stream-level: chunk['error'] → BuildError
```

## Scope caveats

- The evidence covers `_result`, `_raise_for_status`, `_stream_helper`, `create_api_error_from_http_exception`, `APIError`, and `ImageCollection.build`. Other model methods that consume `_result`/`_stream_helper` were not read, so the same flow is *shown* for `build`; whether every other model method routes identically is not established by this evidence.
- `json_stream` (in `docker/utils/json_stream.py`) was reached by name but its body was not read; its role in decoding the stream into the `chunk` dicts consumed by `build` is inferred from the call site, not from its implementation.
- `DockerException` and the `docker/errors.py` module body were reached but not read; `APIError`'s inheritance from `DockerException` is taken from the class declaration line shown in the evidence.

_6 piece(s) of evidence · 13.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q3

### Question

Why does the SSH transport adapter use a significantly smaller default connection pool size (9) compared to other transport adapters (25) in docker-py's client architecture?

### Reference answer

The SSH transport adapter uses 9 connection pools instead of 25 due to OpenSSH server protocol limitations. The Docker Python client implements protocol-aware connection pool sizing in the APIClient initialization logic (docker/api/client.py: line 136-141), where SSH URLs trigger the use of DEFAULT_NUM_POOLS_SSH (9) while other protocols use DEFAULT_NUM_POOLS (25). This difference stems from the OpenSSH server's default MaxSessions value of 10, as documented in the constants file (docker/constants.py: line 34-37). Since one session must be reserved for the underlying SSH connection itself, only 9 sessions remain available for HTTP requests over the SSH tunnel. Other transport adapters like Unix sockets, named pipes, and HTTPS connections don't face this session-level constraint and can utilize the full 25 connection pools for optimal performance. The SSHHTTPAdapter (docker/transport/sshconn.py: line 169-172) receives this reduced pool_connections parameter during instantiation, ensuring compliance with OpenSSH server limitations while maintaining functionality.

### Our answer

## Why SSH uses a smaller default pool size (9) than other adapters (25)

### The direct answer: OpenSSH's `MaxSessions` limit

The SSH transport adapter's default pool size is constrained by a hard limit imposed by the OpenSSH server, not by any property of docker-py's own architecture. The constant is defined in `docker/constants.py`:

```python
# The OpenSSH server default value for MaxSessions is 10 which means we can
# use up to 9, leaving the final session for the underlying SSH connection.
# For more details see: https://github.com/docker/docker-py/issues/2246
DEFAULT_NUM_POOLS_SSH = 9
```

The comment states the reasoning explicitly: the OpenSSH server's default `MaxSessions` value is 10. docker-py reserves one of those 10 sessions for the underlying SSH connection itself, leaving 9 available for the connection pool. Hence `DEFAULT_NUM_POOLS_SSH = 9`.

### Where the two defaults are selected

The selection between the SSH default and the general default happens in `APIClient.__init__` in `docker/api/client.py`, immediately after `base_url` is normalized via `utils.parse_host`:

```python
# SSH has a different default for num_pools to all other adapters
num_pools = num_pools or DEFAULT_NUM_POOLS_SSH if \
    base_url.startswith('ssh://') else DEFAULT_NUM_POOLS
```

This is the only branch point in the ingested evidence that distinguishes SSH from the other transports. The comment on the line — "SSH has a different default for num_pools to all other adapters" — confirms the intent is a deliberate per-transport override.

The resolved `num_pools` value is then passed as `pool_connections` to whichever adapter is constructed for the scheme. For SSH:

```python
elif base_url.startswith('ssh://'):
    try:
        self._custom_adapter = SSHHTTPAdapter(
            base_url, timeout, pool_connections=num_pools,
            max_pool_size=max_pool_size, shell_out=use_ssh_client
        )
    ...
```

For the other transports in the same `__init__` — `http+unix://` (`UnixHTTPAdapter`), `npipe://` (`NpipeHTTPAdapter`), and the TLS path (`SSLHTTPAdapter`) — the same `num_pools` variable is passed as `pool_connections`, but for those schemes it resolves to `DEFAULT_NUM_POOLS` (25) rather than `DEFAULT_NUM_POOLS_SSH` (9), because their `base_url` does not start with `ssh://`.

### Why the pool size is a real constraint for SSH specifically

The pool size matters for SSH in a way it does not for the other transports because each pooled connection corresponds to an SSH session on the remote sshd. `SSHConnectionPool` in `docker/transport/sshconn.py` subclasses `urllib3.connectionpool.HTTPConnectionPool` and creates `SSHConnection` objects via `_new_conn`:

```python
class SSHConnectionPool(urllib3.connectionpool.HTTPConnectionPool):
    scheme = 'ssh'

    def __init__(self, ssh_client=None, timeout=60, maxsize=10, host=None):
        super().__init__(
            'localhost', timeout=timeout, maxsize=maxsize
        )
        ...
    def _new_conn(self):
        return SSHConnection(self.ssh_transport, self.timeout, self.ssh_host)
```

Each `SSHConnection` is an SSH channel/session over the transport. If the pool were allowed to grow to 25, it would attempt to open more sessions than the OpenSSH server's default `MaxSessions` of 10 permits, and the excess would be rejected by the server. The 9 value keeps the pool within the server's default session budget.

### A secondary, related constraint: file descriptors

The same class overrides `_get_conn` with a comment explaining a separate SSH-specific problem with connection reuse:

```python
# When re-using connections, urllib3 calls fileno() on our
# SSH channel instance, quickly overloading our fd limit. To avoid this,
# we override _get_conn
def _get_conn(self, timeout):
    conn = None
    try:
        conn = self.pool.get(block=self.block, timeout=timeout)
    ...
    return conn or self._new_conn()
```

This is evidence that SSH connections in this adapter are resource-heavy at the OS level (each channel consumes a file descriptor, and `fileno()` on an SSH channel is problematic). It is consistent with — though not the stated reason for — keeping the SSH pool smaller than the general pool. The stated reason in the code is the `MaxSessions` limit.

### Scope of the claim

The evidence supports the following: the `DEFAULT_NUM_POOLS_SSH = 9` constant in `docker/constants.py` is documented as deriving from OpenSSH's default `MaxSessions` of 10, reserving one session for the underlying SSH connection; `APIClient.__init__` selects this constant only when `base_url.startswith('ssh://')` and otherwise uses `DEFAULT_NUM_POOLS`; and `SSHConnectionPool` maps each pooled connection to an SSH session. The evidence does not include the definition of `DEFAULT_NUM_POOLS` itself, so the value 25 for the non-SSH default is taken from the question rather than confirmed in the ingested bodies.

_6 piece(s) of evidence · 11.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q4

### Question

Why does the AuthConfig class serve as the central coordinator for multiple authentication sources in docker-py's registry authentication system?

### Reference answer

The AuthConfig class serves as the central coordinator for multiple authentication sources because it implements a centralized credential resolution strategy that supports Docker's multi-layered authentication ecosystem. The class manages three primary authentication sources with a clear priority hierarchy. First, it supports credential helpers through the cred_helpers property (docker/auth.py: lines 210-211), which are registry-specific external tools that can be configured per registry for specialized authentication needs. Second, it handles credential stores via the creds_store property (docker/auth.py: line 206-207), which integrate with OS-native secure storage systems like osxkeychain on macOS, wincred on Windows, and secretservice on Linux (docker/credentials/constants.py: lines 2-4). Third, it maintains backward compatibility with static authentication configurations stored in the auths property (docker/auth.py: line 202-203), which represent traditional username/password combinations from config files. The get_credential_store method (docker/auth.py: lines 289-293) implements the lookup logic where registry-specific helpers override the default credential store, and the get_all_credentials method (docker/auth.py: lines 295-313) demonstrates how all three sources are unified into a single credential view.

### Our answer

## Why `AuthConfig` is the central coordinator for multiple authentication sources

`AuthConfig` (docker/auth.py) is the single object that holds every authentication source in one place and exposes the resolution logic that merges them. The evidence shows it coordinating three distinct sources, with an explicit priority order.

### 1. It is the container for all three sources

`AuthConfig.__init__` initializes the object as a `dict` subclass and sets up the fields that back each source:

```python
class AuthConfig(dict):
    def __init__(self, dct, credstore_env=None):
        if 'auths' not in dct:
            dct['auths'] = {}
        self.update(dct)
        self._credstore_env = credstore_env
        self._stores = {}
```

The three sources are surfaced as properties — `auths`, `creds_store`, and `cred_helpers` — and `is_empty` is defined as the conjunction of all three being absent:

```python
return (
    not self.auths and not self.creds_store and not self.cred_helpers
)
```

So the class's own emptiness test is defined over exactly the set of sources it coordinates: inline `auths`, a default credential store (`credsStore`), and per-registry credential helpers (`credHelpers`).

### 2. `load_config` populates all three from one config file

`AuthConfig.load_config` is the ingestion point. It reads the Docker config file and routes each recognized section into the same `AuthConfig` instance:

```python
res = {}
if config_dict.get('auths'):
    log.debug("Found 'auths' section")
    res.update({
        'auths': cls.parse_auth(
            config_dict.pop('auths'), raise_on_error=True
        )
    })
if config_dict.get('credsStore'):
    log.debug("Found 'credsStore' section")
    res.update({'credsStore': config_dict.pop('credsStore')})
if config_dict.get('credHelpers'):
    log.debug("Found 'credHelpers' section")
    res.update({'credHelpers': config_dict.pop('credHelpers')})
if res:
    return cls(res, credstore_env)
```

This is the concrete mechanism by which one object comes to hold multiple authentication sources: `auths`, `credsStore`, and `credHelpers` are all merged into a single `AuthConfig`. The docstring also documents a lookup priority for *where* the config comes from (explicit `config_path` > `DOCKER_CONFIG` > `~/.docker/config.json` > `~/.dockercfg`), and the fallback path returns `cls(_load_legacy_config(config_file), credstore_env)` — again producing an `AuthConfig`.

### 3. `resolve_authconfig` is the merge/priority logic

`resolve_authconfig` is where the coordination actually happens at lookup time. It consults the credential store / helpers first, then falls back to the inline `auths` dict:

```python
if self.creds_store or self.cred_helpers:
    store_name = self.get_credential_store(registry)
    if store_name is not None:
        log.debug(f'Using credentials store "{store_name}"')
        cfg = self._resolve_authconfig_credstore(registry, store_name)
        if cfg is not None:
            return cfg
        log.debug('No entry in credstore - fetching from auth dict')

# Default to the public index server
registry = resolve_index_name(registry) if registry else INDEX_NAME
...
if registry in self.auths:
    log.debug(f"Found {repr(registry)}")
    return self.auths[registry]

for key, conf in self.auths.items():
    if resolve_index_name(key) == registry:
        log.debug(f"Found {repr(key)}")
        return conf

log.debug("No entry found")
return None
```

The docstring states the intent directly: it "Returns the authentication data from the given auth configuration for a specific registry," and it normalizes legacy full-URL entries to hostnames before matching. The ordering — credstore/helpers first, then `auths` — is the coordination policy.

`get_credential_store` decides *which* store applies to a given registry, and encodes the precedence between the two store-based sources:

```python
def get_credential_store(self, registry):
    if not registry or registry == INDEX_NAME:
        registry = INDEX_URL

    return self.cred_helpers.get(registry) or self.creds_store
```

A per-registry `credHelpers` entry wins over the default `credsStore`; if neither applies, it returns `None` and `resolve_authconfig` falls through to `auths`.

### 4. `get_all_credentials` merges all sources into one dict

For callers that need every credential at once (e.g. build, which "could use any (or all) of the registries"), `get_all_credentials` flattens all three sources into a single mapping:

```python
def get_all_credentials(self):
    auth_data = self.auths.copy()
    if self.creds_store:
        # Retrieve all credentials from the default store
        store = self._get_store_instance(self.creds_store)
        for k in store.list().keys():
            auth_data[k] = self._resolve_authconfig_credstore(
                k, self.creds_store
            )
            auth_data[convert_to_hostname(k)] = auth_data[k]

    # credHelpers entries take priority over all others
    for reg, store_name in self.cred_helpers.items():
        auth_data[reg] = self._resolve_authconfig_credstore(
            reg, store_name
        )
        auth_data[convert_to_hostname(reg)] = auth_data[reg]

    return auth_data
```

The inline comment "credHelpers entries take priority over all others" makes the priority explicit: `auths` is the base copy, the default store is layered on, and `credHelpers` is applied last so it overrides. Both raw keys and `convert_to_hostname(k)` forms are written, so lookups by either form resolve.

### 5. Downstream callers treat it as the single auth object

The coordination role is confirmed by how the rest of the codebase uses it:

- `get_config_header(client, registry)` checks `client._auth_configs.is_empty`, reloads via `load_config` if needed, then calls `resolve_authconfig(client._auth_configs, registry, ...)` and encodes the result with `encode_header`. The comment notes the returned dict must be "in the format used by auth.py username, password, serveraddress, email."
- `_set_auth_headers` in docker/api/build.py does the same: if `self._auth_configs` is missing or `is_empty`, it reloads with `auth.load_config(...)`, then calls `self._auth_configs.get_all_credentials()` and sends "the full auth configuration (if any exists), since the build could use any (or all) of the registries."

Both call sites hold a single `_auth_configs` object and delegate all source selection to it — they never touch `auths`, `credsStore`, or `credHelpers` directly.

### Summary

`AuthConfig` is the coordinator because it is the one object that (a) stores all three authentication sources (`auths`, `credsStore`, `credHelpers`) as its own state, (b) is populated from a single config file by `load_config`, (c) defines the resolution and precedence rules in `resolve_authconfig` / `get_credential_store` / `get_all_credentials`, and (d) is the object downstream callers (`get_config_header`, `_set_auth_headers`) pass around and query. The precedence the evidence shows is: per-registry `credHelpers` > default `credsStore` > inline `auths`, with `get_all_credentials` applying them in that order and `resolve_authconfig` trying the store path before falling back to `auths`.

**Scope note:** the claims above are bounded by the seven bodies read. The bodies for `parse_auth`, `add_auth`, `_resolve_authconfig_credstore`, `_get_store_instance`, and `_load_legacy_config` were reached but not read, so their internal behavior is not asserted here beyond what the read bodies reference.

_7 piece(s) of evidence · 9.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q5

### Question

Why does docker-py implement a multi-protocol transport adapter architecture instead of using direct HTTP requests to the Docker daemon?

### Reference answer

Docker-py implements a multi-protocol transport adapter architecture instead of direct HTTP requests because Docker daemons communicate through multiple fundamentally different protocols that cannot be handled by standard HTTP libraries. The architecture leverages the adapter pattern where APIClient inherits from requests.Session to provide a unified interface, while different transport adapters handle protocol-specific implementations. UnixHTTPAdapter creates Unix domain sockets using socket.AF_UNIX for local communication on Unix systems, which bypasses TCP entirely. SSHHTTPAdapter establishes SSH connections using paramiko or external SSH clients and communicates via the 'docker system dial-stdio' protocol for secure remote access. NpipeHTTPAdapter handles Windows named pipes for local communication on Windows platforms. SSLHTTPAdapter manages SSL/TLS connections with configurable certificate verification and SSL version control. The parse_host function in utils automatically determines the appropriate protocol based on URL schemes (http+unix://, ssh://, npipe://, tcp://) and the APIClient conditionally mounts the corresponding adapter. Each adapter implements custom connection pooling, socket management, and protocol-specific communication patterns that would be impossible with direct HTTP requests. This architecture ensures docker-py can transparently work across diverse deployment environments while maintaining a consistent API interface for developers.

### Our answer

## Why docker-py uses transport adapters instead of direct HTTP

The short answer: the Docker daemon does not always listen on a TCP socket, and `requests` (which `APIClient` subclasses — `class APIClient(...)` with `__attrs__ = requests.Session.__attrs__ + [...]`) only speaks HTTP over TCP by default. The adapter layer exists to make non-TCP transports (UNIX sockets, Windows named pipes, SSH) look like ordinary HTTP endpoints to the rest of the client.

### 1. The daemon's endpoint is not always an HTTP/TCP URL

`APIClient.__init__` documents `base_url` as:

> `base_url (str): URL to the Docker server. For example, ``unix:///var/run/docker.sock`` or ``tcp://127.0.0.1:1234``.`

So the client must accept `unix://`, `npipe://`, `ssh://`, and `tcp://`/`https://` forms. `requests` cannot natively open a UNIX socket or a Windows named pipe, so each scheme is translated into a custom `HTTPAdapter` that is mounted onto the session.

### 2. Scheme dispatch in `__init__` selects the adapter

The `__init__` body branches on the parsed `base_url`:

- `http+unix://` → constructs `UnixHTTPAdapter(base_url, timeout, pool_connections=num_pools, max_pool_size=max_pool_size)`, mounts it at `http+docker://`, unmounts `http://`/`https://`, and rewrites `self.base_url = 'http+docker://localhost'`.
- `npipe://` → raises `DockerException('The npipe:// protocol is only supported on Windows')` if not on Windows; otherwise constructs `NpipeHTTPAdapter(...)` (raising `DockerException('Install pypiwin32 package to enable npipe:// support')` on `NameError`), mounts at `http+docker://`, and sets `self.base_url = 'http+docker://localnpipe'`.
- `ssh://` → constructs `SSHHTTPAdapter(..., shell_out=use_ssh_client)` (raising `DockerException('Install paramiko package to enable ssh:// support')` on `NameError`), mounts at `http+docker://ssh`, unmounts `http://`/`https://`, and sets `self.base_url = 'http+docker://ssh'`.
- otherwise (TCP/TLS) → optionally configures `TLSConfig` or mounts `SSLHTTPAdapter` at `https://`, leaving `self.base_url = base_url`.

The comment `# SSH has a different default for num_pools to all other adapters` and the `num_pools = num_pools or DEFAULT_NUM_POOLS_SSH if base_url.startswith('ssh://') else DEFAULT_NUM_POOLS` line show the adapter choice also drives connection-pool sizing.

### 3. The adapters normalize each transport into a `requests`-compatible pool

Each adapter subclasses `BaseHTTPAdapter` and overrides `get_connection` to return a transport-specific pool, so the rest of the client can issue ordinary HTTP requests:

- `NpipeHTTPAdapter.__init__` stores `self.npipe_path = base_url.replace('npipe://', '')` and `get_connection` returns an `NpipeHTTPConnectionPool(self.npipe_path, self.timeout, maxsize=self.max_pool_size)`. It also overrides `request_url` to return `request.path_url` directly, with the comment explaining that `select_proxy` in `requests` errors when the URL has no hostname (as with a UNIX socket) and that proxies are irrelevant for UNIX sockets.
- `SSHHTTPAdapter.__init__` builds a `paramiko.SSHClient` (unless `shell_out=True`), reads `~/.ssh/config` for `proxycommand`, `hostname`, `port`, `user`, and `identityfile`, calls `load_system_host_keys()` and `set_missing_host_key_policy(paramiko.RejectPolicy())`, then `_connect()`. Its `get_connection` returns an `SSHConnectionPool(...)`, and it reconnects if `not self.ssh_client.get_transport()`.

### 4. Optional dependencies are isolated behind the adapter package

`docker/transport/__init__.py` imports `UnixHTTPAdapter` and `SSLHTTPAdapter` unconditionally, but wraps `NpipeHTTPAdapter`/`NpipeSocket` and `SSHHTTPAdapter` in `try/except ImportError: pass`. This is why `__init__` can catch `NameError` and raise the "Install pypiwin32 package" / "Install paramiko package" messages — the platform-specific transports are optional and only loaded when their dependencies exist.

### 5. Version detection depends on the adapter being mounted first

The comment `# version detection needs to be after unix adapter mounting` precedes the `version is None or ... == 'auto'` branch that calls `self._retrieve_server_version()`. Because the custom adapter must already be mounted for the version request to reach the daemon over the chosen transport, adapter setup is ordered before version negotiation.

### Scope caveat

The evidence shows the mechanism (scheme → adapter → transport-specific pool) and the stated rationale in code comments (proxy handling for hostless URLs, optional dependency isolation, per-transport pool sizing). It does not contain an explicit design-rationale document, so the "why" above is inferred from the dispatch logic, the adapter implementations, and the inline comments rather than from a stated architectural decision record.

_5 piece(s) of evidence · 10.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q6

### Question

Where is the Docker connection transport adapter selection logic implemented for different URL schemes like unix://, npipe://, and ssh://?

### Reference answer

The Docker connection transport adapter selection logic is implemented in the APIClient.__init__ method in docker/api/client.py at lines 143-190. The selection process works by examining the scheme of the base_url parameter after it has been processed by utils.parse_host(). The logic uses a series of conditional checks with base_url.startswith() to determine which adapter to instantiate: UnixHTTPAdapter is selected for 'http+unix://' URLs (lines 143-152), which handles Unix domain socket connections through a custom socket implementation. NpipeHTTPAdapter is chosen for 'npipe://' URLs on Windows platforms (lines 153-168), enabling communication through named pipes with Windows-specific error handling. SSHHTTPAdapter is used for 'ssh://' URLs (lines 169-181), supporting both paramiko-based SSH connections and shell-out SSH client usage. For standard HTTP/HTTPS connections, SSLHTTPAdapter is employed as the fallback option (lines 182-190) with configurable TLS support. Each adapter is mounted to the requests Session using the mount() method with a 'http+docker://' prefix, allowing the requests library to route API calls through the appropriate transport mechanism. The transport adapters themselves are defined in the docker/transport module, with each implementing specialized connection pooling, socket handling, and protocol-specific communication logic while extending BaseHTTPAdapter.

### Our answer

# Docker Connection Transport Adapter Selection

The adapter selection logic is implemented in **`APIClient.__init__`** in `docker/api/client.py`, driven by the normalized URL returned from `utils.parse_host`.

## 1. URL normalization — `parse_host` (`docker/utils/utils.py`)

Before any adapter is chosen, `APIClient.__init__` calls:

```python
base_url = utils.parse_host(
    base_url, IS_WINDOWS_PLATFORM, tls=bool(tls)
)
```

`parse_host` rewrites the incoming scheme into the internal form the `requests` adapters expect:

- `http` / `https` → `tcp` (with `tls` set from the scheme), then `tcp` → `http` or `https` depending on `tls`.
- `http+unix` → `unix`, and `unix` → `http+unix`.
- `npipe` and `ssh` are passed through as-is.
- Any proto not in `('tcp', 'unix', 'npipe', 'ssh')` raises `DockerException("Invalid bind address protocol: ...")`.
- For `http+unix` and `npipe`, the return value is `f"{proto}://{path}".rstrip('/')`; otherwise it is built via `urlunparse(URLComponents(...))`.

So by the time `__init__` inspects `base_url`, the relevant prefixes are `http+unix://`, `npipe://`, and `ssh://`.

## 2. Adapter selection — `APIClient.__init__` (`docker/api/client.py`)

The `num_pools` default is chosen first, with SSH getting a distinct default:

```python
num_pools = num_pools or DEFAULT_NUM_POOLS_SSH if \
    base_url.startswith('ssh://') else DEFAULT_NUM_POOLS
```

Then a chain of `startswith` checks selects the adapter:

**`http+unix://`** → `UnixHTTPAdapter(base_url, timeout, pool_connections=num_pools, max_pool_size=max_pool_size)`; mounts it at `http+docker://`, unmounts `http://` and `https://`, and sets `self.base_url = 'http+docker://localhost'`.

**`npipe://`** → raises `DockerException('The npipe:// protocol is only supported on Windows')` if `not IS_WINDOWS_PLATFORM`; otherwise constructs `NpipeHTTPAdapter(...)`, catching `NameError` to raise `DockerException('Install pypiwin32 package to enable npipe:// support')`. Mounts at `http+docker://` and sets `self.base_url = 'http+docker://localnpipe'`.

**`ssh://`** → constructs `SSHHTTPAdapter(base_url, timeout, pool_connections=num_pools, max_pool_size=max_pool_size, shell_out=use_ssh_client)`, catching `NameError` to raise `DockerException('Install paramiko package to enable ssh:// support')`. Mounts at `http+docker://ssh`, unmounts `http://`/`https://`, and sets `self.base_url = 'http+docker://ssh'`.

**else (TCP/HTTP)** → if `tls` is a `TLSConfig`, calls `tls.configure_client(self)`; elif `tls` is truthy, constructs `SSLHTTPAdapter(pool_connections=num_pools)` and mounts it at `https://`. `self.base_url` is left as the parsed URL.

In each custom-adapter branch the instance is stored on `self._custom_adapter`.

## 3. Fallback dispatch — `get_adapter` (`docker/api/client.py`)

```python
def get_adapter(self, url):
    try:
        return super().get_adapter(url)
    except requests.exceptions.InvalidSchema as e:
        if self._custom_adapter:
            return self._custom_adapter
        else:
            raise e
```

This is the runtime hook that routes requests whose scheme (`http+docker://...`) `requests` cannot resolve to the mounted custom adapter.

## 4. Adapter implementations

- **`NpipeHTTPAdapter`** (`docker/transport/npipeconn.py`) — `__init__` stores `self.npipe_path = base_url.replace('npipe://', '')`; `get_connection` lazily creates and caches an `NpipeHTTPConnectionPool` in a `RecentlyUsedContainer`; `request_url` returns `request.path_url` directly.
- **`SSHHTTPAdapter`** (`docker/transport/sshconn.py`) — referenced by `__init__`; its body was not read here, so its internals are not asserted.
- **`UnixHTTPAdapter`** and **`SSLHTTPAdapter`** are referenced by `__init__`; their bodies were not read here.

## 5. Downstream scheme-dependent handling — `_get_raw_response_socket`

The chosen transport also affects socket extraction, which branches on the rewritten `self.base_url`:

```python
if self.base_url == "http+docker://localnpipe":
    sock = response.raw._fp.fp.raw.sock
elif self.base_url.startswith('http+docker://ssh'):
    sock = response.raw._fp.fp.channel
else:
    sock = response.raw._fp.fp.raw
    if self.base_url.startswith("https://"):
        sock = sock._sock
```

## Summary

Adapter selection for `unix://` (normalized to `http+unix://`), `npipe://`, and `ssh://` is implemented as a `startswith` chain inside `APIClient.__init__` in `docker/api/client.py`, operating on the scheme-normalized URL produced by `utils.parse_host` in `docker/utils/utils.py`. `APIClient.get_adapter` provides the fallback that returns `self._custom_adapter` when `requests` raises `InvalidSchema` for the `http+docker://` scheme.

_6 piece(s) of evidence · 8.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q7

### Question

Why does docker-py implement a dual-layer API architecture with both low-level APIClient and high-level DockerClient instead of providing a single unified interface?

### Reference answer

Docker-py implements a dual-layer API architecture to serve fundamentally different use cases and developer preferences. The low-level APIClient provides direct HTTP API access with minimal abstraction, inheriting from requests.Session and using mixins for organizing API endpoints into logical groups like ContainerApiMixin and ImageApiMixin. This design maps one-to-one with REST API endpoints and gives advanced users fine-grained control and flexibility, though complex operations like running a container require multiple API calls. The DockerClient provides a high-level interface to manages containers and images. The DockerClient wraps an APIClient instance and exposes resource collections like containers, images, and networks as properties, while delegating certain methods directly to the underlying APIClient. This architectural separation allows the library to maintain backwards compatibility while offering both power and simplicity, with helpful error messages guiding users to the appropriate API level when they attempt to access methods from the wrong layer.

### Our answer

## Why docker-py has both `APIClient` and `DockerClient`

The evidence shows the two classes are not competing interfaces but a deliberate layering: `DockerClient` is built *on top of* `APIClient`, and the split exists to serve two different usage profiles — direct REST-endpoint access versus ergonomic object-oriented operations.

### 1. `DockerClient` is literally constructed from an `APIClient`

In `docker/client.py`, `DockerClient.__init__` does:

```python
def __init__(self, *args, **kwargs):
    self.api = APIClient(*args, **kwargs)
```

So the high-level client holds a low-level client as `self.api`. This is composition, not duplication — the high-level layer delegates downward rather than reimplementing transport. The top-level methods confirm the delegation pattern, e.g. `events` in `docker/client.py`:

```python
def events(self, *args, **kwargs):
    return self.api.events(*args, **kwargs)
```

The same delegation shape appears for `df`, `info`, `login`, `ping`, `version`, and `close`, each of which also copies the docstring from the corresponding `APIClient` method (`events.__doc__ = APIClient.events.__doc__`, etc.). The high-level layer is therefore a thin, documented facade over the low-level one.

### 2. The two layers map to different granularities of the Docker Engine API

`docs/api.rst` states the design intent explicitly:

> "The main object-orientated API is built on top of `APIClient`. Each method on `APIClient` maps one-to-one with a REST API endpoint, and returns the response that the API responds with."

and:

> "It's possible to use `APIClient` directly. Some basic things (e.g. running a container) consist of several API calls and are complex to do with the low-level API, but it's useful if you need extra flexibility and power."

This is the core rationale the evidence supports:

- **`APIClient`** (`docker/api/client.py`) is documented as "A low-level client for the Docker Engine API." Its methods correspond one-to-one with REST endpoints and return raw responses. It also carries the transport machinery — `_post`, `_get`, `_put`, `_delete`, `_url`, `_stream_helper`, `_multiplexed_buffer_helper`, `_read_from_socket`, adapter mounting for `http+unix://`, `npipe://`, `ssh://`, TLS/`SSLHTTPAdapter`, version negotiation via `_retrieve_server_version`, and `api_version`/`reload_config`. This is the layer where "extra flexibility and power" lives.
- **`DockerClient`** exposes high-level, object-oriented entry points — properties such as `containers`, `images`, `networks`, `nodes`, `plugins`, `secrets`, `services`, `swarm`, `volumes`, `configs`, plus `from_env`. These are the operations that, per the docs, "consist of several API calls" and would be "complex to do with the low-level API."

So the split separates *endpoint-level fidelity* (needed for flexibility, streaming, and raw responses) from *task-level convenience* (needed for common workflows like running a container).

### 3. The separation is enforced, not incidental

`tests/unit/client_test.py::test_call_api_client_method` shows the boundary is intentional and guarded:

```python
client = docker.from_env(version=DEFAULT_DOCKER_API_VERSION)
with pytest.raises(AttributeError) as cm:
    client.create_container()
s = cm.exconly()
assert "'DockerClient' object has no attribute 'create_container'" in s
assert "this method is now on the object APIClient" in s
```

Calling a low-level method (`create_container`) on `DockerClient` raises `AttributeError` whose message redirects the user to `APIClient`. The test also checks that an unknown attribute (`abcdef`) raises `AttributeError` *without* that redirect message — i.e. the redirect is specific to methods that were moved to the low-level client, not a blanket behavior. This is consistent with `DockerClient.__getattr__` existing to produce that targeted guidance.

### Summary of the supported rationale

The evidence supports these reasons for the dual-layer design:

1. **Different abstraction levels for different needs** — `APIClient` is a 1:1 REST-endpoint client returning raw responses; `DockerClient` is an object-oriented API for multi-call operations (`docs/api.rst`).
2. **Composition, not duplication** — `DockerClient` wraps an `APIClient` instance (`self.api`) and delegates to it, so the low-level transport and endpoint logic is written once.
3. **Explicit, enforced boundary** — low-level methods are deliberately not exposed on `DockerClient`, and the error message points users to `APIClient` (`tests/unit/client_test.py`).

### Scope caveat

The evidence establishes *that* the layering exists, *how* it is wired (composition + delegation), and *what the docs and tests say about its purpose*. It does not contain a design-rationale document or commit history stating the maintainers' original motivation beyond the `docs/api.rst` prose quoted above; any claim about intent beyond that prose would be inference, not evidence.

_5 piece(s) of evidence · 9.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q8

### Question

Where is the high-level container management interface implemented that provides user-friendly methods like run(), list(), and get() for Docker containers?

### Reference answer

The high-level container management interface for Docker containers is implemented in the DockerClient class, where the containers property (docker/client.py: line 114-119) returns a ContainerCollection instance. For managing multiple containers, the ContainerCollection class (docker/models/containers.py: line 515-976) serves as the primary interface, implementing the key user-friendly methods: run() for running containers similar to docker run command (docker/models/containers.py: line 518-860), list() for listing containers similar to docker ps (docker/models/containers.py: line 906-972), get() for retrieving containers by name or ID (docker/models/containers.py: line 887-904), and create() for creating containers without starting them. Individual containers are represented by the Container class (docker/models/containers.py: line 17-513), which provides methods for managing specific container instances like start(), stop(), logs(), and many others.

### Our answer

## Answer

The high-level container management interface is `ContainerCollection`, defined in `docker/models/containers.py`. It is the class that exposes the user-friendly `run()`, `list()`, `get()`, `create()`, and `prune()` methods.

### The class

```python
class ContainerCollection(Collection):
    model = Container
    def run(self, image, command=None, stdout=True, stderr=False, ...)
    def create(self, image, command=None, **kwargs): ...
    def get(self, container_id): ...
    def list(self, all=False, before=None, filters=None, limit=-1, since=None, ...)
    def prune(self, filters=None): ...
    prune.__doc__ = APIClient.prune_containers.__doc__
```

It subclasses `Collection` and sets `model = Container`, so its methods return `Container` model objects rather than raw API dicts.

### The methods named in the question

- **`run(self, image, command=None, stdout=True, stderr=False, remove=False, **kwargs)`** — "Run a container. By default, it will wait for the container to finish and return its logs, similar to `docker run`." With `detach=True` it starts the container and immediately returns a `Container` object, "similar to `docker run -d`." Internally it calls `self.create(...)`, then `container.start()`, and (when not detached) reads logs and waits on exit status, raising `ContainerError` on a non-zero exit.
- **`list(self, all=False, before=None, filters=None, limit=-1, since=None, sparse=False, ignore_removed=False)`** — "List containers. Similar to the `docker ps` command." It delegates to `self.client.api.containers(...)` and, unless `sparse=True`, resolves each result through `self.get(r['Id'])`, tolerating `NotFound` when `ignore_removed` is set.
- **`get(self, container_id)`** — "Get a container by name or ID." It calls `self.client.api.inspect_container(container_id)` and returns `self.prepare_model(resp)`.
- **`create(self, image, command=None, **kwargs)`** — "Create a container without starting it. Similar to `docker create`." It calls `self.client.api.create_container(**create_kwargs)` and then `self.get(resp['Id'])`.

### How it is reached from the client

`docker/client.py` defines the `containers` property:

```python
def containers(self):
    """
    An object for managing containers on the server. See the
    :doc:`containers documentation <containers>` for full details.
    """
    return ContainerCollection(client=self)
```

So `client.containers` is a `ContainerCollection` instance, which is why the documented usage is `client.containers.run(...)` (as shown in the `run` docstring example: `client.containers.run('alpine', 'echo hello world')`).

### Documentation

`docs/containers.rst` declares `.. py:module:: docker.models.containers` and states "Methods available on `client.containers`:", then autodocuments `ContainerCollection` with `run`, `create`, `get`, `list`, and `prune`.

### Relationship to the low-level API

The high-level `ContainerCollection` methods delegate to the low-level `ContainerApiMixin` in `docker/api/container.py`, which provides the raw API operations (`containers`, `create_container`, `inspect_container`, `start`, `logs`, `wait`, `remove_container`, `prune_containers`, etc.). The evidence shows `ContainerCollection` calling `self.client.api.containers(...)`, `self.client.api.inspect_container(...)`, and `self.client.api.create_container(...)`, and `prune.__doc__` being assigned from `APIClient.prune_containers.__doc__` — i.e. the collection is the user-friendly layer over that mixin.

### Scope note

The evidence covers the `ContainerCollection` class body and its `run`, `list`, `get`, and `create` methods, the `containers` property in `docker/client.py`, the `ContainerApiMixin` method list, and the `docs/containers.rst` module page. It does not include the bodies of `Collection` (the base class) or `prepare_model`, so their internals are not described here.

_8 piece(s) of evidence · 6.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q9

### Question

Where is the main URL parsing and connection adapter selection logic implemented for different Docker host protocols (unix, tcp, ssh, npipe)?

### Reference answer

The main URL parsing logic is implemented in the parse_host() function in docker/utils/utils.py by the (lines 210-300), which handles URL scheme transformation and validation for tcp, unix, ssh, and npipe protocols. This function performs several key operations: it parses URLs using urllib.parse, validates protocols against a whitelist, transforms schemes for internal use (tcp becomes http/https, unix becomes http+unix), and handles platform-specific defaults like Windows npipe. After parsing, the connection adapter selection occurs in APIClient.__init__() in docker/api/client.py (lines 136-190), it instantiates the appropriate HTTP adapter. For unix:// schemes, it creates a UnixHTTPAdapter that uses Unix domain sockets. For npipe:// schemes on Windows, it instantiates NpipeHTTPAdapter for named pipe communication. For ssh:// schemes, it creates SSHHTTPAdapter that establishes SSH tunnel connections. For standard HTTP/HTTPS connections, it uses SSLHTTPAdapter to handle TLS configurations.

### Our answer

## URL parsing and adapter selection

The logic is split across two modules: **`docker/utils/utils.py`** normalizes the raw host string into a canonical scheme, and **`docker/api/client.py`** (`APIClient.__init__`) dispatches on that scheme to mount the appropriate transport adapter.

### 1. Parsing — `parse_host` in `docker/utils/utils.py`

`parse_host(addr, is_win32=False, tls=False)` is the single entry point for interpreting a Docker host string. Its behavior:

- **Defaults**: empty `addr` on Windows → `DEFAULT_NPIPE`; empty `addr` or `addr.strip() == 'unix://'` → `DEFAULT_UNIX_SOCKET`.
- **Scheme extraction**: `urlparse(addr)`; if the scheme is missing or contains characters outside `string.ascii_letters + '+'`, it re-parses as `urlparse('//' + addr, 'tcp')` and sets `proto = 'tcp'` (workaround for bpo-754016).
- **Rejected protocols**: `fd` raises `DockerException('fd protocol is not implemented')`.
- **Aliases**: `http`/`https` → `tcp` (with `tls = proto == 'https'`); `http+unix` → `unix`.
- **Allow-list**: any `proto` not in `('tcp', 'unix', 'npipe', 'ssh')` raises `DockerException(f"Invalid bind address protocol: {addr}")`.
- **Validation**: `tcp` requires a netloc; `params`/`query`/`fragment`/`password` are rejected; `ssh` rejects a path; `unix` with a hostname folds it into the path (`'/'.join((parsed_url.hostname, path))`) for legacy `unix://path` support.
- **Port handling** for `tcp`/`ssh`: missing port raises for `tcp`; for `ssh` it defaults to `22` and rewrites `netloc` to `f'{parsed_url.netloc}:{port}'`. Missing hostname falls back to `DEFAULT_HTTP_HOST`.
- **Scheme rewrite for requests**: `tcp` → `http` or `https` (depending on `tls`); `unix` → `http+unix`.
- **Return**: for `http+unix` and `npipe`, returns `f"{proto}://{path}".rstrip('/')`; otherwise `urlunparse(URLComponents(...)).rstrip('/')`.

So the canonical schemes emitted are `http`, `https`, `http+unix`, `npipe`, and `ssh`.

### 2. Adapter selection — `APIClient.__init__` in `docker/api/client.py`

`APIClient.__init__` calls `utils.parse_host(base_url, IS_WINDOWS_PLATFORM, tls=bool(tls))` and then branches on the returned scheme:

- **`http+unix://`** → constructs `UnixHTTPAdapter(base_url, timeout, pool_connections=num_pools, max_pool_size=max_pool_size)`, mounts it at `'http+docker://'`, unmounts `'http://'` and `'https://'`, and rewrites `self.base_url = 'http+docker://localhost'`.
- **`npipe://`** → raises `DockerException('The npipe:// protocol is only supported on Windows')` if not `IS_WINDOWS_PLATFORM`; otherwise constructs `NpipeHTTPAdapter(...)` (catching `NameError` to raise `'Install pypiwin32 package to enable npipe:// support'`), mounts at `'http+docker://'`, and sets `self.base_url = 'http+docker://localnpipe'`.
- **`ssh://`** → constructs `SSHHTTPAdapter(base_url, timeout, pool_connections=num_pools, max_pool_size=max_pool_size, shell_out=use_ssh_client)` (catching `NameError` to raise `'Install paramiko package to enable ssh:// support'`), mounts at `'http+docker://ssh'`, unmounts `'http://'`/`'https://'`, and sets `self.base_url = 'http+docker://ssh'`.
- **else (tcp/http/https)** → if `tls` is a `TLSConfig`, calls `tls.configure_client(self)`; elif `tls` is truthy, constructs `SSLHTTPAdapter(pool_connections=num_pools)` and mounts it at `'https://'`; then `self.base_url = base_url`.

A related detail: `num_pools` defaults differently for SSH — `num_pools = num_pools or DEFAULT_NUM_POOLS_SSH if base_url.startswith('ssh://') else DEFAULT_NUM_POOLS`.

Version detection (`self._retrieve_server_version()`) runs after adapter mounting, with the comment noting it "needs to be after unix adapter mounting."

### 3. Per-adapter connection pooling

Each adapter implements `get_connection(self, url, proxies=None)` to return a protocol-specific pool:

- `UnixHTTPAdapter.get_connection` (docker/transport/unixconn.py) returns a `UnixHTTPConnectionPool(url, self.socket_path, self.timeout, maxsize=self.max_pool_size)`, cached in a `RecentlyUsedContainer`. Its `__init__` derives `socket_path` from `socket_url.replace('http+unix://', '')` and prepends `/` if missing.
- `NpipeHTTPAdapter.get_connection` (docker/transport/npipeconn.py) returns a `NpipeHTTPConnectionPool(self.npipe_path, self.timeout, maxsize=self.max_pool_size)`; `npipe_path` is `base_url.replace('npipe://', '')`.
- `SSHHTTPAdapter.get_connection` (docker/transport/sshconn.py) returns an `SSHConnectionPool(ssh_client=self.ssh_client, timeout=self.timeout, maxsize=self.max_pool_size, host=self.ssh_host)`. When `shell_out=True`, `self.ssh_client` is `None` and the pool is returned without caching; otherwise it reconnects if `not self.ssh_client.get_transport()` before creating the pool.

Both `UnixHTTPAdapter.request_url` and `NpipeHTTPAdapter.request_url` override to return `request.path_url` directly, because `requests`' `select_proxy` errors on URLs without a hostname.

### Summary

- **Parsing**: `docker/utils/utils.py::parse_host` — normalizes/validates the host string and rewrites schemes to `http`, `https`, `http+unix`, `npipe`, or `ssh`.
- **Selection**: `docker/api/client.py::APIClient.__init__` — branches on the parsed scheme to instantiate and mount `UnixHTTPAdapter`, `NpipeHTTPAdapter`, `SSHHTTPAdapter`, or `SSLHTTPAdapter` (or to configure TLS via `TLSConfig`).
- **Connection pooling**: each adapter's `get_connection` in `docker/transport/{unixconn,npipeconn,sshconn}.py` returns the matching pool class.

The evidence covers the parsing and selection paths and the three custom adapters' `get_connection` methods; the bodies of `BaseHTTPAdapter`, `SSHConnectionPool`, `UnixHTTPConnectionPool`, and `NpipeHTTPConnectionPool` were reached but not read, so their internals are not described here.

_7 piece(s) of evidence · 13.0s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q10

### Question

Why does the docker-py library's stream and socket resource cleanup system fail to scale efficiently under high-concurrency streaming operations with multiple containers?

### Reference answer

The docker-py library's resource cleanup system suffers from three fundamental scalability issues that become problematic under high-concurrency streaming operations. First, the BaseHTTPAdapter.close() method only calls self.pools.clear() instead of properly disposing of connection pools (docker/transport/basehttpadapter.py: line 7-8). While the underlying RecentlyUsedContainer has a dispose function configured (dispose_func=lambda p: p.close()), clearing the pools bypasses this proper cleanup mechanism, leading to resource leaks. Secondly, there's a fundamental coordination problem between the high-level DockerClient and low-level transport adapters. The APIClient inherits from requests.Session (docker/api/client.py: lines 47-48) but doesn't override the close() method, relying on the inherited implementation which doesn't coordinate with the custom transport adapters (UnixHTTPAdapter, SSHHTTPAdapter, SSLHTTPAdapter). The DockerClient.close() method simply delegates to self.api.close() (docker/api/client.py: lines 210-212), creating a disconnected cleanup chain. Finally, the streaming operations lack proper async context management. Multiple streaming methods (events, attach, logs) all create CancellableStream instances (docker/api/daemon.py: line 81) (docker/api/container.py: lines 64, 884) that use the same problematic manual socket traversal approach, causing concurrent streams to potentially interfere with each other's cleanup routines, particularly problematic with Unix socket connections where socket attributes cannot be reliably set.

### Our answer

## Why docker-py's stream/socket cleanup does not scale under high-concurrency streaming

The evidence shows a cleanup path that is **per-stream, synchronous, and dependent on private urllib3/`http.client` internals**, with no pooling, batching, or shared teardown. Under many concurrent container streams, each stream carries its own socket and its own blocking close, and the close itself can fail or be skipped depending on the transport. The specific scaling hazards visible in the ingested code are below.

### 1. Cleanup is one-socket-at-a-time and blocking

`CancellableStream.close` (`docker/types/daemon.py`) does, for a single stream:

```python
sock.shutdown(socket.SHUT_RDWR)
sock.close()
```

There is no loop over a pool, no registry of open streams, and no non-blocking/async teardown. `shutdown(SHUT_RDWR)` is a blocking syscall that also signals the peer; with N concurrent container streams you get N sequential shutdown+close pairs on whatever thread calls `close()`. The class holds exactly one `_stream` and one `_response` (`__init__`), so the unit of cleanup is one stream — the evidence shows no mechanism to amortize teardown across streams.

### 2. The socket is reached by walking fragile private attributes, per stream

`close` re-derives the socket every time by descending `self._response.raw._fp.fp` and then branching on `hasattr`:

```python
sock_fp = self._response.raw._fp.fp
if hasattr(sock_fp, 'raw'):
    sock_raw = sock_fp.raw
    if hasattr(sock_raw, 'sock'):
        sock = sock_raw.sock
    elif hasattr(sock_raw, '_sock'):
        sock = sock_raw._sock
elif hasattr(sock_fp, 'channel'):
    raise DockerException('Cancellable streams not supported for the SSH protocol')
else:
    sock = sock_fp._sock
```

`_get_raw_response_socket` (`docker/api/client.py`) independently walks the same chain with a different branch set (`localnpipe` → `...raw.sock`; `ssh` → `...channel`; else `...raw`, and for `https://` `sock._sock`). So the socket identity is recomputed by attribute-probing on every close, and the two functions disagree about the shape of the object graph. This is per-stream work that scales linearly with stream count and is brittle to urllib3/`http.client` version changes — a version bump that renames `_fp`/`_sock`/`raw` breaks cleanup for every concurrent stream at once.

### 3. SSH transport cannot be cancelled at all

The `elif hasattr(sock_fp, 'channel')` branch raises:

```python
raise DockerException('Cancellable streams not supported for the SSH protocol')
```

So for `http+docker://ssh` base URLs, `CancellableStream.close` cannot tear down the stream. `_get_raw_response_socket` confirms the SSH path yields `response.raw._fp.fp.channel`. Under high concurrency over SSH, streams that cannot be closed accumulate — the evidence shows the close path is unavailable for that transport, not that it is merely slow.

### 4. The close is guarded by a flag that can leave the socket open

```python
if not self._response.raw.closed:
    ...
    sock.shutdown(socket.SHUT_RDWR)
    sock.close()
```

If `self._response.raw.closed` is truthy, `close()` returns without touching the socket. The evidence does not show what sets `raw.closed`, but the guard means cleanup is conditional on a flag on the response object rather than on the actual socket state. A stream whose response is marked closed but whose socket is still live is not cleaned up by this method.

### 5. The socket is kept alive by a back-reference, and TLS sockets are tied to response GC

`_get_raw_response_socket` attaches the response to the socket:

```python
try:
    sock._response = response
except AttributeError:
    pass
```

with the comment that this keeps the response from being garbage collected, because GC of the response closes TLS sockets. So each stream's socket pins its response, and for TLS the socket lifetime is coupled to response lifetime. Under many concurrent streams this is a per-stream reference cycle (socket → response → raw → fp → socket) that the evidence shows is only broken by an explicit `close()`. There is no evidence of a central registry that would let a single sweep release many such cycles; cleanup is per-stream and manual.

### 6. The read loop holds the socket and disables its timeout

`_multiplexed_response_stream_helper` (`docker/api/client.py`) runs:

```python
socket = self._get_raw_response_socket(response)
self._disable_socket_timeout(socket)
while True:
    header = response.raw.read(STREAM_HEADER_SIZE_BYTES)
    ...
```

Each active stream disables its socket timeout and then blocks in `response.raw.read(...)`. With many concurrent streams, each holds a socket with no timeout, so a stalled container stream blocks its reader indefinitely and the corresponding `CancellableStream.close` is the only way out — and that close is the blocking, per-socket path described above. The evidence shows no timeout-based reclamation and no shared read loop; concurrency is one blocking reader per stream.

### 7. `attach` returns a wrapper that defers all cleanup to the caller

`attach` (`docker/api/container.py`) builds the stream and wraps it:

```python
response = self._post(u, headers=headers, params=params, stream=True)
output = self._read_from_socket(response, stream, self._check_is_tty(container), demux=demux)
if stream:
    return CancellableStream(output, response)
```

The `CancellableStream` is the only cleanup handle returned. There is no context-manager protocol shown on `CancellableStream` (the ingested class defines `__init__`, `__iter__`, `__next__`, `next`, `close` — no `__enter__`/`__exit__`), so callers must call `close()` explicitly. Under high concurrency, any stream the caller forgets to close is not reclaimed by the library; the evidence shows no finalizer or pool that would do it.

### Summary of the scaling failure, as evidenced

- **Unit of cleanup is one stream**: `CancellableStream` holds one `_stream`/`_response`; `close` tears down one socket with a blocking `shutdown`+`close`. No batching, pooling, or shared teardown appears in the ingested code.
- **Socket discovery is per-stream attribute probing** over private `_fp`/`raw`/`_sock`/`channel` internals, duplicated (and inconsistent) between `CancellableStream.close` and `_get_raw_response_socket`.
- **SSH streams cannot be closed** — `close` raises `DockerException` for the `channel` case.
- **Cleanup is conditional** on `self._response.raw.closed`, so a set flag skips socket teardown.
- **Each stream pins its response** via `sock._response = response`, coupling socket lifetime to response GC (explicitly noted for TLS).
- **Each active stream disables its socket timeout** and blocks in `raw.read`, so stalled streams are only reclaimable through the same blocking per-socket close.

The evidence supports the claim that cleanup cost and risk grow linearly with the number of concurrent streams and that some transports/flag states leave streams unclosed. It does **not** show a connection pool, a background reaper, or any code that would bound the number of live sockets — so the ingested code contains no mechanism that would make this scale sub-linearly.

_5 piece(s) of evidence · 14.3s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_
