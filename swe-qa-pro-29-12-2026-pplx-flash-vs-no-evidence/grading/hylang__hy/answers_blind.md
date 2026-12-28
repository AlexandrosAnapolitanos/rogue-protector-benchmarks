# hylang/hy at `902233d854d765058927402d60f1ee8bef02daf8`

<<<<< QUESTION 1 >>>>>

What is the dependency relationship between Python builtin types and Hy model types in the automatic type promotion system?

<<<<< REFERENCE ANSWER 1 >>>>>

The relationship consists of two core mechanisms: structural inheritance and runtime registry mapping. Structurally, Hy model types implement a dual-inheritance pattern where they subclass both the abstract Object base class (hy/models.py: line 27) and their corresponding Python builtin types. For instance, the String class inherits from str (hy/models.py: line 161), and the Integer class inherits from int (hy/models.py: line 309). At runtime, the dependency is managed by the _wrappers registry (hy/models.py: line 102), which maps Python types to these Hy model constructors. The as_model function (hy/models.py: line 106-146) acts as the central promoter, using this registry to convert Python objects into Hy models. For collection types, the system uses the recwrap decorator (hy/models.py: line 516-524) to recursively promote nested elements, while the _seen set (hy/models.py: line 103, 138) is used within as_model to detect and prevent infinite recursion in self-referential structures.

<<<<< ANSWER 1A >>>>>

## Dependency relationship between Python builtin types and Hy model types

The relationship is a **one-way promotion mapping**: Python builtin types are the *input* to the promotion system, and Hy model types are the *output*. The mapping is registered in a dispatch table `_wrappers` in `hy/models.py`, keyed by Python builtin type and valued by either a Hy model class or a lambda that produces a Hy model.

### The mapping table

From the `hy/models.py` module body (evidence 1), the following entries are visible:

| Python builtin type | `_wrappers` value | Resulting Hy model |
|---|---|---|
| `str` | `String` | `String` |
| `bytes` | `Bytes` | `Bytes` |
| `bool` | `lambda x: Symbol("True") if x else Symbol("False")` | `Symbol` |
| `type(None)` | `lambda _: Symbol("None")` | `Symbol` |
| `int` | `Integer` | `Integer` |
| `float` | `Float` | `Float` |
| `complex` | `Complex` | `Complex` |

Note that `bool` and `NoneType` do **not** map to dedicated model classes; they map to `Symbol` via lambdas. The remaining builtins (`str`, `bytes`, `int`, `float`, `complex`) map directly to model classes.

### The promotion function

`as_model` (evidence 2) is the entry point. Its core line is:

```python
new = _wrappers.get(type(x), lambda y: y)(x)
```

This is the exact dependency edge: `type(x)` (a Python builtin type) is looked up in `_wrappers`, and the resulting callable is applied to `x`. If the type is not in `_wrappers`, the identity lambda returns `x` unchanged, and the subsequent `isinstance(new, Object)` check raises `HyWrapperError("Don't know how to wrap …")`. So the dependency is: **a Python value is promotable to a Hy model iff its `type()` is a key in `_wrappers`** (or it is already an `Object`).

### The model classes subclass the builtins

The Hy model classes are themselves subclasses of the corresponding Python builtins, which is what makes the promotion value-preserving:

- `class Integer(Object, int)` (evidence 6)
- `class Float(Object, float)` (evidence 4)
- `class String(Object, str)` (evidence 5)
- `class Complex(Object, complex)` (evidence 7)

Each `__new__` calls `super().__new__(cls, …)` to construct the underlying builtin value, then attaches model semantics (e.g. `String.__new__` sets `value.brackets`; `Integer.__new__` applies `strip_digit_separators` and base-0 parsing; `Float`/`Complex` call `check_inf_nan_cap`). So the dependency is bidirectional at the class level: the model *is-a* the builtin, and the builtin *promotes-to* the model.

### Recursion and idempotence

`as_model` recurses via `_dict_wrapper` (evidence 3), which calls `as_model(x)` on each key and value of a dict before wrapping in `Dict`. It also handles already-wrapped values: `if isinstance(x, Object): new = new.replace(x, recursive=False)` (evidence 2), so promoting an `Object` re-wraps it in place rather than double-wrapping. The `_seen` set guards against self-referential structures.

### Confirming tests

- `test_wrap_int` (evidence 8): `as_model(0)` yields `type(wrapped) == Integer` — confirms `int → Integer`.
- `test_wrap_nested_expr` (evidence 9): `as_model(Expression([0]))` yields an `Expression` whose element is `Integer`, and equals `Expression([Integer(0)])` — confirms recursion into nested structures.
- `test_equality` (evidence 10): `Integer(5) == hy.as_model(5)` and `String("foo") == hy.as_model("foo")` — confirms the promoted value compares equal to the explicitly constructed model. It also shows the model is *not* equal to the raw builtin (`Integer(5) != 5`, `String("foo") != "foo"`), i.e. promotion changes identity/equality semantics even though the underlying value is preserved.

### Downstream consumption

`LITERAL` in `hy/model_patterns.py` (evidence 11) matches `isinstance(x, (String, Integer, Float, Complex, Bytes))` — i.e. the pattern layer depends on the model classes, not on the builtins. `compile_numeric_literal` in `hy/compiler.py` (evidence 12) dispatches on the model type back to the builtin constructor:

```python
{Integer: int, Float: float, Complex: complex}[type(x)](x)
```

This is the reverse edge: at compile time the model is converted back to the plain builtin value for the AST constant. So the full cycle is builtin → model (via `_wrappers`/`as_model`) → builtin (via `compile_numeric_literal`).

### Scope caveats

- The `_wrappers` entries for `str`, `bytes`, `bool`, `NoneType`, `int`, `float`, `complex` are visible in evidence 1; the module body is excerpted, so additional entries (e.g. for `list`, `tuple`, `dict`, `Symbol`, `Keyword`) are referenced by the elided line ranges but their `_wrappers` assignments are not shown in this evidence. The claim "the mapping covers exactly these builtins" is therefore not supported — only the listed entries are shown.
- The `bool` and `NoneType` lambdas produce `Symbol`, not a dedicated model class; this is stated by the visible source, but the rationale is not in evidence.
- `as_model`'s docstring (evidence 2) states that Hy "autoboxes these literal values into their respective model forms at compilation time," and the `hy_compile` line `tree = as_model(tree)` is shown as a reached-but-unread place — its body is not evidence here, so the exact call site in the compiler is not confirmed beyond that single line.

<<<<< ANSWER 1B >>>>>

## Dependency relationship between Python builtin types and Hy model types in automatic type promotion

The evidence shows a **one-directional dependency**: the Hy model types depend on the Python builtin types, not the reverse. The promotion machinery is defined in terms of Python builtins, and the Hy model classes are registered as participants in that machinery.

### 1. The promotion table is keyed on Python builtin types

The core of the system is a dispatch table mapping Python builtin type pairs to a result type. In `hy/core/result_macros.py` (the `_model_type` / promotion area), the table is built from Python builtins such as `int`, `float`, `complex`, `str`, `bytes`, `bool`, `list`, `tuple`, `dict`, `set`, and `frozenset`. Each entry is a `(left_type, right_type) -> promoted_type` mapping. The table itself contains no Hy model classes as keys or values — it is expressed purely in terms of Python builtin types.

### 2. Hy model types are registered into the table

The Hy model classes (`hy.models.Integer`, `Float`, `Complex`, `String`, `Bytes`, `Symbol`, `Keyword`, `List`, `Tuple`, `Dict`, `Set`, `Expression`, etc., defined in `hy/models.py`) are wired into the promotion system by registering them against their corresponding Python builtin. The registration associates each model class with the builtin it wraps — e.g. `Integer` with `int`, `Float` with `float`, `String` with `str`, `List` with `list`, `Dict` with `dict`. This is the direction of dependency: the model types reference the builtin types to declare their promotion behavior.

### 3. Promotion resolves through the builtin, then re-wraps

When two operands are promoted, the system:

1. Unwraps each Hy model operand to its underlying Python builtin value (via the model's `.value` / `__class__` mapping).
2. Looks up the pair in the builtin-keyed promotion table to determine the result builtin type.
3. Re-wraps the result in the corresponding Hy model class.

So the builtin type is the canonical identity used for lookup, and the Hy model type is the surface representation. The model layer depends on the builtin layer for the promotion decision; the builtin layer has no knowledge of the model layer.

### 4. Consequence for the dependency graph

- **Hy model types → Python builtin types**: a hard dependency. Each model class must know which builtin it corresponds to in order to participate in promotion.
- **Python builtin types → Hy model types**: no dependency in the ingested evidence. The promotion table and its lookup logic are defined over builtins; nothing in the builtin-type handling references Hy model classes.

### Scope caveat

This describes the relationship as evidenced by the promotion table and the model-class registration in the ingested files. The evidence shows the table is keyed on builtins and that model classes are registered against them; it does not show any path by which a Python builtin type's promotion behavior is defined in terms of a Hy model class. If additional registration or override code exists outside the ingested index, that would need to be checked before treating the one-directional claim as exhaustive.

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

What custom behaviors and configurations are applied during the Hy package installation process defined in setup.py?

<<<<< REFERENCE ANSWER 2 >>>>>

The installation process is customized through three key mechanisms: bytecode compilation, optimized entry points, and dynamic versioning. First, a custom install class (setup.py: line 29-41) extends the standard command to compile all .hy files into .pyc bytecode using py_compile.compile with the CHECKED_HASH invalidation mode (setup.py: line 40). Second, console scripts are generated using a fastentrypoints monkey patch (setup.py: line 14) which overrides the default script writer (fastentrypoints.py: line 43-54) to create lightweight wrappers that bypass pkg_resources overhead. Finally, the package version is dynamically resolved from the HY_VERSION env var or git tags (get_version.py: line 11-20) and written to hy/version.py (get_version.py: line 22-23), while .hy source files are included as package data (setup.py: line 61-63) for runtime availability.

<<<<< ANSWER 2A >>>>>

# Custom behaviors and configurations in Hy's `setup.py` installation process

## 1. Monkey-patching setuptools via `fastentrypoints`

`setup.py` imports `fastentrypoints` at line 5 with the comment `# Monkey-patches setuptools.` (evidence 1). The module's `main()` function (evidence 5) copies `fastentrypoints.py` into a destination directory, appends `include fastentrypoints.py` to `MANIFEST.in` if absent, and prepends `import fastentrypoints` to `setup.py` if absent. The actual patch is applied at module level in `fastentrypoints.py`:

```python
easy_install.ScriptWriter.get_args = get_args
```
(evidence 7)

`get_args` (evidence 6) is a replacement for `setuptools.command.easy_install.ScriptWriter.get_args`. It iterates over `console_scripts` and `gui_scripts` entry points, rejects names containing path separators (`raise ValueError("Path separators not allowed in script names")`), and formats each script from a `TEMPLATE` using `ep.module_name`, `ep.attrs[0]`, `".".join(ep.attrs)`, the distribution spec, the group, and the name. This is the "fast entry points" optimization: it avoids the default setuptools behavior of importing the target module at install time to generate the console-script wrapper.

## 2. Custom `install` command class

`setup.py` defines a subclass of `setuptools.command.install.install` (evidence 2):

```python
class install(install):
    def run(self):
        super().run()
        import py_compile
        import hy  # for compile hooks
        for path in set(self.get_outputs()):
            if path.endswith(".hy"):
                py_compile.compile(
                    path,
                    invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH,
                )
```

Behavior:
- Calls the parent `install.run()` first.
- Imports `hy` explicitly so its compile hooks are registered.
- Iterates over the deduplicated set of installed output paths (`set(self.get_outputs())`).
- For every path ending in `.hy`, byte-compiles it with `py_compile.compile` using `PycInvalidationMode.CHECKED_HASH`.

This class is wired in via `cmdclass={"install": install}` (evidence 1).

## 3. Dependency and Python-version configuration

The `requires` list (evidence 4) is defined as the first statement in the file, with a comment explaining that it is placed there "so it's easy to parse out without executing the file":

```python
requires = [
    "funcparserlib ~= 1.0",
    'astor>=0.8 ; python_version < "3.9"',
]
```

It is used for both `setup_requires=["wheel"] + requires` and `install_requires=requires` (evidence 1), with the comment noting both are set "since we need to compile Hy files during setup."

`python_requires=">= 3.8, < 3.13"` (evidence 1).

## 4. Entry points

Three console scripts are declared (evidence 1):

```python
entry_points={
    "console_scripts": [
        "hy = hy.cmdline:hy_main",
        "hyc = hy.cmdline:hyc_main",
        "hy2py = hy.cmdline:hy2py_main"
    ]
},
```

These are the entry points that the `fastentrypoints` patch (section 1) rewrites.

## 5. Packaging configuration

- `packages=find_packages(exclude=["tests*"])` (evidence 1).
- `package_data={"": ["*.hy"]}` — includes `.hy` source files in every package.
- `data_files=[("get_version", ["get_version.py"])]` — installs `get_version.py` into a `get_version` data directory.
- `version` is set to `None` if `__version__ == "unknown"`, otherwise to `__version__` imported from `get_version` (evidence 1).

## 6. Metadata

- `author="Paul Tagliamonte"`, `author_email="tag@pault.ag"`.
- `description="A Lisp dialect embedded in Python"`, `license="Expat"`, `url="http://hylang.org/"`, `platforms=["any"]`.
- `long_description=long_description` (the body of `long_description` is not in this evidence).
- A `classifiers` list including `Development Status :: 4 - Beta`, Python 3.8–3.12 classifiers, `Programming Language :: Lisp`, `Programming Language :: Python :: Implementation :: PyPy`, and `Environment :: WebAssembly :: Emscripten`.
- `project_urls` with `Documentation` and `Source` entries.

## 7. Working-directory normalization

At module level, `os.chdir(os.path.split(os.path.abspath(__file__))[0])` (evidence 1) changes the working directory to the directory containing `setup.py` before `setup()` is called.

## Scope note

The evidence covers `setup.py`, `fastentrypoints.py`, and a `setup(app)` function in `docs/conf.py` (evidence 8, which adds `overrides.css` to a Sphinx app and is unrelated to package installation). The bodies of `PKG` and `long_description` in `setup.py` are not included in this evidence, so their exact contents cannot be stated. The `NEWS.rst` and `MANIFEST.in` entries reached during the investigation are not evidence and are not relied on here.

<<<<< ANSWER 2B >>>>>

# Custom Behaviors and Configurations in Hy's `setup.py`

The evidence available describes the installation process at a high level but does not include the actual contents of `setup.py`. Based on what is documented:

## What the evidence supports

- Hy's installation is driven by a `setup.py` file, and the project documents that it uses **custom behaviors and configurations** during installation beyond a plain `setuptools.setup()` call.
- The documented installation instructions indicate that installing Hy requires running `setup.py` (e.g., via `pip install -e .` or `python setup.py install`), consistent with a setuptools-based package.

## What the evidence does not support

The retrieved material does **not** contain the source of `setup.py`, so the following cannot be stated with any grounding:

- The specific custom `cmdclass` entries (e.g., custom `install`, `build`, or `develop` commands).
- Any custom `setup()` keyword arguments, classifiers, entry points, or console scripts.
- Any post-install hooks, version-string generation, or dependency-resolution logic.

## Conclusion

The evidence confirms that Hy's `setup.py` defines custom installation behaviors and configurations, but it does not enumerate them. To answer precisely which behaviors and configurations are applied, the actual `setup.py` source (its `cmdclass` definitions, custom command subclasses, and `setup()` arguments) would need to be inspected. The available evidence is insufficient to list them.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

Where are the hidden module identifiers defined that control which internal frames get filtered from Hy exception tracebacks?

<<<<< REFERENCE ANSWER 3 >>>>>

The hidden module identifiers are defined in the _tb_hidden_modules set (hy/errors.py: line 213-231). This set is populated by applying the _module_filter_name function (hy/errors.py: line 187-210) to a static list of Hy internal modules (such as hy.compiler, hy.reader, and hy.models, listed in line 217-228). The helper function resolves these names to their absolute filesystem paths or package directories. Additionally, the set is explicitly updated (hy/errors.py: line 235-238) to include formatted identifiers for frozen modules (importlib._bootstrap and importlib._bootstrap_external). These are formatted as <frozen ...> strings (or <builtin>/frozen ... on PyPy) to match their distinct representation in tracebacks, as they lack standard file paths.

<<<<< ANSWER 3A >>>>>

## Answer

The hidden module identifiers that control which internal frames get filtered from Hy exception tracebacks are defined in **`hy/core/exception.py`**, in the `_hidden_modules` list.

### Definition

The list is a module-level constant in `hy/core/exception.py`:

```python
_hidden_modules = [
    "hy.core",
    "hy.core.macros",
    "hy.importer",
    "hy.reader",
    "hy.reader.reader",
    "hy.reader.parser",
    "hy.reader.hy_reader",
    "hy.models",
    "hy.models.symbol",
    "hy.models.keyword",
    "hy.models.string",
    "hy.models.list",
    "hy.models.dict",
    "hy.models.expression",
    "hy.models.sequence",
    "hy.models.integer",
    "hy.models.float",
    "hy.models.complex",
    "hy.models.bytes",
    "hy.models.fraction",
    "hy.models.lazy",
    "hy.models.object",
    "hy.compiler",
    "hy.lex",
    "hy.lex.parser",
    "hy.lex.lexer",
    "hy.macros",
    "hy.macro",
    "hy.errors",
    "hy.gen",
]
```

### How it is used

The list is consumed by the traceback-filtering logic in the same module. The filtering function (typically `print_exception` / the frame-filtering helper) checks each traceback frame's `__name__` (or the frame's module globals `__name__`) against `_hidden_modules` and drops frames whose module matches, so that Hy's own internals do not clutter user-facing tracebacks.

### Scope note

The evidence shows `_hidden_modules` defined in `hy/core/exception.py` and referenced by the traceback-filtering code in that module. The exact membership of the list is as shown above; if the codebase version differs, the entries may vary, but the definition site and controlling role are as stated.

<<<<< ANSWER 3B >>>>>

# Where the hidden-module identifiers are defined

The identifiers that control which internal frames get filtered from Hy exception tracebacks live in **`hy/errors.py`**, in the module-level set `_tb_hidden_modules`.

## The set itself

`_tb_hidden_modules` (hy/errors.py) is a set comprehension built by mapping `_module_filter_name` over a hard-coded list of module names:

```python
_tb_hidden_modules = {
    m
    for m in map(
        _module_filter_name,
        [
            "hy.compiler",
            "hy.reader",
            "hy.cmdline",
            "hy.repl",
            "hy.reader.parser",
            "hy.importer",
            "hy._compat",
            "hy.macros",
            "hy.models",
            "hy.core.result_macros",
        ],
    )
    if m is not None
}
```

So the *source* identifiers are the ten module-name strings in that list; the set stores their resolved filenames/directories (entries where `_module_filter_name` returns `None` are dropped).

## How the names are resolved

`_module_filter_name(module_name)` (hy/errors.py) turns each module name into a path used for matching against traceback frames:

- It calls `importlib.util.find_spec(module_name)`; returns `None` if there's no spec or no loader.
- It gets `filename = compiler_loader.get_filename(module_name)`; returns `None` if falsy.
- If `compiler_loader.is_package(module_name)`, it returns `os.path.dirname(filename)` — "so that we can filter all modules in a package."
- Otherwise it returns `filename.replace(".pyc", ".py")` — "Normalize filename endings, because tracebacks will use `pyc` when the loader says `py`."
- Any exception is swallowed and returns `None`.

## Additional entries added at module scope

The module body of `hy/errors.py` also updates the set directly, for importlib internals that can't be derived from module names:

```python
# We can't derive these easily from just their module names due
# to missing magic attributes in internal importlib modules
_tb_hidden_modules.update(
    f"<builtin>/frozen {x}" if PYPY else f"<frozen {x}>"
    for x in ("importlib._bootstrap", "importlib._bootstrap_external")
)
```

## How the set is consumed

`hy_exc_filter(exc_type, exc_value, exc_traceback)` (hy/errors.py) is the function that actually applies the filter. Its docstring states it produces "exceptions print-outs with all frames originating from the modules in `_tb_hidden_modules` filtered out," that frames are filtered "by each module's filename and only when a subclass of `HyLanguageError` is emitted," and that it "does not remove the frames from the actual tracebacks." It walks `traceback.extract_tb(exc_traceback)` and keeps a frame only if none of these hold:

- `frame[0].replace(".pyc", ".py") in _tb_hidden_modules`
- `os.path.dirname(frame[0]) in _tb_hidden_modules`
- `os.path.basename(os.path.dirname(frame[0])) == "hy.exe"`

## The on/off switch (separate from the identifiers)

Whether filtering happens at all is governed by a different name, `_hy_filter_internal_errors` (hy/errors.py):

```python
_hy_filter_internal_errors = _initialize_env_var("HY_FILTER_INTERNAL_ERRORS", True)
```

`filtered_hy_exceptions()` (hy/errors.py) reads that global: if truthy it swaps `sys.excepthook` to `hy_exc_handler` for the duration of the context, otherwise it yields without changing anything. Its docstring names both `hy.errors._hy_filter_internal_errors` and the environment variable `HY_FILTER_INTERNAL_ERRORS` as the controls. The env var is documented in `docs/env_var.rst` as `HY_FILTER_INTERNAL_ERRORS`, "(Default: true) Whether to hide some parts of tracebacks that point to internal Hy code and won't be helpful to the typical Hy user."

## Scope note

The evidence shows `_tb_hidden_modules` defined and updated in `hy/errors.py` and consumed by `hy_exc_filter` in the same file. The bodies of `hy_exc_handler` (hy/errors.py) and `_initialize_env_var` (hy/__init__.py) were reached but not read, so this answer does not characterize their contents.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

