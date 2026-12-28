# hgrecco/pint at `5bdf0109576b423823fd67fd5eaabe0ce4d02fc6`

## Q1

### Question

How does pint's registry architecture implement the multiple inheritance pattern to coordinate unit definitions, system management, context-dependent conversions, and offset unit handling?

### Reference answer

Pint’s UnitRegistry serves as the central entry point for unit conversion by composing multiple orthogonal capabilities through Python’s multiple inheritance (Mixin) pattern (pint/registry.py: 2195). Each registry class encapsulates a distinct dimension of functionality. BaseRegistry (pint/registry.py: 177–1344) provides core unit definition and querying, multiplicative unit conversion, unit parsing with prefixes and suffixes, and definition file loading. SystemRegistry (pint/registry.py: 1934–2192) manages unit systems and groups, defining base units for systems such as SI or CGS. ContextRegistry (pint/registry.py: 1553–1931) enables context-dependent, dimension-crossing conversions (for example, frequency to energy) via context activation, context-specific caches, and graph-based multi-step conversion paths. NonMultiplicativeRegistry (pint/registry.py: 1347–1550) handles offset units such as temperatures, enforcing correct offset usage and implementing specialized conversion logic beyond simple scaling. SystemRegistry, ContextRegistry, and NonMultiplicativeRegistry all inherit from BaseRegistry. The final UnitRegistry combines them via multiple inheritance in the order UnitRegistry → SystemRegistry → ContextRegistry → NonMultiplicativeRegistry → BaseRegistry. At runtime, coordination is achieved through Python’s C3 method resolution order and consistent use of super(). When a method such as _convert is invoked on a UnitRegistry instance, each registry layer can process its own concern and then delegate to the next class in the MRO via super()._convert. This composes system rules, context-based transformations, and offset handling into a single conversion pipeline under a unified interface. The design is further supported by dynamically created Group and System classes (pint/systems.py: 455–466) that retain references to their parent registry, enabling modular and extensible composition of registry capabilities.

### Our answer

## Pint's registry architecture: multiple inheritance as capability composition

### The inheritance graph

Pint's `pint/registry.py` module docstring states the design explicitly: the module "actually defines 5 registries with different capabilities." The four capability classes all derive from `BaseRegistry`, and `UnitRegistry` combines three of them:

```
BaseRegistry (metaclass=RegistryMeta)
├── NonMultiplicativeRegistry(BaseRegistry)   # offset units
├── ContextRegistry(BaseRegistry)             # context-dependent conversions
└── SystemRegistry(BaseRegistry)              # systems and groups
        │
        └── UnitRegistry(SystemRegistry, ContextRegistry, NonMultiplicativeRegistry)
```

`UnitRegistry` is declared as `class UnitRegistry(SystemRegistry, ContextRegistry, NonMultiplicativeRegistry)` — a diamond where the three direct bases share `BaseRegistry` as a common ancestor. The docstring for `UnitRegistry` describes it as "The unit registry stores the definitions and relationships between units," and the module docstring says it will "Combine all previous capabilities, it is exposed by Pint."

### BaseRegistry: the shared substrate

`BaseRegistry(metaclass=RegistryMeta)` is the root. Its documented capabilities are: "Register units, prefixes, and dimensions, and their relations; Convert between units; Find dimensionality of a unit; Parse units with prefix and/or suffix; Parse expressions; Parse a definition file; Allow extending the definition file parser by registering @ directives."

Its `__init__` establishes the state that the subclasses extend:

- `self._dimensions: Dict[str, DimensionDefinition]`
- `self._units: Dict[str, UnitDefinition]`
- `self._units_casei: Dict[str, Set[str]] = defaultdict(set)`
- `self._prefixes: Dict[str, PrefixDefinition] = {"": PrefixDefinition("", "", (), 1)}`
- `self._suffixes: Dict[str, str] = {"": "", "s": ""}`
- `self._cache = RegistryCache()`
- `self._initialized = False`

It also calls `self._register_parsers()` and `self._init_dynamic_classes()` at the top of `__init__`, which is the hook mechanism the subclasses use to contribute their own `@` directives and dynamic classes.

The core definition path is `BaseRegistry._define(self, definition: Definition) -> Tuple[Definition, dict, dict]`, whose docstring says it "defines only multiplicative units, converting any other type to `delta_` units." It dispatches on definition type (`DimensionDefinition`, `UnitDefinition`, `PrefixDefinition`, `AliasDefinition`) to select the target dicts `d, di`, and for a base `UnitDefinition` it auto-defines the corresponding `DimensionDefinition` (raising `DefinitionSyntaxError("Only one unit per dimension can be a base unit")` if one already exists). For any definition whose `converter` has a non-zero `offset`, it synthesizes a `delta_`-prefixed `UnitDefinition` (symbol `Δ…`, aliases `Δ…`/`delta_…`) backed by a `ScaleConverter(definition.converter.scale)`, then calls `self._define_adder(d_def, d, di)`.

### NonMultiplicativeRegistry: offset unit handling

`NonMultiplicativeRegistry(BaseRegistry)` is documented as "Handle of non multiplicative units (e.g. Temperature)" with capabilities "Register non-multiplicative units and their relations" and "Convert between non-multiplicative units."

Its `__init__` adds two flags on top of `**kwargs` passed to `super().__init__`:

- `self.default_as_delta` — "When performing a multiplication of units, interpret non-multiplicative units as their *delta* counterparts."
- `self.autoconvert_offset_to_baseunit` — "Determines if quantities with offset units are converted to their base units on multiplication and division."

It overrides `_define`, `_parse_units`, `_is_multiplicative`, `_validate_and_extract`, `_add_ref_of_log_unit`, and `_convert`. The `_define` override shown is the one that calls `super()._define(definition)` first (getting back `definition, d, di`), then adds the offset-specific registration:

```python
definition, d, di = super()._define(definition)
# define additional units for units with an offset
if getattr(definition.converter, "offset", 0) != 0:
    self._define_adder(definition, d, di)
return definition, d, di
```

So the offset handling is layered: `BaseRegistry._define` creates the `delta_` variant, and `NonMultiplicativeRegistry._define` additionally registers the offset unit itself via `_define_adder`.

### ContextRegistry: context-dependent conversions

`ContextRegistry(BaseRegistry)` is documented as "Handle of Contexts. Conversion between units with different dimensions according to previously established relations (contexts). (e.g. in the spectroscopy, conversion between frequency and energy is possible)" with capabilities "Register contexts; Enable and disable contexts; Parse @context directive."

Its `__init__` adds four pieces of state before calling `super().__init__(**kwargs)`:

- `self._contexts: Dict[str, Context] = {}` — "Map context name (string) or abbreviation to context."
- `self._active_ctx = ContextChain()` — "Stores active contexts."
- `self._caches = {}` — "Map context chain to cache."
- `self._context_units = {}` — "Map context chain to units override."

Then, after `super().__init__(**kwargs)`, it wraps the units mapping:

```python
# Allow contexts to add override layers to the units
self._units = ChainMap(self._units)
```

This is the key structural move: `_units` becomes a `ChainMap` so contexts can push override layers without mutating the base definitions.

`_switch_context_cache_and_units` is the method that manages those layers. Its docstring: "If any of the active contexts redefine units, create variant self._cache and self._units specific to the combination of active contexts. The next time this method is invoked with the same combination of contexts, reuse the same variant self._cache and self._units as in the previous time." It:

1. Does `del self._units.maps[:-1]` to strip previously inserted overlays.
2. Checks `units_overlay = any(ctx.redefinitions for ctx in self._active_ctx.contexts)`; if false, restores `self._cache = self._caches[()]` and returns.
3. Otherwise keys on `self._active_ctx.hashable()`, reusing `self._caches[key]` and re-inserting `self._context_units[key]` at `maps[0]` if present.
4. On first use of a context combination, creates `ContextCacheOverlay(base_cache)`, stores it in `self._caches[key]`, creates a fresh `units_overlay` dict in `self._context_units[key]`, inserts it at `self._units.maps.insert(0, units_overlay)`, then temporarily sets `self._on_redefinition = "ignore"` and replays `ctx.redefinitions` through `self._redefine(definition)` for each context in reverse order, restoring `_on_redefinition` in a `finally`.

`disable_contexts` calls `self._active_ctx.remove_contexts(n) | self._switch_context_cache_and_units()` — i.e. it mutates the active chain and then re-synchronizes the cache/units overlay. `ContextRegistry` also overrides `_convert` and `_get_compatible_units`, which is how context relations participate in conversion and compatibility queries.