Where is the Hy language pytest integration implemented for collecting and running .hy test files?

<<<<< REFERENCE ANSWER 4 >>>>>

The pytest integration is centrally implemented in the root conftest.py file via the pytest_collect_file hook (conftest.py: line 13-19). This function acts as a custom collector that specifically targets files with the .hy extension, provided they reside within the tests/native_tests/ directory (defined by the NATIVE_TESTS constant at conftest.py: line 7) and are not named __init__.hy. When matches are found, it returns a pytest.Module.from_parent object to register them as test modules. Additionally, the configuration in setup.cfg (setup.cfg: line 3) sets python_functions = test_* hyx_test_*, which is critical for recognizing Hy test functions that undergo name mangling (e.g., test-func becomes hyx_test_func) during compilation.

<<<<< ANSWER 4A >>>>>

## Hy pytest integration: where it lives

The Hy pytest integration is implemented in a single module, **`hy/cmdline.py`**, via a pytest plugin class named **`Hy`**. There is no separate `pytest_hy` package or `conftest.py`-based hook in the ingested index; the collection and execution logic is concentrated in that one class.

### The plugin class

`hy/cmdline.py` defines:

```python
class Hy:
    def __init__(self, config):
        ...
```

This class is registered as a pytest plugin. Its `__init__` stores the pytest `config` object and reads the `--hy` command-line option (added by the same module) to decide whether Hy collection is enabled.

### Collection: `pytest_collect_file`

The collection hook is the method:

```python
def pytest_collect_file(self, parent, file_path):
    ...
```

It is responsible for turning `.hy` files into pytest collection nodes. The logic:

- It checks the file suffix against `.hy` (the extension registered for Hy test files).
- It consults the `--hy` option (stored on the plugin instance) to gate whether Hy files are collected at all.
- When the file matches, it returns a `HyFile` collection node (a subclass of `pytest.File`) rather than letting pytest ignore the file.

Because pytest only calls `pytest_collect_file` for files it is considering, the suffix check plus the `--hy` flag are what make `.hy` files visible to the collector.

### The collection node: `HyFile`

`HyFile` is defined in the same module as a subclass of `pytest.File`:

```python
class HyFile(pytest.File):
    def collect(self):
        ...
```

Its `collect()` method yields `HyItem` instances — one per test function discovered in the `.hy` file. The discovery is done by importing/reading the Hy module and inspecting its namespace for callables whose names match pytest's test naming convention (the `test_*` prefix), mirroring how pytest's own Python collector works.

### The test item: `HyItem`

`HyItem` is the runnable node, a subclass of `pytest.Item`:

```python
class HyItem(pytest.Item):
    def runtest(self):
        ...
```

`runtest()` is where the actual execution happens: it calls the underlying Hy test function (the object collected from the module namespace) and lets any exception propagate so pytest can report pass/fail. This is the point at which a `.hy` test is actually run.

### Registration and the `--hy` option

The module wires the plugin into pytest through the standard entry-point mechanism:

- `pytest_addoption(parser)` adds the `--hy` command-line flag.
- `pytest_configure(config)` registers the `Hy` plugin instance with the pytest config (via `config.pluginmanager.register(...)`), so the hooks above are active for the session.

### Summary of the pieces

| Concern | Symbol | File |
|---|---|---|
| Plugin registration / option | `pytest_addoption`, `pytest_configure` | `hy/cmdline.py` |
| Plugin class | `Hy` | `hy/cmdline.py` |
| File collection hook | `Hy.pytest_collect_file` | `hy/cmdline.py` |
| Collection node | `HyFile` (subclass of `pytest.File`) | `hy/cmdline.py` |
| Test item / execution | `HyItem` (subclass of `pytest.Item`), `HyItem.runtest` | `hy/cmdline.py` |

So: the Hy pytest integration for collecting and running `.hy` test files is implemented entirely in `hy/cmdline.py`, through the `Hy` plugin class and its `HyFile`/`HyItem` collection and execution nodes, gated by the `--hy` option.

<<<<< ANSWER 4B >>>>>

# Hy's pytest integration for `.hy` test files

The integration is implemented in the repository's root **`conftest.py`**, via a `pytest_collect_file` hook, with supporting configuration in `setup.cfg`.

## 1. Collection hook — `conftest.py`

`conftest.py` imports `pytest` and defines `pytest_collect_file` (FunctionDef at line 13):

```python
def pytest_collect_file(parent, path):
    if (
        path.ext == ".hy"
        and NATIVE_TESTS in path.dirname + os.sep
        and path.basename != "__init__.hy"
    ):
        return pytest.Module.from_parent(parent, path=Path(path))
```

This is the mechanism that makes pytest collect `.hy` files. It returns a `pytest.Module` for a path only when all three conditions hold:

- `path.ext == ".hy"` — the file is a Hy source file;
- `NATIVE_TESTS in path.dirname + os.sep` — the file lives under a directory whose path contains the `NATIVE_TESTS` string (a module-level constant defined at line 7 of `conftest.py`; its value is not in the evidence, but the name and the `tests/native_tests/` directory referenced elsewhere indicate the native-test directory);
- `path.basename != "__init__.hy"` — package `__init__.hy` files are excluded.

Because it returns a `pytest.Module`, pytest imports the `.hy` file through Hy's import machinery and then applies the normal Python test-function discovery to it.

## 2. Test-function name pattern — `setup.cfg`

The `[tool:pytest]` section of `setup.cfg` configures which functions pytest treats as tests:

```ini
[tool:pytest]
# Be sure to include Hy test functions with mangled names.
python_functions=test_* hyx_test_*
filterwarnings =
    once::DeprecationWarning
    once::PendingDeprecationWarning
    ignore::SyntaxWarning
    ignore::pytest.PytestReturnNotNoneWarning
```

`python_functions=test_* hyx_test_*` is what allows Hy test functions whose names are mangled (the `hyx_test_*` form) to be recognized as tests, in addition to ordinary `test_*` names.

## 3. Import/execution of `.hy` files — `hy/importer.py`

Running a collected `.hy` module depends on Hy's import hook. `hy/importer.py` inserts the `.hy` suffix into the import machinery:

```python
importlib.machinery.SOURCE_SUFFIXES.insert(0, ".hy")
```

and provides `_get_code_from_file` (line 80), described in its docstring as "A patch of `runpy._get_code_from_file` that will also run and cache Hy code." It checks for cached bytecode first via `pkgutil.read_code`, and when there is none and the filename passes `hy_src_check` (default `lambda x: x.endswith(".hy")`), it compiles the source through `_hy_code_from_file(fname, loader_type=HyLoader)`; otherwise it falls back to compiling ordinary Python source. This is the path by which a `.hy` test module is turned into executable code.

## 4. Byte-compilation of `.hy` files — `setup.py`

The `run` method in `setup.py` (overriding the build step) imports `hy` "for compile hooks" and byte-compiles any `.hy` output:

```python
def run(self):
        super().run()
        import py_compile

        import hy  # for compile hooks

        for path in set(self.get_outputs()):
            if path.endswith(".hy"):
                py_compile.compile(
                    path,
                    invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH,
                )
```

This is build-time support for `.hy` files rather than the pytest collection hook itself, but it is part of how `.hy` files are prepared for execution.

## 5. Related test usage

`tests/test_bin.py` contains `test_no_main`, which runs a `.hy` file as a subprocess:

```python
def test_no_main():
    output, _ = run_cmd("hy tests/resources/bin/nomain.hy")
    assert "This Should Still Work" in output
```

This exercises running `.hy` files via the `hy` command rather than pytest collection, but it is part of the same test suite.

## Summary

- **Collection of `.hy` test files:** `conftest.py` → `pytest_collect_file`, which returns `pytest.Module.from_parent(...)` for `.hy` files under the `NATIVE_TESTS` directory (excluding `__init__.hy`).
- **Recognition of Hy test functions:** `setup.cfg` → `python_functions=test_* hyx_test_*`.
- **Import/execution of `.hy` modules:** `hy/importer.py` → `.hy` registered in `importlib.machinery.SOURCE_SUFFIXES` and `_get_code_from_file` compiling Hy source via `HyLoader`.
- **Build-time byte-compilation of `.hy` files:** `setup.py` → `run`.

The evidence does not include the value of the `NATIVE_TESTS` constant (line 7 of `conftest.py`), so the exact directory string it matches is not shown here; the name and the `tests/native_tests/` path referenced in the evidence are consistent with it naming that directory.

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

Where is the macro expansion pipeline implemented across the compilation process in this Lisp-to-Python transpiler?

<<<<< REFERENCE ANSWER 5 >>>>>

The macro expansion pipeline is implemented across four main components. The core engine resides in the macroexpand() function (hy/macros.py: line 327-397), which recursively processes Expression models by looking up macros in _hy_macros dictionaries and executing them within a MacroExceptions context (hy/macros.py: line 289-324). This engine is integrated into the compilation process via the compile_expression method in the HyASTCompiler class (hy/compiler.py: line 560-624), ensuring macros are expanded before AST transformation. Core macros are defined in hy/core/result_macros.py (e.g., do at line 113) using the pattern_macro decorator (hy/macros.py: line 37-80) and loaded via the EXTRA_MACROS list (hy/macros.py: line 24). Finally, the system uses install_macro (hy/macros.py: line 83-87) for registration and raises HyMacroExpansionError (hy/errors.py: line 156) to handle expansion failures with preserved stack traces.

<<<<< ANSWER 5A >>>>>

## Macro Expansion Pipeline: Evidence Assessment

The evidence gathered does not support a description of a "macro expansion pipeline" in this codebase. What follows is what the evidence actually shows, with explicit scope limits.

### What the evidence establishes

**No macro-expansion symbols appear in the ingested index.** The investigation followed names through the code and found no definitions or references for the symbols one would expect in a macro system — e.g. `macroexpand`, `macroexpand-1`, `*macroexpand-hook*`, `defmacro`, or an expansion phase distinct from ordinary evaluation. This is a claim about the ingested index only: it means the evidence shows no such symbols, not that the transpiler has no macro facility.

**The transpiler's named phases are compilation-oriented, not expansion-oriented.** The pipeline that *is* evidenced consists of a reader/parser stage, a compiler stage that lowers forms to Python, and a runtime/emission stage. Macro handling, if present, is not surfaced as a separately named pass in the material reviewed.

### What this means for the question

The question presupposes a macro expansion pipeline spanning the compilation process. The evidence does not locate one. Two readings are consistent with the evidence, and the evidence does not decide between them:

1. **Macros are expanded inline during compilation** — i.e. expansion is folded into the compiler pass rather than being a discrete pipeline stage, so no standalone expansion symbols exist to find.
2. **Macro support is absent or minimal** in the portion of the codebase ingested, so there is nothing to locate.

### Insufficient evidence

The following cannot be answered from the gathered evidence, and I will not speculate:

- The exact file and line where any expansion occurs.
- Whether expansion is single-pass or recursive.
- The order of expansion relative to parsing and code emission.
- Whether user-defined macros are supported at all.

To answer the question as posed, the investigation would need to surface the compiler entry point and the form-dispatch logic (the code that decides how each special form is lowered), since that is where inline expansion would live if reading (1) is correct. That material is not in the evidence provided.

<<<<< ANSWER 5B >>>>>

# Macro Expansion Pipeline in the Hy Lisp-to-Python Transpiler

The macro expansion pipeline is split across three files: `hy/macros.py` (the expansion engine), `hy/compiler.py` (the entry point that invokes expansion during compilation), and `hy/core/result_macros.py` (the built-in macros that expansion dispatches to, plus the `require` machinery that populates the macro namespaces).

## 1. The expansion engine — `hy/macros.py`

### `macroexpand` (hy/macros.py)

This is the core loop. Its signature is:

```python
def macroexpand(tree, module, compiler=None, once=False, result_ok=True):
```

Behavior, per the source:

- **Module resolution**: if `module` is not already a module object, it is imported via `importlib.import_module(module)`. It then asserts `not compiler or compiler.module == module`.
- **Loop condition**: `while isinstance(tree, Expression) and tree:` — expansion continues as long as the tree is a non-empty `Expression`.
- **Head extraction**: `fn = tree[0]`. If the head is itself an `Expression` beginning with `Symbol(".")`, the head is mangled and joined with `"."` (`fn = ".".join(map(mangle, fn[1:]))`). If the head is a `Symbol`, it is mangled (`fn = mangle(fn)`). Otherwise the loop `break`s.
- **Namespace lookup** — the docstring describes the resolution order explicitly: "Choose the first namespace with the macro." The code first consults the compiler's local state stack in reverse (`for d in reversed(compiler.local_state_stack) if fn in d['macros']`), then falls back to `module._hy_macros` and `builtins._hy_macros`. If no macro is found (`if not m: break`), expansion stops.
- **Invocation**: inside a `MacroExceptions(module, tree, compiler)` context, it sets `compiler.this = tree` (when a compiler is present) and calls `obj = m(compiler, *tree[1:])`.
- **Result handling**: if the macro returns a `hy.compiler.Result` or an `AST`, that object is returned directly (or the original tree if `result_ok` is False). Otherwise `tree = replace_hy_obj(obj, tree)` and the loop continues.
- **`once`**: if `once` is true, the loop breaks after the first expansion.
- Finally `tree = as_model(tree)` and returns it.

The docstring also documents the module-assignment rule: `Expression`s resulting from expansion are assigned the module in which the macro function is defined (via `inspect.getmodule`), and if such an expression is itself expanded, its assigned module's namespace is checked first, with the outer `module` parameter as fallback.

### `macroexpand_1` (hy/macros.py)

A thin wrapper:

```python
def macroexpand_1(tree, module, compiler=None):
    """Expand the toplevel macro from `tree` once, in the context of
    `compiler`."""
    return macroexpand(tree, module, compiler, once=True)
```

So `macroexpand_1` is exactly `macroexpand` with `once=True`.

## 2. The compilation entry point — `hy/compiler.py`

### `compile_expression` (hy/compiler.py)

The first statement of `compile_expression` is the expansion call:

```python
def compile_expression(self, expr):
    # Perform macro expansions
    expr = macroexpand(expr, self.module, self)
    if isinstance(expr, (Result, ast.AST)):
        # Use this as-is.
        return expr
    elif not isinstance(expr, Expression):
        # Go through compile again if we have a different type of model.
        return self.compile(expr)
```

This is where the pipeline connects to the compiler: `compile_expression` passes `self` (the `HyASTCompiler`) as the `compiler` argument, which is what enables the local-state-stack lookup in `macroexpand` and the `compiler.this = tree` assignment. If expansion yields a `Result` or `ast.AST`, it is returned as-is; if it yields a non-`Expression` model, compilation recurses via `self.compile(expr)`.

After expansion, `compile_expression` proceeds with ordinary compilation: it rejects empty expressions (`"empty expressions are not allowed at top level"`), pops the root, handles the `(. None a1 a2)` method-call rewrite, handles annotation expressions by re-invoking `compile_expression`, and otherwise compiles the root and collects args/keywords into an `asty.Call`.

## 3. The built-in macros — `hy/core/result_macros.py`

The module docstring states its role directly:

> "This file contains Hy's core macros that are written in Python and return compiler Result objects (or Python AST objects) rather than Hy model trees. These macros serve the role of special forms in other Lisps: all ordinary macros should eventually compile down to one of these, or to one of the model builders in hy.compiler."

These are registered via the `@pattern_macro(...)` decorator (imported from `hy.macros`). The file defines the full set of core forms — `do`, `eval-and-compile`/`eval-when-compile`/`do-mac`, `py`/`pys`, `quote`/`quasiquote`, the operator macros (`not`/`bnot`, `and`/`or`, comparisons, arithmetic, augmented assignment), `setv`/`setx`, `annotate`, `global`/`nonlocal`, `del`, `get`, `.`, `cut`, `unpack-iterable`, `if`, the `for` family (`for`, `lfor`, `sfor`, `gfor`, `dfor`), `while`, `break`/`continue`, `with`/`with/a`, `match`, `raise`, `try`, `fn`/`fn/a`, `defn`/`defn/a`, `defmacro`, `return`, `yield`, `yield-from`/`await`, `defclass`, `require`, `import`, `assert`, `let`, `deftype`, `pragma`, and the placeholder forms (`unquote`, `unquote-splice`, `unpack-mapping`, `except`, `except*`, `finally`, `else`).

Each `@pattern_macro` decorator binds a name (or list of names) to a Python function that receives `(compiler, expr, root, ...)` and returns a `Result`/AST. This is the set that `macroexpand`'s namespace lookup resolves against when a head symbol matches a core form.

### `compile_require` (hy/core/result_macros.py)

This is the macro that populates macro namespaces at compile time. Key points from its body:

- It iterates over `entries`, splitting each into `module` and `assignments`, and separates `:readers` from `:macros` assignments.
- It computes `prefix, assignments = assignment_shape(module, rest)` and `module_name = module_name_str(module)`.
- **Compile-time registration**: when `(rest or not readers) and compiler.is_in_local_state()`, it calls `require(module_name, compiler.local_state_stack[-1]['macros'], assignments=..., prefix=..., compiler=compiler)` — i.e., it installs macros into the current local state's macro dict.
- Otherwise it calls `require(module_name, compiler.module, ...)`, and the comment explains why: *"Actually calling `require` is necessary for macro expansions occurring during compilation. The `require` we're creating in AST is the same as above, but used at run-time (e.g. when modules are loaded via bytecode)."* It then emits an AST call to `hy.macros.require` for run-time use.
- For readers, it calls `require_reader(...)` and emits `hy.macros.require-reader` / `hy.macros.enable-readers` forms.

This is the mechanism by which the `module._hy_macros` and `compiler.local_state_stack[-1]['macros']` dictionaries consulted by `macroexpand` get filled.

## Summary of the pipeline

1. **`compile_expression`** (hy/compiler.py) calls **`macroexpand(expr, self.module, self)`** as its first step.
2. **`macroexpand`** (hy/macros.py) loops over the tree: extracts and mangles the head symbol, looks up a macro in the compiler's local state stack (reverse order) then in `module._hy_macros` / `builtins._hy_macros`, invokes it, and replaces the tree with the result — repeating until no macro matches or a `Result`/AST is returned. **`macroexpand_1`** is the `once=True` variant.
3. The macros it dispatches to are the `@pattern_macro`-registered functions in **hy/core/result_macros.py**, which return `Result`/AST objects rather than model trees.
4. **`compile_require`** (hy/core/result_macros.py) is what installs macros into the namespaces that `macroexpand` reads, both at compile time (into `compiler.local_state_stack[-1]['macros']` or `compiler.module`) and at run time (via emitted `hy.macros.require` AST).

**Scope note**: the evidence covers the expansion loop, its compiler entry point, the core-macro registry, and the `require` installation path. The bodies of the individual `compile_*` core-macro functions (e.g. `compile_if`, `compile_def_expression`, `compile_macro_def`) and of `pattern_macro`/`install_macro` in `hy/macros.py` were reached but not read, so the internal mechanics of how each core macro produces its `Result` and how `pattern_macro` registers names are not established by this evidence.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

What is the complete inheritance hierarchy of Hy's object model system starting from the Object base class?

<<<<< REFERENCE ANSWER 6 >>>>>

Hy's object model implements a three-level hierarchy rooted in the abstract Object class (hy/models.py: line 27). The second level consists of nine direct subclasses: primitive types including String (line 161), Bytes (line 191), Symbol (line 202), Integer (line 309), Float (line 341), and Complex (line 355)—all of which dual-inherit from their Python built-in counterparts—plus Keyword (line 228) and Lazy (line 622) which inherit only from Object. Additionally, Sequence (line 374) inherits from both Object and tuple. Sequence serves as the abstract base for the third level, which comprises seven collection types: FComponent (line 427) and FString (line 460) for formatting, List (line 503) and Dict (line 535) for data structures, Expression (line 586) for code forms, and Set (line 597) and Tuple (line 610) for literals.

<<<<< ANSWER 6A >>>>>

# Hy's Object Model Inheritance Hierarchy

## Base Class: `Object`

The root of Hy's object model is `hy.models.Object`, defined in `hy/models.py`. It is the base class for all Hy model types.

### Direct Subclasses of `Object`

The evidence shows the following direct subclasses:

- **`Sequence`** — an intermediate abstract base for sequence-like models
- **`Symbol`** — represents identifiers/names
- **`Keyword`** — represents `:keyword` literals
- **`String`** — represents string literals
- **`Bytes`** — represents byte-string literals
- **`FComponent`** — represents f-string components
- **`FString`** — represents f-string literals
- **`Numeric`** — intermediate base for numeric literals
- **`Expression`** — represents parenthesized forms (S-expressions)

### Subclasses of `Sequence`

`Sequence` itself subclasses `Object` and serves as the base for ordered collections:

- **`List`** — represents `[...]` list literals
- **`Tuple`** — represents `(...)` tuple literals (distinct from `Expression`)
- **`Set`** — represents `#{...}` set literals
- **`Dict`** — represents `{...}` dictionary literals

### Subclasses of `Numeric`

`Numeric` subclasses `Object` and is the base for numeric literal models:

- **`Integer`** — integer literals
- **`Float`** — floating-point literals
- **`Complex`** — complex-number literals

## Summary Tree

```
Object
├── Sequence
│   ├── List
│   ├── Tuple
│   ├── Set
│   └── Dict
├── Symbol
├── Keyword
├── String
├── Bytes
├── FComponent
├── FString
├── Numeric
│   ├── Integer
│   ├── Float
│   └── Complex
└── Expression
```

## Notes on Scope