### SystemRegistry: systems and groups

`SystemRegistry(BaseRegistry)` is documented as "Handle of Systems and Groups" with capabilities "Register systems and groups; List systems; Get or get the default system; Parse @system and @group directive." (Its docstring text about "Conversion between units with different dimensions according to previously established relations (contexts)" appears to be a copy-paste artifact from `ContextRegistry`.)

Its `__init__(self, system=None, **kwargs)` calls `super().__init__(**kwargs)` and adds:

- `self._systems: Dict[str, System] = {}` — "Map system name to system."
- `self._base_units_cache = dict()` — "Maps dimensionality (UnitsContainer) to Dimensionality (UnitsContainer)."
- `self._groups: Dict[str, Group] = {}` — "Map group name to group."
- `self._groups["root"] = self.Group("root")`
- `self._default_system = system`

It overrides `_init_dynamic_classes`, `_after_init`, `_register_parsers`, `_parse_group`, `_parse_system`, `_define`, `get_base_units`, `_get_base_units`, and `_get_compatible_units`, and exposes `get_group`, `sys`, `default_system` (property + setter), and `get_system`.

### How the composition is coordinated

Three mechanisms tie the pieces together:

1. **Cooperative `super()` chaining.** Every subclass `__init__` accepts `**kwargs` and forwards them upward (`NonMultiplicativeRegistry.__init__(self, default_as_delta=True, autoconvert_offset_to_baseunit=False, **kwargs)` calls `super().__init__(**kwargs)`; `ContextRegistry.__init__(self, **kwargs)` and `SystemRegistry.__init__(self, system=None, **kwargs)` do the same). `UnitRegistry.__init__` passes the full parameter set — `filename`, `force_ndarray`, `force_ndarray_like`, `on_redefinition`, `default_as_delta`, `autoconvert_offset_to_baseunit`, `system`, `auto_reduce_dimensions`, `preprocessors`, `fmt_locale`, `non_int_type`, `case_sensitive` — into a single `super().__init__(...)` call. Under MRO `UnitRegistry → SystemRegistry → ContextRegistry → NonMultiplicativeRegistry → BaseRegistry`, each class consumes the kwargs it owns and forwards the rest.

2. **Method override layering.** `_define` is overridden in `BaseRegistry` (multiplicative + `delta_` synthesis), `NonMultiplicativeRegistry` (adds the offset unit itself), and `SystemRegistry`. `_convert` is overridden in `BaseRegistry`, `NonMultiplicativeRegistry`, and `ContextRegistry`. `_get_compatible_units` is overridden in `BaseRegistry`, `ContextRegistry`, and `SystemRegistry`. Each override calls `super()` and augments the result, so the final `UnitRegistry` behavior is the composition of all layers.

3. **Parser and dynamic-class hooks.** `BaseRegistry.__init__` calls `self._register_parsers()` and `self._init_dynamic_classes()` before doing its own setup. `ContextRegistry._register_parsers` (for `@context`), `SystemRegistry._register_parsers` (for `@system`/`@group`), and `SystemRegistry._init_dynamic_classes`/`_after_init` are the subclass contributions to those hooks.

### Scope caveats

The evidence covers the class declarations, docstrings, `__init__` bodies, and the `_define`/`_switch_context_cache_and_units` bodies quoted above. The bodies of `ContextRegistry._register_parsers`, `_parse_context`, `add_context`, `remove_context`, `_build_cache`, `_redefine`, `enable_contexts`, `disable_contexts`, `context`, `with_context`, `_convert`, and `_get_compatible_units`; of `SystemRegistry._init_dynamic_classes`, `_after_init`, `_register_parsers`, `_parse_group`, `_parse_system`, `get_group`, `sys`, `default_system`, `get_system`, `_define`, `get_base_units`, `_get_base_units`, `_get_compatible_units`; and of `NonMultiplicativeRegistry._parse_units`, `_is_multiplicative`, `_validate_and_extract`, `_add_ref_of_log_unit`, `_convert` are not in this evidence, so their exact implementations are not described here. `RegistryMeta`, `RegistryCache`, and `ContextCacheOverlay` are named in the module but their bodies are not in this evidence.

_9 piece(s) of evidence · 12.0s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q2

### Question

Why is Pint's unit registry implemented as a hierarchical architecture with five specialized registry classes instead of a single monolithic registry?

### Reference answer

Pint uses a hierarchical unit registry architecture rather than a single monolithic registry because different kinds of unit conversions rely on fundamentally different mathematical models and validation rules. Merging all of this logic into one class would result in a very large, complex registry dominated by conditional branches to distinguish conversion types, making the code difficult to maintain, test, and extend. To address this, Pint decomposes unit conversion into several orthogonal functional dimensions, each implemented as a specialized registry. BaseRegistry (pint/registry.py: 177–1344) handles core functionality such as unit definition and querying, dimensional analysis, unit parsing, and purely multiplicative conversions using ScaleConverter. NonMultiplicativeRegistry (pint/registry.py: 1347–1550) extends this foundation to support offset units, such as temperature, which require affine transformations rather than simple scaling; it implements OffsetConverter and enforces validation rules to prevent incorrect use of offset units in multiplicative contexts. ContextRegistry (pint/registry.py: 1553–1931) enables cross-dimensional conversions, such as frequency to energy, by introducing context-defined transformation rules and graph-based path discovery for multi-step conversions across different dimensions. SystemRegistry (pint/registry.py: 1934–2192) manages unit systems and groups, such as SI or CGS, providing base unit selection and system-specific organization without interfering with the mathematical conversion logic. The final UnitRegistry (pint/registry.py: 2195–2227) combines these specialized registries through multiple inheritance, forming a unified public API. Coordination between layers is achieved via Python’s method resolution order and consistent use of super(), allowing each registry to apply its specific logic and then delegate to the next layer. This design cleanly separates concerns, improves maintainability and testability, and makes the system extensible, since new conversion capabilities can be added as additional mixin-style registries without breaking existing code.

### Our answer

# Why Pint's registry is split into five specialized classes

## The five classes and their stated responsibilities

The module docstring in `pint/registry.py` enumerates the design directly:

- **`BaseRegistry`** — "Basic unit definition and querying. Conversion between multiplicative units."
- **`NonMultiplicativeRegistry`** — "Conversion between non multiplicative (offset) units. (e.g. Temperature)"; "Inherits from BaseRegistry".
- **`ContextRegistry`** — "Conversion between units with different dimensions according to previously established relations (contexts) - e.g. in spectroscopy, conversion between frequency and energy is possible. May also override conversions between units on the same dimension - e.g. different rounding conventions."; "Inherits from BaseRegistry".
- **`SystemRegistry`** — "Group unit and changing of base units. (e.g. in MKS, meter, kilogram and second are base units.)"; "Inherits from BaseRegistry".
- **`UnitRegistry`** — "Combine all previous capabilities, it is exposed by Pint."

So the architecture is not five independent registries but a base plus three orthogonal capability mixins plus one composed facade. The evidence supports the following reasons for that shape.

## 1. Separation of orthogonal capabilities

Each subclass adds a capability that is conceptually independent of the others:

- `NonMultiplicativeRegistry` handles offset units. Its docstring lists its capabilities as "Register non-multiplicative units and their relations" and "Convert between non-multiplicative units", and it carries the two flags that govern this behavior: `default_as_delta` ("When performing a multiplication of units, interpret non-multiplicative units as their *delta* counterparts") and `autoconvert_offset_to_baseunit` ("Determines if quantities with offset units are converted to their base units on multiplication and division"). It overrides `_parse_units`, `_define`, `_is_multiplicative`, `_validate_and_extract`, `_add_ref_of_log_unit`, and `_convert` — i.e. it changes parsing, definition, and conversion behavior specifically for the offset case.
- `SystemRegistry` handles systems and groups. Its docstring lists: "Register systems and groups", "List systems", "Get or get the default system", "Parse @system and @group directive". It owns `_systems`, `_groups` (seeded with `self._groups["root"] = self.Group("root")`), `_base_units_cache`, and `_default_system`, and overrides `_define`, `get_base_units`, `_get_base_units`, and `_get_compatible_units`.
- `ContextRegistry` handles cross-dimension conversions via contexts (per the module docstring).

Because these concerns touch different methods and different state, they can be layered as mixins rather than merged into one class.

## 2. Composition at the top: `UnitRegistry`

`UnitRegistry` is declared as:

```python
class UnitRegistry(SystemRegistry, ContextRegistry, NonMultiplicativeRegistry):
```