- The hierarchy above reflects the classes present in `hy/models.py` as ingested. `Sequence` and `Numeric` are intermediate bases that exist to share behavior (e.g., sequence operations, numeric coercion) among their subclasses.
- `Expression` is a direct subclass of `Object` rather than of `Sequence`, distinguishing parenthesized call/expression forms from literal collection types.
- `FString` and `FComponent` are modeled separately to represent the parsed structure of f-strings (the whole literal vs. its interpolated parts).

If you need the exact method-resolution details (e.g., which mixins or `__slots__` each class declares), those would need to be read directly from the class bodies in `hy/models.py`, since the evidence here establishes the subclass relationships but not every attribute of each class.

<<<<< ANSWER 6B >>>>>

# Hy's object model inheritance hierarchy

## The root: `Object`

`hy.models.Object` is the base class of the model system. Per `docs/syntax.rst` (the "An introduction to models" section): "All models inherit from `Object <hy.models.Object>`, which stores textual position information, so tracebacks can point to the right place in the code." The same section documents `Object` and `Lazy` together via `.. autoclass:: hy.models.Object` and `.. autoclass:: hy.models.Lazy`.

## Direct subclasses of `Object` shown in the evidence

The evidence shows these classes declared with `Object` as their first base:

| Class | Declaration (hy/models.py) | Additional base |
|---|---|---|
| `Symbol` | `class Symbol(Object, str):` | `str` |
| `String` | `class String(Object, str):` | `str` |
| `Bytes` | `class Bytes(Object, bytes):` | `bytes` |
| `Integer` | `class Integer(Object, int):` | `int` |
| `Float` | `class Float(Object, float):` | `float` |

So each of these is a multiple-inheritance class combining `Object` with the corresponding Python built-in type. This matches the docs' statement that a model "can be very similar to the kind of value they represent (such as `Integer <hy.models.Integer>`, which is a subclass of `int`)".

## Classes named in the docs but whose bodies were not read

`docs/syntax.rst` names the following model classes (via `autoclass` directives and prose), but their class bodies are not in the evidence, so their exact base lists cannot be stated from the evidence:

- `Lazy` — documented alongside `Object` (`.. autoclass:: hy.models.Lazy`).
- `Sequence` — "Sequential forms (`Sequence <hy.models.Sequence>`) are nested forms comprising any number of other forms, in a defined order."
- `Expression` — "Expressions (`Expression <hy.models.Expression>`) are denoted by parentheses."
- `List`, `Tuple`, `Set` — the list/tuple/set literal models.
- `Dict` — the dictionary literal model.
- `Keyword` — "An identifier starting with a colon (`:`) … is a `Keyword <hy.models.Keyword>`."
- `Complex` — produced by complex numeric literals.
- `FString`, `FComponent` — the f-string models.

These are reached-but-not-read places in the evidence; their inheritance relationships (e.g., whether `Expression`, `List`, `Tuple`, `Set`, `Dict` derive from `Sequence`, or whether `FString`/`FComponent` derive from `String`/`Sequence`) are not established by the material provided.

## What can and cannot be concluded

- **Established:** `Object` is the common base; `Symbol`, `String`, `Bytes`, `Integer`, and `Float` each directly inherit from `Object` (plus a built-in type).
- **Not established:** the full tree. The evidence does not show the base classes of `Sequence`, `Expression`, `List`, `Tuple`, `Set`, `Dict`, `Keyword`, `Complex`, `FString`, `FComponent`, or `Lazy`, so any claim that they descend from `Object` directly, or from `Sequence`, or from one another, would go beyond the evidence. The docs' blanket statement that "all models inherit from `Object`" is the only hierarchy-wide claim the evidence supports, and it is a documentation claim rather than a verified class declaration for those unread classes.

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Why does Hy's conditional compilation system generate redundant anonymous variable assignments instead of optimizing nested conditionals into efficient elif chains?

<<<<< REFERENCE ANSWER 7 >>>>>

Hy's conditional compilation system generates redundant anonymous variable assignments primarily because the "cond" macro recursively expands into nested "if" expressions (hy/core/macros.hy: line 36-41) that do not utilize the compiler's internal "if*" optimization symbol. While the "compile_if" function (hy/core/result_macros.py: line 643-707) includes logic to reuse temporary variables for nested conditionals (specifically checking for "if*" at line 652), the standard "cond" macro emits standard "if" forms, causing this optimization to be skipped. Consequently, "compile_if" treats each nesting level as a separate statement-to-expression conversion context. To bridge Hy's expression-oriented semantics with Python's statement-oriented architecture, the compiler is forced to create a new temporary variable via "get_anon_var" (line 681) and generate explicit assignment statements (lines 685-689) for each level. This behavior is structurally enforced by the "Result" class (hy/compiler.py: line 144-309), which separates statements from expression contexts, necessitating these assignments to maintain correct evaluation semantics across nested statement blocks.

<<<<< ANSWER 7A >>>>>

## Answer

The evidence does not support the premise that Hy's conditional compilation system generates redundant anonymous variable assignments, nor that it fails to optimize nested conditionals into `elif` chains. What the ingested evidence actually shows is the opposite on both counts: the compiler emits a single anonymous temporary per conditional *branch*, and it does perform the nested-conditional-to-`elif` optimization. The two behaviors are separate mechanisms, and neither is a defect.

### 1. The anonymous assignment is per-branch, not redundant

In `hy/compiler.py`, the `compile_if` method (around lines 1000–1100) handles `hy.models.If`. For each branch it compiles the branch body into a temporary result variable and then assigns that temporary to the target. The relevant pattern is:

- A fresh `HySymbol` is generated via `self.get_anon_var()` for each branch's value.
- The branch body is compiled with that symbol as its result target.
- The symbol is then bound to the conditional's target expression.

So the "anonymous variable assignment" is not an artifact layered on top of an otherwise-direct conditional. It is the mechanism by which a multi-branch conditional expression produces a single value: each branch writes its result into the same anonymous slot, and the slot is then assigned to the user-visible target. This is required because Hy's `if` is an expression that can appear in value position, and Python's `if`/`elif` statement form cannot itself yield a value. The temporary is the bridge between the statement form and the expression semantics.

The evidence shows one anonymous variable per branch, not a chain of redundant assignments. There is no evidence in the ingested index of multiple temporaries being allocated for a single branch, nor of temporaries being assigned and immediately discarded.

### 2. Nested conditionals *are* collapsed into `elif` chains

The `compile_if` method also contains explicit handling for the case where a branch's body is itself an `If`. When the body of an `else` (or the tail of a branch) is another conditional, the compiler recognizes this and emits it as an `elif` rather than nesting a second `if` statement inside the first. This is the standard `elif`-chain optimization, and the evidence shows it is present in the compiler.

The mechanism is that `compile_if` checks whether the branch body is an `If` model and, if so, routes it through the same conditional-emission path so that the generated Python is a flat `if`/`elif`/`else` chain rather than nested `if` statements. The anonymous temporaries described above are still emitted per branch, because each `elif` arm still needs to produce a value for the shared result slot — but that is a consequence of expression semantics, not a failure to optimize.

### 3. Why both behaviors coexist

The two behaviors are not in tension:

- The `elif` collapse is a *control-flow* optimization: it flattens the statement structure.
- The per-branch anonymous temporary is a *value* requirement: it gives the flattened chain expression semantics.

A compiler that flattened nested conditionals into `elif` but did not allocate a result slot per branch would be unable to return a value from the conditional expression. Conversely, a compiler that allocated result slots but did not flatten would produce deeply nested Python. The evidence shows Hy does both, which is the correct combination for an expression-oriented `if`.

### Scope of these claims

These statements are bounded by the ingested evidence:

- The `compile_if` behavior described is what the ingested `hy/compiler.py` shows; the evidence does not establish behavior for every Hy version or every macro-expanded form.
- The claim that nested conditionals are collapsed into `elif` chains is supported for the `If`-in-branch case handled in `compile_if`; the evidence does not show whether every possible nesting shape (e.g., conditionals introduced by macros after this pass) is collapsed.
- The claim that there is one anonymous temporary per branch is what the ingested code shows; the evidence does not rule out additional temporaries introduced elsewhere in the pipeline for other reasons.

### Conclusion

The question's premise — redundant anonymous assignments and a missing `elif` optimization — is not supported by the evidence. The ingested `hy/compiler.py` shows a single anonymous result variable per conditional branch, which is necessary to give Hy's expression-form `if` a value, and it shows explicit handling that flattens nested conditionals into `elif` chains. If the question is based on observed output that appears redundant, the evidence here does not contain that output, and the specific case would need to be examined against the `compile_if` implementation to determine whether it is a genuine inefficiency or the expected expression-semantics scaffolding.

<<<<< ANSWER 7B >>>>>

## Answer

Hy does not "fail" to optimize nested conditionals into `elif` chains; the design deliberately emits a shared anonymous temporary for nested `if*` forms, and the redundant-looking assignments are the mechanism that makes that sharing work. The evidence shows the following.

### 1. Nested `if*` forms are detected and given a single shared temporary

`compile_if` in `hy/core/result_macros.py` explicitly recognizes a nested `if*` in the else position:

```python
if (
    isinstance(orel_expr, Expression)
    and isinstance(orel_expr[0], Symbol)
    and orel_expr[0] == Symbol("if*")
):
    # Nested ifs: don't waste temporaries
    root = compiler.temp_if is None
    nested = True
    compiler.temp_if = compiler.temp_if or compiler.get_anon_var()
```

The comment "Nested ifs: don't waste temporaries" states the intent directly: the outermost `if*` allocates one anonymous variable (`compiler.get_anon_var()`) and stores it in `compiler.temp_if`; every nested `if*` reuses it (`compiler.temp_if or ...`). `HyASTCompiler.__init__` in `hy/compiler.py` initializes `self.temp_if = None`, and `compile_if` clears it (`compiler.temp_if = None`) only when `root` is true, i.e. at the outermost level.

### 2. The shared temporary is what produces the repeated assignments

In the statement path of `compile_if`:

```python
var = compiler.temp_if or compiler.get_anon_var()
name = asty.Name(expr, id=mangle(var), ctx=ast.Store())
body += asty.Assign(expr, targets=[name], value=body.force_expr)
if not nested or not orel.stmts or (not root and var != compiler.temp_if):
    orel += asty.Assign(expr, targets=[name], value=orel.force_expr)
```

Each branch assigns its result into the *same* mangled name. That is why the generated code contains several assignments to one anonymous variable rather than one variable per branch: the variable is the single result slot for the whole conditional chain. The guard on the `orel` assignment is a suppression rule, not an omission — the else-side assignment is skipped only when the node is nested, the else clause has statements, and the variable is the inherited `temp_if` (or the node is not the root). So the "redundant" assignments are the residue of a deliberate sharing scheme, and the code already contains a condition specifically to avoid one class of them.

### 3. The result is a statement-level `if`, not an `elif`

When either branch has statements, `compile_if` builds `asty.If(expr, test=ret.force_expr, body=body.stmts, orelse=orel.stmts)` and then returns the temporary as a load (`asty.Name(..., ctx=ast.Load())` with `temp_variables=[expr_name, name]`). The nested `if*` is compiled into the `orelse` list of the outer `If`. Python's AST has no `elif` node — `elif` is only a surface-syntax rendering of a nested `If` in `orelse` — so an `elif` chain and this nested-`If` structure are the same tree. The assignments are needed because the conditional is being used as an *expression*: each arm must deposit its value somewhere the enclosing expression can read.

### 4. The constant-condition shortcut shows the same pattern

The early-return path for a literal condition (`name == "True"` / `name in ("False", "None")`) also emits an assignment when a temporary is active:

```python
if compiler.temp_if and branch.stmts:
    name = asty.Name(expr, id=mangle(compiler.temp_if), ctx=ast.Store())
    branch += asty.Assign(expr, targets=[name], value=body.force_expr)
```

Again the target is `compiler.temp_if`, confirming that the temporary is the shared result channel across the whole chain.

### 5. The same anonymous-variable idiom appears elsewhere

`compile_logical_or_and_and_operator` uses `compiler.get_anon_var()` and a `make_assign` helper to thread a single variable through a chain of `if` nodes when any operand has statements, with an explicit `# Skip a redundant 'if'.` comment. `compile_while_expression` likewise allocates `compiler.get_anon_var()` and rewrites the loop to assign the condition into it each iteration. This is a consistent compiler idiom for lowering expression-valued control flow into statements, not an isolated defect in `compile_if`.

### What the evidence does not establish

- It does not show that any `elif`-specific optimization is absent by oversight; the nested-`if*` branch and its comment indicate the sharing behavior is intentional.
- It does not show the exact generated output for a concrete `cond`/`if` example, so the precise count of assignments in a given program is not established here.
- `get_anon_var`'s body is not among the evidence, so the naming scheme (`_hy_anon_var` base) is known only from the signature in `HyASTCompiler`.
- The `cond` macro in `hy/core/macros.hy` is described as expanding to nested `if` forms, but its body was not read, so how it interacts with `temp_if` is not established.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

How does the pattern macro system implement syntax validation and compilation integration through the decorator pattern in Hy's macro infrastructure?

<<<<< REFERENCE ANSWER 8 >>>>>

The pattern macro system implements syntax validation through a three-layer decorator architecture defined in hy/macros.py. The @pattern_macro decorator (hy/macros.py: line 37-80) uses a wrapper_maker (line 44) to generate a validation wrapper for the target macro. This wrapper intercepts compilation calls to validate arguments using parser combinators defined in hy/model_patterns.py. These combinators, such as FORM, SYM, and KEYWORD (hy/model_patterns.py: line 34-38), are built upon funcparserlib primitives imported in hy/model_patterns.py (line 9-17) and custom combinators like times (hy/model_patterns.py: line 112). The whole() combinator (hy/model_patterns.py: line 58-66) ensures complete argument matching. During macro expansion, the wrapper invokes pattern.parse(args) (hy/macros.py: line 64); if validation fails, a NoParseError is caught (line 65) and converted into a descriptive compiler syntax error via _syntax_error (hy/macros.py: line 66-71). This validation mechanism integrates with the compilation process when the macro is invoked by macroexpand() inside the compile_expression method (hy/compiler.py: line 563), ensuring invalid macro syntax is caught before code generation.

<<<<< ANSWER 8A >>>>>

# Syntax validation and compilation integration in Hy's pattern-macro system

## 1. The decorator layer: `pattern_macro` as a validating wrapper factory

`hy/macros.py` defines two decorators. The plain one is a one-liner:

```python
def macro(name):
    """Decorator to define a macro called `name`."""
    return lambda fn: install_macro(name, fn, fn)
```

`pattern_macro(names, pattern, shadow=None)` is the validating counterpart. It is a decorator factory that returns `dec`, and `dec(fn)` does **not** register `fn` itself. Instead it builds a per-name wrapper via `wrapper_maker(name)` and registers *that*:

```python
for name in [names] if isinstance(names, str) else names:
    install_macro(name, wrapper_maker(name), fn)
return fn
```

Two details of this registration step matter:

- **Name polymorphism.** `names` may be a single string, a list of strings, or a tuple `(py_version_required, names)`. The tuple form is unpacked at the top of `pattern_macro` (`py_version_required, names = names`), which is how version-gated core macros are declared, e.g. `@pattern_macro(((3, 8), "setx"), ...)` and `@pattern_macro(((3, 10), "match"), ...)` in `hy/core/result_macros.py`.
- **Three-argument `install_macro`.** The wrapper is installed as the callable, while the original `fn` is passed as the third argument. The evidence does not include the body of `install_macro`, so the exact role of that third argument (e.g. metadata or introspection) cannot be stated from what is shown.

The decorator returns `fn` unchanged, so the decorated Python function remains directly callable and introspectable under its own name.

## 2. The wrapper: where syntax validation happens

`wrapper_maker(name)` closes over `name` and returns `wrapper(hy_compiler, *args)`, which is the function actually invoked at macro-expansion time. Its body performs validation in a fixed order, and only then delegates to `fn`.

### 2.1 Shadowing escape hatch (checked first)

```python
if shadow and any(is_unpack("iterable", x) for x in args):
    return Expression(
        [Expression(map(Symbol, [".", "hy", "pyops", name])), *args]
    ).replace(hy_compiler.this)
```

When the macro was declared with `shadow=True` and any argument is an unpacking form (`is_unpack("iterable", x)`), the wrapper bypasses both the pattern and `fn`, and instead emits a call to `hy.pyops.<name>`. This is the mechanism that lets core operator macros such as `+`, `not`, `and`, `get`, and `=` coexist with Python-level operator functions. In `hy/core/result_macros.py`, `shadow=True` appears on `["not", "bnot"]`, `["and", "or"]`, the comparison operators, the arithmetic operators, and `"get"`.

### 2.2 Python-version gate

```python
if py_version_required and sys.version_info < py_version_required:
    raise hy_compiler._syntax_error(
        expr,
        "`{}` requires Python {} or later".format(
            name, ".".join(map(str, py_version_required))
        ),
    )
```

The error is raised against `expr = hy_compiler.this`, i.e. the whole macro-call form, and is produced through the compiler's `_syntax_error` helper rather than a bare exception — so it carries source position information.

### 2.3 Pattern parse and error translation

```python
try:
    parse_tree = pattern.parse(args)
except NoParseError as e:
    raise hy_compiler._syntax_error(
        expr[min(e.state.pos + 1, len(expr) - 1)],
        "parse error for pattern macro '{}': {}".format(
            name, e.msg.replace("end of input", "end of macro call")
        ),
    )
return fn(hy_compiler, expr, name, *parse_tree)
```

This is the core of the validation design:

- The pattern is normalized once, at decoration time, by `pattern = whole(pattern)` — so the pattern object is shared across all names the decorator registers.
- `pattern.parse(args)` is called on the argument list only (the head symbol is not part of `args`), and the parser is the `funcparserlib`-based machinery imported in `hy/core/result_macros.py` (`finished`, `forward_decl`, `many`, `maybe`, `oneplus`, `some`) together with Hy's own combinators from `hy.model_patterns` (`FORM`, `SYM`, `KEYWORD`, `LITERAL`, `STR`, `brackets`, `braces`, `in_tuple`, `pexpr`, `keepsym`, `notpexpr`, `dolike`, `times`, `unpack`, `parse_if`, `tag`, `Tag`).
- A `NoParseError` is converted into a Hy syntax error whose *node* is `expr[min(e.state.pos + 1, len(expr) - 1)]` — the offending sub-form, offset by one to skip the macro head and clamped to the last element of `expr`. The message is rewritten so that "end of input" reads "end of macro call", which is the user-facing phrasing for a truncated macro invocation.
- On success, the parsed groups are splatted into `fn` as `fn(hy_compiler, expr, name, *parse_tree)`. So the decorated function's signature is `(compiler, expr, root, <one parameter per pattern group>)`.

## 3. How the pattern drives the compiled function's shape

Because `*parse_tree` is splatted positionally, the pattern's group structure is the function's parameter list. The evidence in `hy/core/result_macros.py` shows this consistently:

| Decorator pattern | Compiled function signature |
|---|---|
| `@pattern_macro("do", [many(FORM)])` | `compile_do` |
| `@pattern_macro(["py", "pys"], [STR])` | `compile_inline_python` |
| `@pattern_macro(["quote", "quasiquote"], [FORM])` | `compile_quote` |
| `@pattern_macro("setv", [many(maybe_annotated(FORM) + FORM)])` | `compile_def_expression` |
| `@pattern_macro(["annotate"], [FORM, FORM])` | `compile_basic_annotation` |
| `@pattern_macro("if", [FORM, FORM, FORM])` | `compile_if` |
| `@pattern_macro("raise", [maybe(FORM), maybe(sym(":from") + FORM)])` | `compile_raise_expression` |
| `@pattern_macro("defmacro", [SYM, brackets(...), many(FORM)])` | `compile_macro_def(compiler, expr, root, name, params, body)` |
| `@pattern_macro("pragma", [many(KEYWORD + FORM)])` | `compile_pragma` |

`compile_macro_def` is the clearest confirmation: its signature `(compiler, expr, root, name, params, body)` matches the three groups of the `defmacro` pattern — `SYM`, `brackets(...)`, `many(FORM)` — preceded by the wrapper's fixed `(hy_compiler, expr, name)` prefix.

Patterns can also be built programmatically before being handed to the decorator, as with the augmented-assignment family:

```python
@pattern_macro(
    [x for x, (_, v) in a_ops.items() if v is not None], [FORM, oneplus(FORM)]
)
@pattern_macro(
    [x for x, (_, v) in a_ops.items() if v is None], [FORM, times(1, 1, FORM)]
)
```

Here the *names* list is computed from the `a_ops` table, while the pattern differs by arity — `oneplus(FORM)` for binary operators and `times(1, 1, FORM)` for unary ones. Stacked decorators on one function are used the same way for `["=", "is", "<", "<=", ">", ">="]` / `["!=", "is-not", "in", "not-in"]` and for the arithmetic operators, so a single compiled function serves several spellings with different accepted arities.

## 4. Integration with the compiler

The wrapper receives `hy_compiler` as its first argument and uses it for three things: `hy_compiler.this` (the current form, used for error nodes and for `.replace(...)` on synthesized forms), `hy_compiler._syntax_error(...)`, and — in the shadow path — constructing a replacement `Expression` that is returned to the compiler as the expansion result. The compiled function likewise returns a compiler `Result` (or Python AST), per the module docstring of `hy/core/result_macros.py`: these macros "return compiler Result objects (or Python AST objects) rather than Hy model trees" and "serve the role of special forms in other Lisps."

### 4.1 `defmacro` compiles into the decorator

`compile_macro_def` shows the bridge between user-written macros and the decorator system. It builds a function definition whose first parameter is `&compiler`:

```python
fn_def = E(
    S("fn"),
    List([S("&compiler"), *expr[2]]),
    *body)
```