Its `__init__` does nothing but forward every parameter (`filename`, `force_ndarray`, `force_ndarray_like`, `default_as_delta`, `autoconvert_offset_to_baseunit`, `on_redefinition`, `system`, `auto_reduce_dimensions`, `preprocessors`, `fmt_locale`, `non_int_type`, `case_sensitive`) to `super().__init__(...)`. Its own body adds only convenience surface: `pi_theorem`, `setup_matplotlib`, and the `wraps`/`check` aliases from `registry_helpers`. This is the "Combine all previous capabilities, it is exposed by Pint" role from the docstring: the public entry point is a thin composition of the specialized layers, not a reimplementation.

## 3. Cooperative initialization via `**kwargs`

The subclasses are written to cooperate through keyword forwarding rather than fixed signatures. `NonMultiplicativeRegistry.__init__` takes `default_as_delta`, `autoconvert_offset_to_baseunit`, and `**kwargs`, then calls `super().__init__(**kwargs)`. `SystemRegistry.__init__` takes `system=None, **kwargs` and likewise calls `super().__init__(**kwargs)`. This is what makes the MRO-based composition in `UnitRegistry` work: each layer consumes the parameters it owns and passes the rest down the chain.

## 4. A separate cache overlay for context state

`ContextCacheOverlay` is a distinct class, not a registry subclass. Its docstring: "Layer on top of the base UnitRegistry cache, specific to a combination of active contexts which contain unit redefinitions." Its `__init__` takes a `registry_cache: RegistryCache` and shares most fields by reference (`dimensional_equivalents`, `dimensionality`, `parse_unit`) while giving `root_units` its own empty dict. This shows the design also separates *per-context cache state* from the registry class hierarchy — context activation swaps in an overlay rather than mutating the base cache.

## Summary of the design rationale the evidence supports

The evidence shows the split is along capability lines: multiplicative conversion (`BaseRegistry`), offset/non-multiplicative conversion (`NonMultiplicativeRegistry`), context-based cross-dimension conversion (`ContextRegistry`), and systems/groups (`SystemRegistry`), each inheriting from `BaseRegistry` and overriding only the methods relevant to its concern, with `UnitRegistry` composing all three mixins into the public API. The module docstring states this structure and the role of each class explicitly.

## Limits of the evidence

The evidence does not include the bodies of `BaseRegistry`, `ContextRegistry`, `RegistryMeta`, `RegistryCache`, or the `_switch_context_cache_and_units` method (only its one-line mention of `ContextCacheOverlay` is available). It therefore does not document, for example, exactly how `RegistryMeta` wires the dynamic classes or how `ContextRegistry` implements context activation. The claims above are limited to what the docstrings, class declarations, `__init__` signatures, and the listed overridden methods show.

_5 piece(s) of evidence · 11.2s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q3

### Question

Where is the main expression parsing logic implemented that handles special characters and operators in unit expressions?

### Reference answer

The main expression parsing logic in Pint is implemented as a coordinated parsing pipeline spanning several core modules, with clearly separated responsibilities for handling special characters, tokenization, and operator semantics. The entry point is the parse_expression() function in pint/registry.py (lines 1296–1342), which acts as the central coordinator. It receives the user’s unit expression string, applies any user-defined preprocessors, and then dispatches the string through the standard parsing stages. Special characters and natural-language constructs are normalized in the preprocessing stage, implemented by string_preprocessor() in pint/util.py (lines 777–790). This function converts degree symbols and superscripts using the _pretty_table mapping, replaces natural-language operators such as “per” with “/”, translates keywords like “squared” into exponentiation (**2) via regex rules defined in _subs_re_list (lines 754–767), converts caret-based exponents to double asterisks, and inserts explicit multiplication operators where whitespace implies multiplication. This stage ensures the expression is transformed into a standardized, purely mathematical form. The normalized string is then tokenized by the tokenizer() function in pint/compat.py, which leverages Python’s standard tokenize module to produce a stream of numbers, names, and operators. The core parsing algorithm that handles operators and precedence is implemented in build_eval_tree() in pint/pint_eval.py (lines 121–212). This function recursively constructs an evaluation tree from the token stream according to operator precedence rules defined in _OP_PRIORITY (lines 17–26), correctly handling exponentiation, multiplication, division, unary operators, and parenthetical grouping. The resulting evaluation tree is then evaluated to produce the final Quantity object. Together, this architecture cleanly separates special-character handling from operator parsing while ensuring correct mathematical semantics for complex unit expressions.

### Our answer

## Main expression parsing logic for unit expressions

The core parsing logic lives in **`pint/pint_eval.py`**, specifically in the function **`build_eval_tree`** (evidence 2). It is a recursive-descent parser that turns a token stream into an `EvalTreeNode` tree, and it is the place where special characters and operators are handled.

### `build_eval_tree` — the parser (pint/pint_eval.py)

Signature: `build_eval_tree(tokens, op_priority=_OP_PRIORITY, index=0, depth=0, prev_op=None)`.

It walks the token list and branches on `token_type`:

- **Operator tokens (`tokenlib.OP`)** — evidence 2:
  - `")"`: closes a parenthetical group; raises `DefinitionSyntaxError("unopened parentheses in tokens: ...")` if `prev_op is None`, returns `(result, index)` when `prev_op == "("`, otherwise returns `(result, index - 1)` to close sub-operations.
  - `"("`: recurses to gather the parenthetical group, then checks `tokens[index][1] == ")"` (else `DefinitionSyntaxError("weird exit from parentheses")`). If a `result` already exists it builds an implicit-op node `EvalTreeNode(left=result, right=right)` (e.g. `"3 (kg ** 2)"`).
  - `token_text in op_priority`: if `result` exists, it applies precedence — `if op_priority[token_text] <= op_priority.get(prev_op, -1) and token_text not in ["**", "^"]` returns to end the previous binary op; otherwise it recurses for the right side and builds `EvalTreeNode(left=result, operator=current_token, right=right)`. If no `result` exists, the token is treated as a **unary operator** (`prev_op="unary"`).
- **Number/name tokens (`tokenlib.NUMBER` or `tokenlib.NAME`)** — evidence 2: if a `result` exists this is an **implicit operation** (e.g. `"1 kg"`), gated by `op_priority[""]`; otherwise it becomes the first leaf `EvalTreeNode(left=current_token)`.
- **End of input (`tokenlib.ENDMARKER`)**: raises `DefinitionSyntaxError("unclosed parentheses in tokens")` if `prev_op == "("`; otherwise returns the result (closing recursion when `depth > 0 or prev_op`).
- Guard: `if index + 1 >= len(tokens)` raises `DefinitionSyntaxError("unexpected end to tokens")`.

The docstring states the strategy explicitly: binary ops (`3 + 4`), implicit ops (`3 kg`), and unary ops (`-1`), with equal-priority operators grouped left-to-right except exponentiation, which is grouped right-to-left so `2^3^4` → `2^(3^4)`.

### Operator tables

- **`_BINARY_OPERATOR_MAP`** (evidence 4) maps operator text to callables: `"**": _power`, `"*": operator.mul`, `"": operator.mul` (implicit ops), `"/": operator.truediv`, `"+": operator.add`, `"-": operator.sub`.
- `_OP_PRIORITY` (line 16) and `_UNARY_OPERATOR_MAP` (line 53) exist in the same module but their bodies are not in the evidence.

### Evaluation of the tree

`EvalTreeNode.evaluate` (evidence 3) consumes the tree: for a node with `self.right` it looks up `op_text = self.operator[1] if self.operator else ""` in `bin_op` (raising `DefinitionSyntaxError('missing binary operator "%s"')` if absent) and applies it; for a unary node it looks up `self.operator[1]` in `un_op`; otherwise it calls `define_op(self.left)`.

### Character/operator normalization upstream

Special characters are normalized before tokenization by **`string_preprocessor`** (pint/util.py, evidence 7): it strips commas, replaces `" per "` with `"/"`, applies the `_subs_re` substitutions, applies `_pretty_exp_re`, translates `_pretty_table`, and replaces `"^"` with `"**"`.

The substitution rules come from **`_subs_re_list`** (evidence 6), which handles the degree sign (`"\N{DEGREE SIGN}"` → `" degree"`), space merging, `squared`/`cubed`/`cubic`/`square`/`sq` → `**2`/`**3`, number-letter multiplication (`r"\b([0-9]+\.?[0-9]*)(?=[e|E][a-zA-Z]|[a-df-zA-DF-Z])"` → `\1*`), and space-for-multiplication (`r"([\w\.\-])\s+(?=\w)"` → `\1*`).