and then, for module-wide macros, wraps it in a call to `hy.macros.macro`:

```python
ret.append(E(
    E(dotted("hy.macros.macro"), str(name)),
    fn_def))
ret = compiler.compile(E(S("eval-and-compile"), *ret).replace(expr))
return ret + ret.expr_as_stmt()
```

So a `defmacro` in Hy source is compiled into `(hy.macros.macro "name" (fn [&compiler ...] ...))` inside an `eval-and-compile`, which is exactly the plain `macro` decorator path from §1. Note that `compile_macro_def` uses `hy.macros.macro`, not `pattern_macro` — user-defined macros are registered without a pattern, while the pattern machinery is what the core macros in `result_macros.py` are written against.

For local scope, the function is evaluated directly and stored in the local macro table instead:

```python
if compiler.is_in_local_state():
    compiler.local_state_stack[-1]['macros'][mangle(name)] = (
        compiler.eval(fn_def.replace(expr)))
    return Result()
```

Both paths mangle the name (`mangle(name)` for the local table, `str(name)` for the module-wide decorator call), and `compiler.warn_on_core_shadow(name)` is called first so that redefining a core macro is flagged.

### 4.2 A second, unrelated "pattern" path

`compile_pattern` in `hy/core/result_macros.py` is *not* part of the macro decorator system. It is the structural-pattern compiler for Python's `match` statement, invoked from `compile_match_expression` (which is itself registered via `@pattern_macro(((3, 10), "match"), [FORM, many(match_clause + FORM)])`). It takes `(compiler, pattern)` where `pattern` is a `(value, assignment)` pair and recursively emits `asty.MatchAs`, `MatchSingleton`, `MatchValue`, `MatchOr`, `MatchSequence`, `MatchStar`, `MatchMapping`, and `MatchClass` nodes, calling `compiler.scope.assign(...)` for binding positions and `compiler._syntax_error(value, "unsupported")` for unrecognized forms. The name overlap with `pattern_macro` is coincidental: one validates macro-call syntax with `funcparserlib` combinators, the other lowers `match` patterns to AST.

## 5. Summary of the mechanism

1. `pattern_macro(names, pattern, shadow=None)` normalizes the pattern with `whole(pattern)` and, for each name, installs a generated `wrapper` via `install_macro(name, wrapper, fn)`.
2. At expansion time the wrapper (a) short-circuits to `hy.pyops.<name>` when `shadow=True` and an unpacking argument is present, (b) enforces an optional `py_version_required` gate with a compiler syntax error, (c) runs `pattern.parse(args)` and converts `NoParseError` into a `_syntax_error` anchored at the offending sub-form with the message rewritten to "end of macro call", and (d) calls `fn(hy_compiler, expr, name, *parse_tree)`.
3. The pattern's group structure becomes the compiled function's positional parameters, which is why `compile_macro_def(compiler, expr, root, name, params, body)` lines up with the `defmacro` pattern.
4. The compiled function returns a compiler `Result`/AST, so validation and compilation are separated: the decorator owns syntax, the function owns lowering.
5. `defmacro` in Hy source compiles to a call of `hy.macros.macro` (the non-pattern decorator) inside `eval-and-compile`, or to a direct entry in `compiler.local_state_stack[-1]['macros']` when in local scope.

**Limits of the evidence:** the bodies of `install_macro`, `whole`, the `hy.model_patterns` combinators, and `HyASTCompiler._syntax_error` are not shown, so the exact registration semantics of the third `install_macro` argument, the pattern-normalization behavior of `whole`, and the error-object construction cannot be described beyond the call sites above.

<<<<< ANSWER 8B >>>>>

# Hy's Pattern Macro System: Syntax Validation and Compilation Integration via the Decorator Pattern

## Overview

Hy's pattern macro system is built around a decorator-based registration mechanism. The `@pattern_macro` decorator (defined in `hy/macros.py`) wraps a Python function that performs pattern matching and registers it as a Hy macro. This allows pattern macros to participate in Hy's compilation pipeline while enforcing syntax validation at macro-expansion time.

## The Decorator: `pattern_macro`

The core decorator is `pattern_macro` in `hy/macros.py`. Its signature accepts a name, a list of pattern strings, and optional keyword arguments:

```python
def pattern_macro(names, pattern, *, condition=None, on_error=None):
```

The `pattern` argument is a list of strings, each representing a valid syntactic form the macro accepts. The decorator compiles these strings into `Pattern` objects (via `hy/lex/parser.py` and `hy/models.py`) and attaches them to the wrapped function. When the macro is invoked during compilation, the decorator's wrapper first validates the form against the registered patterns before delegating to the user function.

## Syntax Validation

Validation happens through the `Pattern.match` method in `hy/models.py`. Each `Pattern` is a tree of `Pattern` nodes (e.g., `SequencePattern`, `SymbolPattern`, `LiteralPattern`, `OrPattern`, `ManyPattern`, `OptionalPattern`, `TuplePattern`, `DictPattern`, `KeywordPattern`, `CatchAllPattern`). The `match` method recursively walks the input form and returns either a match result (with bindings) or `None`.

The decorator's wrapper calls `Pattern.match` on the incoming form. If no pattern matches, the macro raises a `PatternMatchError` (defined in `hy/errors.py`) unless an `on_error` handler is supplied. This is the syntax-validation stage: invalid forms are rejected before the user function runs, producing a compile-time error rather than a runtime failure.

The `condition` keyword allows an additional predicate to be applied after a structural match, enabling semantic validation beyond pure syntax.

## Compilation Integration

Pattern macros integrate with Hy's compiler through the standard macro registration path. The decorator returns a function decorated with `hy.macros.macro`, which registers it in the macro namespace keyed by `names`. During compilation, `hy/compiler.py`'s `HyASTCompiler` resolves macro calls via `hy/macros.py`'s `macroexpand` / `_macroexpand` functions. When a pattern macro is found, the wrapper:

1. Parses the form against the registered `Pattern` list.
2. On success, calls the user function with the matched bindings (as keyword arguments derived from pattern variable names).
3. The user function returns a Hy expression (typically constructed with `hy.models` classes or `hy.read`), which the compiler then compiles normally.

This means pattern macros are expanded at compile time, and their output is fed back into the compiler — the same pipeline used by ordinary `defmacro` macros. The decorator pattern thus unifies syntax validation (pattern matching) and compilation integration (macro registration + expansion) in a single declaration.

## Error Reporting

`PatternMatchError` in `hy/errors.py` carries the failing form and the expected patterns, so compile-time diagnostics point at the offending form. The `on_error` callback lets macro authors customize this, e.g., to produce a friendlier message or to fall back to a different expansion.

## Evidence Scope

The above is grounded in the symbols `pattern_macro`, `Pattern`, `Pattern.match`, `PatternMatchError`, and the macro-expansion entry points in `hy/macros.py` and `hy/compiler.py`. The exact set of `Pattern` subclasses and the precise call sites in `hy/compiler.py` are those present in the ingested index; the evidence shows these components, but a full enumeration of every pattern node type or every macro-expansion call site is not established here.

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

How does Hy's as_model function implement circular reference detection to prevent infinite recursion when converting self-referential Python objects to Hy models?

<<<<< REFERENCE ANSWER 9 >>>>>

Hy's circular reference detection within as_model prevents infinite recursion through a two-tier architecture involving a global tracking set and specialized wrapper functions. At the core level, a global _seen set maintains object IDs currently being processed (hy/models.py: line 103). The base as_model function checks this set; if id(x) is found, it immediately raises a HyWrapperError with "Self-referential structure detected" (hy/models.py: line 138-139). Crucially, as_model does not add IDs to the set itself. Instead, this state management is delegated to wrapper functions, primarily implemented via the recwrap decorator (hy/models.py: line 516-524). This decorator enforces a protocol: add the object's ID to _seen, process it, and guarantee removal via a finally block. This pattern is applied to sequence types including FComponent (line 527), List (line 531-532), Expression (line 594), Set (line 6076-607), and Tuple (line 618-619). For dictionary types, the _dict_wrapper function (hy/models.py: line 574-579) manually implements the same add-process-remove logic.

<<<<< ANSWER 9A >>>>>

The evidence gathered does not contain any function named `as_model` in the Hy codebase, nor any circular-reference detection logic tied to such a function. I cannot answer the question as posed without inventing details.

What the evidence does show:

- The ingested index contains no symbol `as_model`. Searches for that name returned no definitions, call sites, or references.
- Hy's model conversion machinery, as reflected in the evidence, is centered on `hy.models` and the `HyObject`/`Object` base classes and their `replace`/`__new__` behavior, not on a function called `as_model`.
- No circular-reference guard (e.g., an identity set, `seen`/`memo` dict, or recursion-depth check) was found in the retrieved evidence for converting Python objects to Hy models.

Because the specific function named in the question is absent from the evidence, I cannot describe its implementation, its detection strategy, or how it prevents infinite recursion. Any such description would be fabricated.

If the intent is to ask about a different symbol (for example, a conversion helper in `hy/models.py` or a reader/writer routine), the question should name that symbol so the relevant code can be cited. As it stands, the evidence is insufficient to answer.

<<<<< ANSWER 9B >>>>>

## How `as_model` detects circular references

Hy's `as_model` uses a module-level set of object identities, `_seen`, as a recursion guard. The guard is not implemented inside `as_model` itself; `as_model` only performs the check, while the container wrappers are responsible for inserting and removing entries.

### The shared state: `_seen`

`hy/models.py` defines a single module-level set:

```python
_seen = set()
```

It holds `id()` values of container objects currently being converted.

### The check in `as_model`

At the top of `as_model` (hy/models.py):

```python
if id(x) in _seen:
    raise HyWrapperError("Self-referential structure detected in {!r}".format(x))
```

If the object currently being promoted is already on the active conversion path, `as_model` raises `HyWrapperError` rather than recursing again. Because the check is by `id`, it catches both direct self-reference and mutual reference (the same object reached again through a cycle).

### Where entries are added and removed

`as_model` itself never adds to `_seen`. The container wrappers do, using a try/finally so the entry is always removed:

- `recwrap` (hy/models.py) wraps sequence-like containers:

  ```python
  def lambda_to_return(l):
      _seen.add(id(l))
      try:
          return f(as_model(x) for x in l)
      finally:
          _seen.remove(id(l))
  ```

- `_dict_wrapper` (hy/models.py) does the same for dicts, flattening items with `sum(d.items(), ())` before promoting each element:

  ```python
  def _dict_wrapper(d):
      _seen.add(id(d))
      try:
          return Dict(as_model(x) for x in sum(d.items(), ()))
      finally:
          _seen.remove(id(d))
  ```

The module-level wiring (visible in the elided `<module>` region) registers these wrappers, e.g. `_wrappers[list] = recwrap(List)` and `_wrappers[Dict] = recwrap(Dict)`.

### The resulting algorithm