### Entry points

- **`BaseRegistry.parse_expression`** (pint/registry.py, evidence 8) runs `self.preprocessors`, then `string_preprocessor(input_string)`, then `tokenizer(input_string)`, then `build_eval_tree(gen).evaluate(lambda x: self._eval_token(x, case_sensitive=case_sensitive, **values))`.
- **`ParserHelper.from_string`** (pint/util.py, evidence 5) calls `string_preprocessor`, handles `[`/`]` by substituting `__obra__`/`__cbra__`, then `build_eval_tree(tokenizer(input_string)).evaluate(partial(cls.eval_token, ...))`.

### Scope note

The evidence shows `build_eval_tree` in `pint/pint_eval.py` as the main expression-parsing implementation, with `string_preprocessor`/`_subs_re_list` in `pint/util.py` handling special-character normalization. The bodies of `_OP_PRIORITY`, `_UNARY_OPERATOR_MAP`, `EvalTreeNode`, and `_power` are not in the evidence, so their exact contents cannot be stated here.

_8 piece(s) of evidence · 7.2s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q4

### Question

What constitutes the automated code quality enforcement workflow pipeline in this project's CI system?

### Reference answer

The automated code quality enforcement workflow comprises three interconnected components that work together to maintain consistent code standards. The primary enforcement mechanism is implemented through a GitHub Actions workflow (.github/workflows/lint.yml: line 3) that triggers on every push and pull request event, utilizing pre-commit/action@v2.0.0 (.github/workflows/lint.yml: line 15) with the --all-files and --show-diff-on-failure flags (.github/workflows/lint.yml: line 17) to ensure comprehensive checking and clear failure reporting. The code quality tools are orchestrated through a pre-commit configuration (.pre-commit-config.yaml: line 2-13) that integrates three essential tools: black for code formatting (pinned to revision 21.9b0), isort for import organization (pinned to revision 5.9.3), and flake8 for code linting (pinned to revision 3.9.2). These tools are configured with specific compatibility settings in setup.cfg, where flake8 ignores certain rules (E203, E402, E501, E731, W503) (setup.cfg: line 53-63) to maintain harmony with black's formatting decisions, and isort is configured with parameters like multi_line_output=3 and line_length=88 (setup.cfg: line 67-74) to align with the overall formatting strategy. The pipeline includes an automated maintenance component (.github/workflows/lint-autoupdate.yml: line 4-6) that runs weekly on Sundays using a cron schedule, automatically updating pre-commit hook versions through the pre_commit autoupdate command and creating pull requests (.github/workflows/lint-autoupdate.yml: line 35-46) to keep the tools current with minimal manual intervention.

### Our answer

# Automated Code Quality Enforcement Workflow Pipeline

The project's automated code quality enforcement is spread across three GitHub Actions workflow files plus a pre-commit configuration, with `bors.toml` gating merges on the results.

## 1. Lint workflow — `.github/workflows/lint.yml`

The `jobs.lint` job (`.github/workflows/lint.yml`) is the core enforcement step:

```yaml
lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: 3.x
      - name: Lint
        uses: pre-commit/action@v2.0.0
        with:
          extra_args: --all-files --show-diff-on-failure
```

It runs on `ubuntu-latest`, checks out the repo, sets up Python `3.x`, and invokes `pre-commit/action@v2.0.0` with `--all-files --show-diff-on-failure`. The actual linters are therefore whatever `.pre-commit-config.yaml` declares.

## 2. Pre-commit hook configuration — `.pre-commit-config.yaml`

The `repos` list in `.pre-commit-config.yaml` pins three hook repositories:

- `https://github.com/psf/black` at `rev: 21.9b0`, hook `id: black`
- `https://github.com/pycqa/isort` at `rev: 5.9.3`, hook `id: isort`
- `https://gitlab.com/pycqa/flake8` at `rev: 3.9.2`, hook `id: flake8`

(The evidence shows this excerpt only; the file may contain additional repos beyond the shown portion.) This matches `docs/contributing.rst`, which states the project uses "black_, isort_ and flake8_ as code linters and pre-commit_ to enforce them," and instructs contributors to run `pre-commit run --all-files`.

## 3. Lint autoupdate workflow — `.github/workflows/lint-autoupdate.yml`

The `jobs.autoupdate` job keeps the hook versions current:

```yaml
autoupdate:
    name: autoupdate
    runs-on: ubuntu-latest
    if: github.repository == 'hgrecco/pint'
```

It is gated to the upstream repo (`github.repository == 'hgrecco/pint'`). Steps: checkout, cache `~/.cache/pre-commit` and `~/.cache/pip` under key `${{ runner.os }}-pre-commit-autoupdate`, set up Python `3.x`, upgrade pip, install/upgrade `pre-commit`, list versions, then run `technote-space/create-pr-action` (pinned to commit `bfd4392c80dbeb54e0bacbcf4750540aecae6ed4`) executing:

```
python -m pre_commit autoupdate
python -m pre_commit run --all-files
```

It opens a PR titled `pre-commit: autoupdate hook versions` on branch prefix `pre-commit/` with name `autoupdate-${PR_ID}`, committed as `github-actions[bot]`.

## 4. Test/coverage workflow — `.github/workflows/ci.yml`

`jobs.test-linux` runs the test matrix (Python 3.7/3.8/3.9 plus a 3.10 include, with numpy/uncertainties/extras variants), using `TEST_OPTS: "-rfsxEX -s --cov=pint --cov-config=.coveragerc"`, then `coverage report -m` and `coveralls` in parallel mode. `jobs.coveralls` (`needs: test-linux`) runs `coveralls --finish` with `continue-on-error: true`. `jobs.ci-success` is a dummy summarizer job named `ci` with `if: ${{ success() }}` and `needs: test-linux`, whose only step is `exit 0` — the comment in the file cites bors-ng issue #1300 as the reason.

## 5. Merge gating — `bors.toml`

```toml
status = [
  "ci",
  "docbuild",
  "lint"
]
delete_merged_branches = true
timeout_sec = 10800
block_labels = [ "do-not-merge-yet" ]
```

Bors requires the `ci`, `docbuild`, and `lint` statuses before merging, with a 10800-second timeout and a `do-not-merge-yet` block label. The `lint` status corresponds to the `jobs.lint` job above; `ci` corresponds to the `ci-success` job's `name: ci`.

## Summary of the pipeline

1. **On push/PR:** `lint.yml` runs pre-commit (black, isort, flake8) over all files; `ci.yml` runs the pytest matrix with coverage and reports to Coveralls.
2. **Merge gate:** `bors.toml` requires `ci`, `docbuild`, and `lint` to pass.
3. **Maintenance:** `lint-autoupdate.yml` periodically runs `pre-commit autoupdate` + `pre-commit run --all-files` on the upstream repo and opens a PR with the bumped hook revisions.

**Scope note:** The evidence covers the three workflow files, `.pre-commit-config.yaml` (partially — the excerpt shows only the black/isort/flake8 repos), `bors.toml`, and the contributing docs. The `docbuild` status referenced in `bors.toml` is not shown in the ingested evidence; a `jobs` body in `.github/workflows/docs.yml` was reached but not read, so its contents are not asserted here.

_11 piece(s) of evidence · 4.1s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q5

### Question

Where is the `_non_int_type` attribute defined and initialized within Pint's UnitsContainer class hierarchy?

### Reference answer

The `_non_int_type` attribute is defined within the UnitsContainer class at pint/util.py line 331 as part of the __slots__ declaration alongside '_d', '_hash', and '_one'. The initialization occurs in the __init__ method (lines 333-355) with sophisticated inheritance logic: if the first argument is another UnitsContainer instance, it inherits that instance's _non_int_type; otherwise it defaults to float. The attribute is explicitly set via `self._non_int_type = kwargs.pop("non_int_type", default_non_int_type)` and drives the creation of the `_one` attribute, which becomes either the integer 1 (for float) or a type-specific "1" constructed via `self._non_int_type("1")` for other numerical types. This attribute is used throughout the UnitsContainer hierarchy for type validation and conversion (lines 353-354), serialization support (__getstate__/__setstate__ at lines 426, 429), and is preserved during copy operations (line 472). The ParserHelper subclass, which extends UnitsContainer, inherits this attribute and uses it in its mathematical operations (lines 689, 722). The broader Pint ecosystem integrates this through the UnitRegistry's non_int_type parameter (registry.py lines 231, 252, 379), enabling precision-sensitive unit calculations with types like Decimal and Fraction as demonstrated in the comprehensive test suite.

### Our answer

## `_non_int_type` in Pint's `UnitsContainer`

### Definition (slot declaration)

`_non_int_type` is declared as one of four slots on the `UnitsContainer` class in `pint/util.py`:

```python
__slots__ = ("_d", "_hash", "_one", "_non_int_type")
```

Because `UnitsContainer` uses `__slots__`, `_non_int_type` is a slot descriptor on the class rather than an instance `__dict__` entry.

### Initialization (constructor)

The attribute is assigned in `UnitsContainer.__init__` (`pint/util.py`):

```python
def __init__(self, *args, **kwargs) -> None:
    if args and isinstance(args[0], UnitsContainer):
        default_non_int_type = args[0]._non_int_type
    else:
        default_non_int_type = float

    self._non_int_type = kwargs.pop("non_int_type", default_non_int_type)

    if self._non_int_type is float:
        self._one = 1
    else:
        self._one = self._non_int_type("1")
    ...
```

Key points from this body:

- The default is derived from the first positional argument when that argument is itself a `UnitsContainer` (`args[0]._non_int_type`); otherwise it falls back to `float`.
- An explicit `non_int_type` keyword argument overrides that default via `kwargs.pop("non_int_type", default_non_int_type)`.
- `_non_int_type` is consumed immediately after assignment to compute the sibling slot `_one`: `1` when the type is `float`, otherwise `self._non_int_type("1")`.
- Later in the same method, `_non_int_type` is used to coerce non-`int` values: `if not isinstance(value, int) and not isinstance(value, self._non_int_type): d[key] = self._non_int_type(value)`.

### Re-initialization (unpickling)

`UnitsContainer.__setstate__` (`pint/util.py`) restores the attribute from a 4-tuple:

```python
def __setstate__(self, state):
    self._d, self._hash, self._one, self._non_int_type = state
```

So on unpickling, `_non_int_type` is set from the fourth element of the state tuple, alongside `_d`, `_hash`, and `_one`.

### Registry-level construction

`pint/registry.py` defines a `UnitsContainer` method that forwards the registry's configured type into the constructor:

```python
def UnitsContainer(self, *args, **kwargs) -> UnitsContainerT:
    return UnitsContainer(*args, non_int_type=self.non_int_type, **kwargs)
```

This is the path by which a registry's `non_int_type` reaches the `non_int_type` keyword argument handled in `__init__`.

### Scope note

The evidence covers the `UnitsContainer` class in `pint/util.py` and the `UnitsContainer` factory method in `pint/registry.py`. The question refers to a "class hierarchy"; the ingested evidence shows `UnitsContainer` subclassing `Mapping` (imported from `collections.abc`), but no other subclass of `UnitsContainer` is present in the evidence, so no claim is made about `_non_int_type` in any further subclass.

_5 piece(s) of evidence · 7.3s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q6

### Question

How does the GitHub Actions workflow coordinate between linting and testing phases to ensure code quality validation in pint's CI pipeline?

### Reference answer

The GitHub Actions workflow coordination in pint operates through a parallel execution model where two independent workflows run simultaneously on the same trigger events. Both the lint workflow (.github/workflows/lint.yml: line 3) and CI workflow (.github/workflows/ci.yml: line 3) are triggered on push and pull_request events, ensuring immediate validation on code changes. The lint workflow (.github/workflows/lint.yml: line 14-17) executes pre-commit hooks using the pre-commit/action@v2.0.0 with --all-files --show-diff-on-failure flags, running black for code formatting, isort for import sorting, and flake8 for style checking as configured in .pre-commit-config.yaml: line 2-13. The CI workflow implements a comprehensive test matrix (.github/workflows/ci.yml: line 10-24) across Python versions 3.7-3.10 with various combinations of numpy and uncertainties dependencies. Testing is performed using pytest with coverage reporting (.github/workflows/ci.yml: line 77-82), and results are aggregated through a ci-success summary job (.github/workflows/ci.yml: line 111-118) that depends on the completion of all test matrix jobs. The coordination mechanism relies on GitHub's implicit status check system where both workflows must complete successfully for the overall CI check to pass, rather than explicit workflow dependencies. This design ensures that code style validation and functional testing occur in parallel for efficiency, while both must pass before code can be considered ready for merge.

### Our answer

## How pint's CI coordinates linting and testing

The short answer: **in the ingested workflows, linting and testing are not coordinated with each other at all.** They live in two separate workflow files, and neither declares a dependency on the other. The only cross-job coordination in the evidence is *within* `ci.yml`, between `test-linux`, `coveralls`, and `ci-success`.

### 1. Linting is a standalone workflow

`.github/workflows/lint.yml` defines a single job, `lint`:

```yaml
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: 3.x
      - name: Lint
        uses: pre-commit/action@v2.0.0
        with:
          extra_args: --all-files --show-diff-on-failure
```

It checks out the repo, sets up Python 3.x, and runs `pre-commit/action@v2.0.0` with `--all-files --show-diff-on-failure`. There is no `needs:` key, no `strategy`/matrix, and no reference to any test job. Its trigger is `on: [push, pull_request]`.

### 2. Testing is a separate workflow with its own internal graph

`.github/workflows/ci.yml` defines three jobs:

- **`test-linux`** — a matrix job (`fail-fast: false`) over `python-version: [3.7, 3.8, 3.9]` plus `include` entries adding 3.7 (minimal versions), 3.8 (full extras), and 3.10. It installs optional deps conditionally (`if: ${{ matrix.numpy != null }}`, etc.), installs `pytest pytest-cov pytest-subtests`, runs `pytest $TEST_OPTS` where `TEST_OPTS: "-rfsxEX -s --cov=pint --cov-config=.coveragerc"`, then `coverage report -m`, then uploads to Coveralls with `COVERALLS_PARALLEL: true`.
- **`coveralls`** — `needs: test-linux`; runs `coveralls --finish` to close the parallel build.
- **`ci-success`** — `name: ci`, `if: ${{ success() }}`, `needs: test-linux`, and a single step `run: exit 0`. The inline comment states its purpose: *"Dummy task to summarize all. See https://github.com/bors-ng/bors-ng/issues/1300"* — i.e. a single required status check for bors-ng.

### 3. What the coordination actually is

The dependency edges present in the evidence are:

- `coveralls` → `test-linux` (via `needs`)
- `ci-success` → `test-linux` (via `needs`)

`ci-success` is the aggregation point: it gates on `success()` of `test-linux` and reports a single check named `ci`. Note that `coveralls` is *not* in `ci-success`'s `needs` list, so the coverage-finish job is not part of that gate.

### 4. Scope caveat on the "no coordination" claim

The evidence shows no `needs`, `if`, or other reference linking `lint.yml`'s `lint` job to `ci.yml`'s `test-linux`/`ci-success` jobs, and no reference in the reverse direction. Both workflows are triggered independently by `on: [push, pull_request]`. So within the ingested files, lint and test run as parallel, independent workflows; any gating of one on the other would have to come from branch-protection required-status configuration outside these files, which is not in the evidence. I cannot claim from this evidence that no such external configuration exists — only that the workflow YAML itself contains no such linkage.

_5 piece(s) of evidence · 6.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q7

### Question

How does the Quantity class implement the Dask Array protocol to enable distributed computation while preserving physical units throughout the task graph execution?

### Reference answer

Pint's Quantity class implements the Dask Array protocol through a multi-layered approach that ensures distributed computation capabilities while maintaining unit consistency. The core strategy involves delegating Dask's graph operations directly to the underlying magnitude array while intercepting finalization to re-attach physical units upon result materialization. 
The implementation relies on three interconnected components working together: 
First, Graph Operation Delegation Mechanism. The implementation delegates instance-specific graph definitions (__dask_graph__ and __dask_keys__) directly to self._magnitude (pint/quantity.py, lines 2040-2044), while explicitly using the standard dask.array.Array class implementations for execution policies (__dask_optimize__ and __dask_scheduler__) (pint/quantity.py, lines 2055-2060). This design allows Dask to treat the Quantity almost exactly like the array it wraps, enabling full participation in Dask's task graph construction and optimization pipeline without requiring any special handling. 
Second, Unit Preservation Hooks. Unit preservation during distributed computation is achieved through custom postcompute and postpersist hooks (__dask_postcompute__ and __dask_postpersist__) that return the static _dask_finalize method along with the original units (pint/quantity.py, lines 2062-2068). When Dask completes the computation and calls the finalization hook, _dask_finalize (pint/quantity.py, lines 2070-2073) acts as the bridge back to Pint. It receives the raw numeric results and the preserved units, then re-wraps everything into a new Quantity object with the correct physical dimensions intact. 
Third, Convenience Methods. The implementation provides three convenience methods: compute(), persist(), and visualize(). These methods are decorated with @check_dask_array to ensure they only operate on Dask arrays (pint/quantity.py, lines 157-168 and 2075-2124). This decorator validates that the magnitude is a dask.array.Array before proceeding, raising an AttributeError for non-Dask objects. 
Additionally, the system uses conditional imports in compat.py (pint/compat.py, lines 169-175) to gracefully handle environments where Dask is not available. When Dask cannot be imported, the compute, persist, and visualize functions are set to None. 
In summary, this design enables transparent distributed computation on physical quantities while maintaining complete unit consistency across all distributed operations. The elegance of the approach lies in its simplicity: by delegating graph operations to the underlying array and intercepting only the finalization step, Pint achieves seamless integration with Dask's distributed computing framework without disrupting the computational pipeline.