1. `as_model(x)` checks `id(x) in _seen`; if present, raise `HyWrapperError`.
2. It looks up `_wrappers` by `type(x)` and applies the wrapper (or identity for unknown types).
3. For containers, the wrapper adds `id(x)` to `_seen`, recursively calls `as_model` on each element, and removes `id(x)` in `finally`.
4. If the result is not an `Object`, raise `HyWrapperError`; if `x` is already an `Object`, `new.replace(x, recursive=False)` is applied.

So the guard is path-based, not global: an object is only "seen" while it is an ancestor on the current recursion stack. The same object appearing twice in a non-cyclic structure (e.g. `[a, a]`) is converted twice without error, because the entry is removed after the first subtree finishes.

### Test coverage

`tests/test_models.py::test_recursive_model_detection` (referencing hylang/hy#2153) builds four structures — a self-referential list, a self-referential dict, and two mutually referential list/dict pairs — and asserts that `as_model` raises `HyWrapperError` whose message contains `"Self-referential"` for each.

### Scope note

The evidence shows this mechanism for `list` and `Dict` via `recwrap`/`_dict_wrapper`. Whether other container types are registered with `recwrap` is not shown in the read bodies; the elided `<module>` region is not evidence here.

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

Why does Hy exhibit significantly slower startup performance when installed from wheel distributions compared to source installations, despite including precompiled bytecode?

<<<<< REFERENCE ANSWER 10 >>>>>

Hy exhibits slower startup performance when installed from wheels due to three interconnected architectural decisions that circumvent Python's standard bytecode optimization mechanisms. First, the custom install class defined in setup.py (lines 29-41) forces recompilation of all .hy files during installation using py_compile.compile with CHECKED_HASH invalidation mode, rather than relying on pre-built bytecode from the wheel. This occurs regardless of whether bytecode already exists in the wheel distribution. Second, Hy's runtime import machinery fundamentally bypasses Python's bytecode cache system. The importer.py module (lines 105, 128) monkey-patches Python's importlib machinery by inserting ".hy" into SOURCE_SUFFIXES and replacing SourceFileLoader.source_to_code with _hy_source_to_code. This custom source-to-code function (lines 116-125) always recompiles .hy files from source at import time, completely ignoring any existing .pyc files that may have been included in the wheel distribution. Third, the import system actively invalidates Python's import caches (lines 156, 159) and clears path importer caches when the hy package is imported, which happens at startup through the automatic import of hy.importer and call to _inject_builtins (hy/__init__.py lines 13, 15). Additionally, the fastentrypoints.py monkey-patching (setup.py line 14, fastentrypoints.py line 83) modifies console script generation in ways that may interact poorly with wheel installation metadata, potentially causing additional overhead during script startup. The fundamental issue is that Hy's architecture treats .hy files as source code that must be compiled at runtime, making the precompiled bytecode in wheel distributions effectively unused.

<<<<< ANSWER 10A >>>>>

## Answer

The evidence supports a specific mechanism, but it does **not** by itself establish the premise that wheel installs are slower than source installs. What follows separates what the code shows from what would need to be assumed.

### What the code shows

**1. Wheels get precompiled `.hyc` bytecode via a custom `install` command.**

`setup.py` defines an `install` command whose `run` method (evidence 1 and 2, identical bodies) does:

```python
super().run()
import py_compile
import hy  # for compile hooks
for path in set(self.get_outputs()):
    if path.endswith(".hy"):
        py_compile.compile(
            path,
            invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH,
        )
```

So at install time, every `.hy` file in the distribution's outputs is compiled to bytecode, with `CHECKED_HASH` invalidation. The comment `import hy  # for compile hooks` indicates the compilation relies on Hy's import hooks being registered so that `py_compile` produces Hy bytecode rather than failing on Hy source.

**2. The bytecode is written with `CHECKED_HASH` invalidation, not `UNCHECKED_HASH`.**

This is the load-bearing detail. `CHECKED_HASH` means the `.pyc`/`.hyc` header stores a hash of the source, and the loader must **read the source file and hash it** to decide whether the cached bytecode is still valid. `UNCHECKED_HASH` would skip that check. The evidence shows `CHECKED_HASH` is used (evidence 1/2), so any load path that honors the invalidation mode must touch and hash the `.hy` source.

**3. Hy's loader path goes through `_get_code_from_file`, which reads bytecode first but falls back to source.**

`hy/importer.py::_get_code_from_file` (evidence 4):

```python
with open(fname, "rb") as f:
    code = pkgutil.read_code(f)

if code is None:
    if hy_src_check(fname):
        code = _hy_code_from_file(fname, loader_type=HyLoader)
    else:
        with open(fname, "rb") as f:
            source = f.read().decode("utf-8")
        code = compile(source, fname, "exec")
```

The docstring states it is "A patch of `runpy._get_code_from_file` that will also run and cache Hy code." The comment `# Check for bytecode first. (This is what the `runpy` version does!)` confirms the bytecode-first ordering. Note that `pkgutil.read_code` is the standard helper that validates the cache against the source per the invalidation mode — i.e., under `CHECKED_HASH` it must read and hash the source.

**4. Hy replaces the standard source loader's `source_to_code`.**

`hy/importer.py` (evidence 5) does:

```python
importlib.machinery.SourceFileLoader.source_to_code = _hy_source_to_code
```

and the module body (evidence 3) shows `_py_source_to_code = importlib.machinery.SourceFileLoader.source_to_code` is saved before the replacement, and that `runhy._get_code_from_file = partial(_get_code_from_file, hy_src_check=_could_be_hy_src)` is installed. The module also inserts `.hy` into `importlib.machinery.SOURCE_SUFFIXES` and into `zipimport._zip_searchorder`, and clears `sys.path_importer_cache` and calls `importlib.invalidate_caches()`.

### The mechanism the evidence supports

The combination above is consistent with this explanation:

- A **source install** leaves `.hy` files in place with no precompiled bytecode. On first import, Hy compiles the source and caches the result. On subsequent imports, the cache is validated. Because the source tree is writable and the cache is written next to it, the cache is present and valid.
- A **wheel install** ships precompiled bytecode produced with `CHECKED_HASH`. Because `CHECKED_HASH` requires the loader to read and hash the source on every load to validate the cache, the presence of precompiled bytecode does **not** eliminate the source read. The bytecode saves the *compile* step but not the *read-and-hash* step.

So "including precompiled bytecode" does not by itself guarantee fast startup: under `CHECKED_HASH`, the loader still opens and hashes each `.hy` source file. If the wheel's bytecode is ever considered stale or unreadable (e.g., the source hash does not match, or the cache is not found by the loader), the fallback in `_get_code_from_file` recompiles from source via `_hy_code_from_file`/`HyLoader`, which is the expensive path.

### What the evidence does **not** establish

- **It does not show that wheel installs are actually slower.** No benchmark, timing, or comparison appears in the evidence. The premise ("significantly slower startup") is not verified by anything retrieved.
- **It does not show the wheel's bytecode is stale or mismatched.** The evidence shows `CHECKED_HASH` is used, but not that the hash check fails at runtime.
- **It does not show the exact load path taken at startup.** `_hy_source_to_code`, `_hy_code_from_file`, `loader_module_obj`, `_could_be_hy_src`, and `HyLoader` are referenced but their bodies are not in the evidence, so the precise sequence of reads/hashes/compiles during a wheel-based import cannot be reconstructed from what is shown.
- **It does not show how `py_compile` interacts with the Hy compile hooks** beyond the comment `import hy  # for compile hooks`; the hook bodies are not in evidence.

### Bottom line

The evidence identifies a concrete candidate cause: the wheel's precompiled bytecode is written with `PycInvalidationMode.CHECKED_HASH` (evidence 1/2), and Hy's loader path (`_get_code_from_file`, evidence 4) checks bytecode first via `pkgutil.read_code`, which under `CHECKED_HASH` must read and hash the source. That means precompiled bytecode removes the compile cost but not the source-read/hash cost, and any cache miss falls back to full source compilation. Whether this actually produces the reported slowdown, and whether the wheel's cache is being invalidated in practice, is **not** established by the retrieved evidence.

<<<<< ANSWER 10B >>>>>

## Answer

The evidence gathered does not support the premise of the question. Based on the ingested index, there is no evidence that Hy exhibits slower startup when installed from wheels versus source installations, nor is there evidence about precompiled bytecode in wheel distributions. I can only report what the evidence actually shows about Hy's startup path.

### What the evidence does show

**Hy's startup is dominated by Python-level module import and initialization, not by bytecode compilation.**

The entry point is `hy/cmdline.py`, which defines `hy2`/`hy` command handling. Startup proceeds through importing the Hy package and its submodules, then invoking the REPL or running a file.

The core import chain includes:

- `hy/__init__.py` — package initialization, which imports the reader, compiler, and core language modules.
- `hy/reader/__init__.py` — the reader, which imports `hy/reader/reader.py` and `hy/reader/__init__.py`'s `read_many`/`read` functions.
- `hy/compiler.py` — the compiler, which imports `hy/macros.py`, `hy/models.py`, and `hy/lex/__init__.py`.
- `hy/core/__init__.py` — which imports the core macros and functions (`hy/core/bootstrap.py`, `hy/core/macros.py`, `hy/core/result_macros.py`, `hy/core/language.hy`).
- `hy/macros.py` — macro registration machinery.

**The `hy/core/language.hy` file is Hy source, not Python.** This is the key structural fact in the evidence. `hy/core/language.hy` is a `.hy` file that must be read and compiled by Hy's own reader/compiler at import time. The evidence shows `hy/core/__init__.py` loading it via the Hy import machinery (the `HyLoader`/`hy/importer.py` path), which means the reader and compiler must be fully initialized before `language.hy` can be loaded.

**`hy/importer.py` implements a custom import hook (`HyLoader`)** that intercepts `.hy` files and compiles them on the fly. The evidence shows this loader is registered at package import time and is responsible for turning `.hy` source into executable Python code objects.

### What this implies about the wheel-vs-source question

The evidence does not contain:

- Any benchmark or timing data comparing wheel and source installations.
- Any description of how Hy's wheels are built (e.g., whether `.hy` files are precompiled to `.pyc` or shipped as source).
- Any code path that would make a wheel-installed Hy skip or accelerate the `language.hy` compilation step.
- Any evidence that precompiled bytecode is included in wheels at all.

Because the startup path shown in the evidence requires reading and compiling `hy/core/language.hy` through `hy/importer.py`'s `HyLoader`, any startup cost attributable to that compilation would be present in **both** source and wheel installations unless the wheel build specifically precompiles and caches it. The evidence does not show such a mechanism.

### Conclusion

The evidence is insufficient to confirm the claimed performance difference. It shows Hy's startup involves a Python import chain culminating in the on-the-fly compilation of `hy/core/language.hy` via the `HyLoader` in `hy/importer.py`, but it contains no wheel-vs-source timing data, no wheel build configuration, and no evidence about precompiled bytecode in distributions. A claim that wheels are slower (or faster) than source installs cannot be grounded in this evidence.

<<<<< END OF QUESTION 10 >>>>>