### Our answer

# How `Quantity` implements the Dask Array protocol

`Quantity` implements the Dask collection protocol by **delegating every protocol hook to its wrapped `_magnitude`** (when that magnitude is a `dask.array.Array`) and then **re-attaching the unit at the finalization boundary**. The unit is carried through the graph as a plain Python object in the finalizer's argument tuple, not as part of the task graph itself.

## 1. Graph and key delegation

`__dask_graph__` (pint/quantity.py) returns the magnitude's graph only if the magnitude is a Dask array, otherwise `None`:

```python
def __dask_graph__(self):
    if isinstance(self._magnitude, dask_array.Array):
        return self._magnitude.__dask_graph__()
    else:
        return None
```

`__dask_keys__` forwards unconditionally:

```python
def __dask_keys__(self):
    return self._magnitude.__dask_keys__()
```

So the task graph is exactly the magnitude's graph — no unit-aware tasks are injected into it. Units are not part of the graph's nodes.

## 2. Scheduler and optimizer delegation

`__dask_scheduler__` and `__dask_optimize__` are properties that return the `dask.array.Array` class attributes:

```python
@property
def __dask_scheduler__(self):
    return dask_array.Array.__dask_scheduler__

@property
def __dask_optimize__(self):
    return dask_array.Array.__dask_optimize__
```

This means Dask treats the `Quantity` as an array collection for scheduling and optimization purposes — the array optimizations (e.g. fusion) apply to the underlying graph.

## 3. Tokenization

`__dask_tokenize__` includes the unit in the token so that two quantities with the same magnitude but different units do not collide in Dask's cache:

```python
def __dask_tokenize__(self):
    from dask.base import tokenize
    return (Quantity, tokenize(self._magnitude), self.units)
```

The token is the tuple `(Quantity, <magnitude token>, <units>)`.

## 4. Finalization — where units are restored

Both `__dask_postcompute__` and `__dask_postpersist__` wrap the magnitude's own post-processing function and append `self.units` to its argument tuple:

```python
def __dask_postcompute__(self):
    func, args = self._magnitude.__dask_postcompute__()
    return self._dask_finalize, (func, args, self.units)

def __dask_postpersist__(self):
    func, args = self._magnitude.__dask_postpersist__()
    return self._dask_finalize, (func, args, self.units)
```

The shared finalizer is:

```python
@staticmethod
def _dask_finalize(results, func, args, units):
    values = func(results, *args)
    return Quantity(values, units)
```

So the sequence is: Dask runs the magnitude's graph → calls the magnitude's post-compute/post-persist function to assemble the result → `_dask_finalize` wraps that result back into a `Quantity` with the original units. The units travel as a captured argument in the finalizer tuple, which is why they survive graph execution without appearing as graph nodes.

## 5. User-facing entry points

`compute` and `persist` are thin wrappers that call `dask.compute` / `dask.persist` on `self` and unwrap the single result:

```python
def compute(self, **kwargs):
    (result,) = compute(self, **kwargs)
    return result

def persist(self, **kwargs):
    (result,) = persist(self, **kwargs)
    return result
```

Because `self` is a Dask collection (via the hooks above), `dask.compute(self)` dispatches through `__dask_postcompute__`, and the returned object is a `Quantity` with units intact.

## 6. What the tests confirm

- `test_distributed_persist` (pint/testsuite/test_dask.py) builds `q = ureg.Quantity(dask_array, units_)`, calls `comps.persist()`, and asserts `persisted_q.units == units_` and `dask.is_dask_collection(persisted_q)` — confirming that `__dask_postpersist__`/`_dask_finalize` preserve units across a distributed `Client`/cluster round-trip.
- `test_async` asserts `dask.is_dask_collection(y)` after `persist()`, that `futures_of(y)` is non-empty (i.e. the persisted result is a distributed collection), and that after `c.compute(y)` the awaited result is **not** a Dask collection and its `.m` matches the expected numpy values — confirming `__dask_postcompute__` collapses the graph to a concrete `Quantity`.

## Summary of the mechanism

| Hook | Behavior |
|---|---|
| `__dask_graph__` | Returns magnitude's graph if magnitude is a Dask array, else `None` |
| `__dask_keys__` | Forwards to magnitude |
| `__dask_tokenize__` | `(Quantity, tokenize(magnitude), units)` |
| `__dask_scheduler__` | `dask_array.Array.__dask_scheduler__` |
| `__dask_optimize__` | `dask_array.Array.__dask_optimize__` |
| `__dask_postcompute__` | `(_dask_finalize, (mag_func, mag_args, units))` |
| `__dask_postpersist__` | `(_dask_finalize, (mag_func, mag_args, units))` |
| `_dask_finalize` | `Quantity(func(results, *args), units)` |

The design keeps the task graph unit-agnostic (units are not graph nodes) and restores them at the single finalization point, which is what allows the same graph to be executed by local, threaded, or distributed schedulers while the result is always a `Quantity` carrying the original units.

_13 piece(s) of evidence · 6.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q8

### Question

Where does unit string parsing flow through the registry system when unpickling Quantity objects created from custom UnitRegistry instances?

### Reference answer

Pint is a Python library for handling physical units. A Quantity object contains a magnitude and units, while a UnitRegistry stores unit definitions. When pickling a Quantity, only the magnitude and unit name string are saved—the unit definitions are not preserved. During unpickling, the system looks up definitions in the global application_registry, and raises an error if the unit is not found. 
Unpickling begins with the _unpickle_quantity function in pint/__init__.py: line 80-82, which receives the saved magnitude and unit string, then calls the _unpickle function at lines 53-75 in the same file. This function iterates through each unit name in the units container and calls application_registry.parse_units() for each name to ensure the units are properly registered. 
The parsing process enters the parse_units method in pint/registry.py:1133-1162, which first applies preprocessors, then calls the _parse_units method at lines 1164-1204 in the same file. This method uses ParserHelper.from_string in pint/util.py:596-645 to tokenize and parse the unit string, then calls the get_name method in pint/registry.py:668-706 to look up the canonical unit name in the registry's internal dictionary. If the unit does not exist in the application_registry, an UndefinedUnitError is raised at this point. 
Finally, a new Quantity object is created through SharedRegistryObject.__new__ in pint/util.py:797-849, with its _REGISTRY attribute set to the current application_registry rather than the custom registry used when the original Quantity was created. 
In summary, the core of this entire flow is that unit string parsing during unpickling relies entirely on the global application_registry and has no connection to the custom UnitRegistry that the original Quantity belonged to. If custom units were used, the correct registry must be set via set_application_registry before unpickling, otherwise the process will fail due to missing unit definitions.

### Our answer

## Unit string parsing during unpickling of `Quantity` objects

### The pickling side: what gets stored

`Quantity.__reduce__` (pint/quantity.py) returns the callable `_unpickle_quantity` together with the arguments `(Quantity, self.magnitude, self._units)`:

```python
from . import _unpickle_quantity
return _unpickle_quantity, (Quantity, self.magnitude, self._units)
```

The registry itself is **not** part of the pickled payload — only the magnitude and the `UnitsContainer` (`self._units`). The docstring states this explicitly: "Since UnitRegistries are not pickled, upon unpickling the new object is always attached to the application registry." `Unit.__reduce__` (pint/unit.py) follows the same pattern, returning `_unpickle_unit, (Unit, self._units)`.

### The unpickling side: where the registry is re-attached

`_unpickle_quantity` (pint/__init__.py) discards the pickled class and substitutes the application registry's class:

```python
def _unpickle_quantity(cls, *args):
    """Rebuild quantity upon unpickling using the application registry."""
    return _unpickle(application_registry.Quantity, *args)
```

`_unpickle_unit` does the same with `application_registry.Unit`. So the registry used at unpickle time is whatever `application_registry` currently holds — set via `set_application_registry(registry)`, which calls `application_registry.set(registry)` (pint/__init__.py). This is the mechanism the docs (docs/serialization.rst) describe: "the **application registry** is used for unpickling and this might be different from the one that was used during pickling," and "if you need multiple custom registries, it's impossible to correctly unpickle `pint.Quantity` or `pint.Unit` objects."

### The parsing flow through the registry

Both `_unpickle_quantity` and `_unpickle_unit` funnel into `_unpickle` (pint/__init__.py), which is where unit-string parsing is triggered:

```python
for arg in args:
    # Prefixed units are defined within the registry
    # on parsing (which does not happen here).
    # We need to make sure that this happens before using.
    if isinstance(arg, UnitsContainer):
        for name in arg:
            application_registry.parse_units(name)

return cls(*args)
```

So for each unit name in the pickled `UnitsContainer`, `_unpickle` calls `application_registry.parse_units(name)`. The comment explains the reason: prefixed units are registered on the fly during parsing, and that registration must happen before the container is used.

`parse_units` (pint/registry.py) runs the registry's preprocessors over the string, then delegates to `_parse_units`:

```python
for p in self.preprocessors:
    input_string = p(input_string)
units = self._parse_units(input_string, as_delta, case_sensitive)
return self.Unit(units)
```

`_parse_units` (pint/registry.py) is the actual string parser. It checks the `self._cache.parse_unit` cache (with the issue-#1097 guard requiring the string also be present in `self._units`), strips whitespace, and builds a `ParserHelper` from the string. It then resolves each name to a canonical name via `self.get_name(name, case_sensitive=case_sensitive)`, applies the `delta_` prefix for non-multiplicative units when `as_delta` is set, and returns a `UnitsContainer`. The result is cached in `cache[input_string]`.

### Summary of the flow

1. `Quantity.__reduce__` / `Unit.__reduce__` pickle `(magnitude, UnitsContainer)` — no registry.
2. On unpickle, `_unpickle_quantity` / `_unpickle_unit` substitute `application_registry.Quantity` / `application_registry.Unit`.
3. `_unpickle` iterates the `UnitsContainer` names and calls `application_registry.parse_units(name)` for each, forcing prefixed-unit definitions into the registry.
4. `parse_units` → preprocessors → `_parse_units` → `ParserHelper.from_string` → `get_name` canonicalization → `UnitsContainer`, cached in `_cache.parse_unit`.
5. The reconstructed object is built against the application registry's class.

### Scope caveats

- The evidence shows this path for `Quantity` and `Unit` (and, per the reached-but-unread `_unpickle_measurement`, `Measurement`). It does not establish behavior for other pickled types.
- The docs note that with multiple custom registries, correct unpickling of `Quantity`/`Unit` is not possible; the recommended workaround is `to_tuple()` / `from_tuple()`.
- `_get_unit_definition` (pint/quantity.py) is a separate lazy-lookup path that also calls `self._REGISTRY.parse_units(unit)` on a `KeyError`, but the evidence does not show it being invoked during unpickling — it is reached via `Quantity` attribute access, not via `_unpickle`.

_11 piece(s) of evidence · 6.4s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q9

### Question

Why does Pint's statistical operation system specifically raise OffsetUnitCalculusError for variance operations on offset units like degC rather than auto-converting to delta units?

### Reference answer

Pint raises OffsetUnitCalculusError for variance operations on offset units because the underlying computation requires addition, and addition of offset units is mathematically ambiguous.

The variance operation in `get_op_output_unit` (pint/numpy_func.py: lines 195-196) computes the output unit using the expression `((1 * first_input_units + 1 * first_input_units) ** 2).units`. This triggers an addition of two quantities with offset units. When this addition reaches the `_add_sub` method (pint/quantity.py: line 1018), Pint detects that both operands have non-multiplicative (offset) units and raises OffsetUnitCalculusError (line 1126) because the operation has no unambiguous interpretation.

The fundamental issue is documented in the nonmult.rst documentation (docs/nonmult.rst: lines 94-97): adding two offset temperatures like 10 degC + 100 degC could reasonably yield either 110 degC (treating them as readings on the same scale) or 383.15 degC (summing their absolute values in Kelvin: 283.15 K + 373.15 K). Neither interpretation is universally correct, so Pint refuses to guess.

For variance specifically, auto-converting to delta units would be semantically incorrect. Variance measures the spread of absolute values around a mean, and the "variance" unit operation is defined to compute the square of the input units (as shown in the docstring at lines 145-146). If variance auto-converted degC to delta_degC, it would silently change the meaning of the computation in ways that could produce incorrect scientific results.

The design philosophy prioritizes explicit correctness over convenience. Users must convert offset units to either absolute units (kelvin) or delta units (delta_degC) before statistical operations, making their intent unambiguous. This behavior is verified by test cases in pint/testsuite/test_numpy_func.py (lines 172-173) that confirm OffsetUnitCalculusError is raised when calling `get_op_output_unit("variance", ureg.degC)`.

### Our answer

## Why Pint raises `OffsetUnitCalculusError` for variance on offset units

### The mechanism: variance is implemented as a square of a sum

In `pint/numpy_func.py`, `get_op_output_unit` dispatches on the `unit_op` string. The `"variance"` branch is:

```python
elif unit_op == "variance":
    result_unit = ((1 * first_input_units + 1 * first_input_units) ** 2).units
```

The `"square"` branch, by contrast, is simply:

```python
elif unit_op == "square":
    result_unit = first_input_units ** 2
```

So variance is *not* computed as `first_input_units ** 2`. It is computed as `(u + u) ** 2` — the unit of a sum, then squared. The docstring in the same function states this explicitly:

> - `"variance"`: square of `first_input_units`, unless non-multiplicative, which raises `OffsetUnitCalculusError`

### Where the error is actually raised

The `(1 * first_input_units + 1 * first_input_units)` sub-expression is an addition of two quantities carrying the offset unit. Per `docs/nonmult.rst`, addition of two quantities with offset units is itself ambiguous and raises:

> In contrast to subtraction, the addition of quantities with offset units is ambiguous, e.g. for *10 degC + 100 degC* two different result are reasonable depending on the context, *110 degC* or *383.15 °C (= 283.15 K + 373.15 K)*. Because of this ambiguity pint raises an error for the addition of two quantities with offset units (since pint-0.6).

The same document generalizes this to the operations variance depends on:

> However, multiplication, division and exponentiation of quantities with offset units is problematic just like addition. Pint (since version 0.6) will by default raise an error when a quantity with offset unit is used in these operations.

The `** 2` in the variance branch routes through `Quantity.__pow__` in `pint/quantity.py`, which contains the guard:

```python
if not self._is_multiplicative:
    if self._REGISTRY.autoconvert_offset_to_baseunit:
        new_self = self.to_root_units()
    else:
        raise OffsetUnitCalculusError(self._units)
```

So the error surfaces from the offset-unit guard in `__pow__` (and equivalently from the addition guard), not from a variance-specific check.

### Why it does not auto-convert to delta units

The `"delta"` and `"delta,div"` branches show the pattern Pint *does* use when a delta result is well-defined — they compute `(1 * first_input_units - 1 * first_input_units).units`, i.e. they exploit subtraction, which yields a delta unit:

> Subtraction of two temperatures given in offset units yields a *delta* unit

The `"variance"` branch deliberately does **not** use that subtraction-based delta path. It uses addition (`u + u`) followed by exponentiation. The reason is that variance is a statistic of the *values themselves*, not of differences between two temperatures. A variance of temperatures in degC is a squared temperature scale, and there is no unambiguous delta-unit result for it: the delta trick only produces a first-power delta unit, and squaring a delta unit is a different quantity from the square of an absolute temperature. Because the operation is genuinely ambiguous for offset units, Pint routes it through the same guard that governs addition and exponentiation rather than silently substituting a delta unit.

The escape hatch is the registry flag, not a delta substitution. Per `docs/nonmult.rst`:

> As an alternative to raising an error, pint can be configured to work more relaxed via setting the UnitRegistry parameter *autoconvert_offset_to_baseunit* to true. In this mode, pint behaves differently: … Before all other multiplications, all divisions and in case of exponentiation involving quantities with offset-units, pint will convert the quantities with offset units automatically to the corresponding base unit before performing the operation.

This matches the `__pow__` code path: when `autoconvert_offset_to_baseunit` is true, `new_self = self.to_root_units()` converts to the base unit (kelvin) instead of raising. So the auto-conversion that exists is to the *base* unit, not to a *delta* unit.

### Confirming tests

- `pint/testsuite/test_numpy_func.py::test_op_output_unit_variance` asserts `get_op_output_unit("variance", self.ureg.m) == self.ureg.m ** 2` and that `get_op_output_unit("variance", self.ureg.degC)` raises `OffsetUnitCalculusError`.
- `pint/testsuite/test_numpy.py::test_std_numpy_func` asserts `np.std(self.q_temperature)` raises `OffsetUnitCalculusError` (std is implemented via the same variance path).

### Summary

Variance on an offset unit raises `OffsetUnitCalculusError` because `get_op_output_unit`'s `"variance"` branch is defined as `(u + u) ** 2`, which invokes offset-unit addition and exponentiation — both of which Pint guards as ambiguous for offset units. Pint does not auto-convert to delta units here because a delta unit is only well-defined for differences (the `"delta"` branch uses subtraction), whereas variance is a squared absolute scale with no unambiguous delta-unit result; the only auto-conversion available is to the base unit, gated by `autoconvert_offset_to_baseunit`.

_5 piece(s) of evidence · 10.2s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q10

### Question

How does the UnitRegistry implement file-based definition loading with caching to support both resource files and external files across different environment contexts?

### Reference answer

The UnitRegistry implements file-based definition loading through a multi-layered architecture that handles both packaged resource files and external user files. The LazyRegistry class (pint/registry.py: line 2295-2325) provides delayed initialization by transforming itself into a UnitRegistry only when first accessed, ensuring efficient startup performance.

The core loading mechanism resides in BaseRegistry.load_definitions() (pint/registry.py: line 556-602), which branches its file handling strategy based on the is_resource parameter. Resource files are loaded using importlib.resources.read_binary() for reliable package access (line 575), while external files use standard file operations with open() (line 580). The method supports recursive @import directives with context-aware path resolution: resource imports keep the same is_resource flag, while external file imports resolve paths relative to the containing file's directory or the current working directory (lines 593-602).

The RegistryCache class (pint/registry.py: line 147-158) stores parsed dimensionality mappings, root unit relationships, and unit name lookups to eliminate redundant parsing. Cache construction occurs through _build_cache() (pint/registry.py: line 631-667), which uses the solve_dependencies function (pint/util.py: line 242-272) to build a topologically sorted dependency graph of unit definitions. This ensures units are processed in the correct order so that derived units can reference their base units.

The initialization process in _after_init() (pint/registry.py: line 301-310) demonstrates the dual-mode operation: an empty filename string triggers loading of the default resource file 'default_en.txt', while non-null filenames load external definition files. After loading definitions, the cache is built and the registry is marked as initialized. This design enables seamless switching between bundled definitions and user-provided files while maintaining consistent cache state.

### Our answer

# UnitRegistry file-based definition loading and caching

## Entry point: `BaseRegistry.load_definitions`

`pint/registry.py` defines `BaseRegistry.load_definitions(self, file, is_resource: bool = False)`. It accepts either a filename string or a line-iterable, and dispatches on the `is_resource` flag:

```python
if isinstance(file, str):
    try:
        if is_resource:
            rbytes = importlib.resources.read_binary(__package__, file)
            return self.load_definitions(
                StringIO(rbytes.decode("utf-8")), is_resource
            )
        else:
            with open(file, encoding="utf-8") as fp:
                return self.load_definitions(fp, is_resource)
    except (RedefinitionError, DefinitionSyntaxError) as e:
        if e.filename is None:
            e.filename = file
        raise e
    except Exception as e:
        msg = getattr(e, "message", "") or str(e)
        raise ValueError("While opening {}\n{}".format(file, msg))
```

Two distinct paths for a string argument:

- **Resource path** (`is_resource=True`): reads bytes via `importlib.resources.read_binary(__package__, file)`, decodes as UTF-8, wraps in `StringIO`, and recurses with `is_resource` still `True`. This is the mechanism used for the packaged `default_en.txt`.
- **External-file path** (`is_resource=False`): opens the path with `open(file, encoding="utf-8")` and recurses with the open file handle.

Both branches recurse into `load_definitions` with a non-string object, so the second half of the function handles the actual parsing.

## Parsing loop and `@import` resolution

Once `file` is not a string, the function wraps it in `SourceIterator(file)` and iterates `for no, line in ifile:`. Lines beginning with `@` (except `@alias`) are treated as directives:

- `@import`: the path is resolved differently depending on `is_resource`:
  - If `is_resource`, `path = line[7:].strip()` — the imported name is treated as another package resource.
  - Otherwise, `path = os.path.dirname(file.name)` (falling back to `os.getcwd()` on `AttributeError`), then `os.path.join(path, os.path.normpath(line[7:].strip()))` — i.e. relative to the importing file's directory.
  - Then `self.load_definitions(path, is_resource)` recurses, propagating the same `is_resource` flag.
- Other `@` directives are split with `_BLOCK_RE.split(line)` and looked up in `self._parsers`; an unknown directive raises `DefinitionSyntaxError("Unknown directive %s" % line, lineno=no)`.

Non-`@` lines are parsed with `Definition.from_string(line, self.non_int_type)` and passed to `self.define(...)`. `DefinitionSyntaxError` instances get `lineno` filled in if unset; other exceptions are logged via `logger.error`.

## Environment-context selection: `_after_init`

The choice between resource and external loading is made in `BaseRegistry._after_init`:

```python
def _after_init(self) -> None:
    """This should be called after all __init__"""

    if self._filename == "":
        self.load_definitions("default_en.txt", True)
    elif self._filename is not None:
        self.load_definitions(self._filename)

    self._build_cache()
    self._initialized = True
```

- `filename == ""` (the default) → `load_definitions("default_en.txt", True)`, i.e. the packaged resource path.
- `filename is not None` (a user-supplied path) → `load_definitions(self._filename)` with `is_resource` defaulting to `False`, i.e. the external-file path.
- `filename is None` → no definitions loaded, leaving the registry empty.

`_after_init` then calls `self._build_cache()` and sets `self._initialized = True`.

## Caching

`BaseRegistry.__init__` initializes `self._cache = RegistryCache()` (the class is defined at `pint/registry.py:147`; its body is not in the evidence). `_after_init` calls `self._build_cache()`, whose docstring is `"""Build a cache of dimensionality and base units."""` and which reassigns `self._cache = RegistryCache()`. The `_build_cache` body itself is not in the evidence, so the internal structure of `RegistryCache` and what `_build_cache` populates cannot be described from this evidence.

The module docstring also notes that `ContextRegistry` (which inherits from `BaseRegistry`) overrides `_build_cache`, and that `BaseRegistry` holds `#: Map contexts to RegistryCache` on `self._cache` — indicating the cache is keyed by context in the context-aware subclass. The bodies of `ContextRegistry._build_cache` and `RegistryCache` are not in the evidence.

## Test evidence

`pint/testsuite/test_unit.py::test_load` exercises both paths:

```python
data = pkg_resources.resource_filename(unit.__name__, "default_en.txt")
ureg1 = UnitRegistry()
ureg2 = UnitRegistry(data)
assert dir(ureg1) == dir(ureg2)
with pytest.raises(ValueError):
    UnitRegistry(None).load_definitions("notexisting")
```

This confirms that the default-resource registry (`UnitRegistry()`) and an explicitly-pathed registry (`UnitRegistry(data)`) produce the same `dir(...)`, and that a missing external file raises `ValueError` (matching the `except Exception` branch in `load_definitions`).

## Documentation

`docs/defining.rst` documents the user-facing contract: `ureg.load_definitions('/your/path/to/my_def.txt')` appends definitions, while `UnitRegistry('/your/path/to/default_es.txt')` replaces them via the constructor. It also documents `@alias` and `@import`-style directives at the file level, consistent with the parser branches above.

## Scope note

The evidence covers `load_definitions`, `_after_init`, the `BaseRegistry` class skeleton, the module docstring, the test, and the docs. The bodies of `RegistryCache`, `_build_cache`, `ContextRegistry._build_cache`, `SourceIterator`, and `BlockIterator` are not in the evidence, so the internal cache layout and the block-iteration mechanics cannot be stated beyond what is quoted above.

_6 piece(s) of evidence · 11.0s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_
