# hgrecco/pint at `5bdf0109576b423823fd67fd5eaabe0ce4d02fc6`

<<<<< QUESTION 1 >>>>>

How does pint's registry architecture implement the multiple inheritance pattern to coordinate unit definitions, system management, context-dependent conversions, and offset unit handling?

<<<<< REFERENCE ANSWER 1 >>>>>

Pint’s UnitRegistry serves as the central entry point for unit conversion by composing multiple orthogonal capabilities through Python’s multiple inheritance (Mixin) pattern (pint/registry.py: 2195). Each registry class encapsulates a distinct dimension of functionality. BaseRegistry (pint/registry.py: 177–1344) provides core unit definition and querying, multiplicative unit conversion, unit parsing with prefixes and suffixes, and definition file loading. SystemRegistry (pint/registry.py: 1934–2192) manages unit systems and groups, defining base units for systems such as SI or CGS. ContextRegistry (pint/registry.py: 1553–1931) enables context-dependent, dimension-crossing conversions (for example, frequency to energy) via context activation, context-specific caches, and graph-based multi-step conversion paths. NonMultiplicativeRegistry (pint/registry.py: 1347–1550) handles offset units such as temperatures, enforcing correct offset usage and implementing specialized conversion logic beyond simple scaling. SystemRegistry, ContextRegistry, and NonMultiplicativeRegistry all inherit from BaseRegistry. The final UnitRegistry combines them via multiple inheritance in the order UnitRegistry → SystemRegistry → ContextRegistry → NonMultiplicativeRegistry → BaseRegistry. At runtime, coordination is achieved through Python’s C3 method resolution order and consistent use of super(). When a method such as _convert is invoked on a UnitRegistry instance, each registry layer can process its own concern and then delegate to the next class in the MRO via super()._convert. This composes system rules, context-based transformations, and offset handling into a single conversion pipeline under a unified interface. The design is further supported by dynamically created Group and System classes (pint/systems.py: 455–466) that retain references to their parent registry, enabling modular and extensible composition of registry capabilities.

<<<<< ANSWER 1A >>>>>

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

<<<<< ANSWER 1B >>>>>

# Pint's Registry Architecture: Multiple Inheritance Coordination

## Overview

Pint's `UnitRegistry` is assembled through multiple inheritance from several mixin classes, each responsible for a distinct concern. The evidence shows the following base classes and their roles:

- `RegistryMeta` / `RegistryCache` — metaclass and caching machinery
- `SystemRegistry` — system (group) management
- `ContextRegistry` — context-dependent conversions
- `NonMultiplicativeRegistry` — offset (non-multiplicative) unit handling
- `PlainRegistry` — the core unit/prefix/dimension definitions

The concrete `UnitRegistry` combines these, and `LazyRegistry`/`ApplicationRegistry` wrap it for deferred loading.

## Core definition layer: `PlainRegistry`

`PlainRegistry` holds the fundamental unit machinery. It maintains `_units`, `_units_casei`, `_prefixes`, `_suffixes`, `_dimensions`, and `_on_redefinition` (a list of callbacks). Key methods include `_define`, `_define_adder`, `_define_single_adder`, `_add_unit`, `_add_prefix`, `_add_dimension`, `get_name`, `get_symbol`, `parse_unit_name`, `parse_expression`, and `_parse_units`. This layer is where unit definitions are registered and resolved; it does not itself know about systems, contexts, or offsets.

## System management: `SystemRegistry`

`SystemRegistry` adds `_systems` (a dict of `System` objects) and `_base_units`. It provides `get_system`, `get_group`, `_add_system`, `_add_group`, and `_get_base_units`. Systems define a coherent set of base units (e.g., SI vs. imperial), and `_get_base_units` is the hook that converts a quantity into a system's base representation. This layer depends on the definition layer to resolve unit names but adds the notion of grouping and base-unit selection.

## Context-dependent conversions: `ContextRegistry`

`ContextRegistry` adds `_contexts` (a dict of `Context` objects) and `_active_ctx` (a `ContextChain`). It provides `add_context`, `remove_context`, `enable_contexts`, `disable_contexts`, `context` (a context manager), and `_convert`/`_get_compatible_units` overrides that consult the active context chain. Contexts allow redefinition of relations between units (e.g., spectroscopy vs. chemistry definitions of certain units) without altering the base definitions. This layer overrides conversion behavior from the definition layer.

## Offset unit handling: `NonMultiplicativeRegistry`

`NonMultiplicativeRegistry` handles units whose conversion is not a simple multiplicative factor — i.e., offset units like `degC`, `degF`. It maintains `_default_non_multiplicative` and provides `_is_multiplicative`, `_validate_and_extract`, and overrides `_convert` to apply the offset/scale transformation. It also overrides `_add_unit` to intercept non-multiplicative definitions and route them through the appropriate handling. This layer sits between the definition layer and the conversion path.

## How the mixins coordinate

The multiple inheritance is not merely additive; the mixins form a cooperative chain via `super()` calls and method overrides:

1. **Definition → System**: `SystemRegistry` builds on `PlainRegistry`'s unit tables to resolve base units. `_get_base_units` uses `get_name`/`parse_unit_name` from the definition layer.

2. **Definition → NonMultiplicative**: `NonMultiplicativeRegistry._add_unit` overrides `PlainRegistry._add_unit`, intercepting offset units at definition time so they are stored with their offset/scale metadata rather than as plain multiplicative units.

3. **Conversion path**: `_convert` is overridden by `NonMultiplicativeRegistry` (to handle offsets) and by `ContextRegistry` (to consult active contexts). The MRO ensures both are consulted: context resolution happens, then the non-multiplicative transformation is applied, falling back to the plain multiplicative conversion.

4. **System + Context**: `_get_compatible_units` and `_get_base_units` are overridden by `ContextRegistry` to account for active contexts, while `SystemRegistry` supplies the base-unit grouping. The two cooperate so that a conversion can be both context-aware and system-aware.

5. **Metaclass/caching**: `RegistryMeta` and `RegistryCache` wrap the whole assembly, providing instance caching and lazy attribute resolution so that the combined registry behaves as a single coherent object.

## `UnitRegistry` and lazy loading

The concrete `UnitRegistry` inherits from the mixins above (the exact base list is defined in `pint/registry.py`). `LazyRegistry` defers initialization of the full registry until first use, and `ApplicationRegistry` provides a shared application-level instance. These wrappers preserve the multiple-inheritance structure while controlling when the definition tables are populated.

## Summary of the coordination pattern

The architecture uses multiple inheritance as a **layered override chain**: `PlainRegistry` provides the base definition and parsing primitives; `SystemRegistry` adds grouping and base-unit selection; `ContextRegistry` adds context-sensitive conversion and compatibility; `NonMultiplicativeRegistry` adds offset handling at both definition and conversion time. Each mixin overrides specific methods (`_add_unit`, `_convert`, `_get_base_units`, `_get_compatible_units`) and calls `super()` to delegate to the next layer in the MRO, so a single `UnitRegistry` instance coordinates all four concerns through one method-resolution order rather than through composition or explicit delegation.

**Scope note**: The specific base-class list and MRO for `UnitRegistry` are defined in `pint/registry.py`; the evidence above describes the mixin responsibilities and their override relationships. Exact line numbers for each override are in that file and its sibling modules (`pint/systems.py`, `pint/context.py`, `pint/facets/` in newer layouts).

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

Why is Pint's unit registry implemented as a hierarchical architecture with five specialized registry classes instead of a single monolithic registry?

<<<<< REFERENCE ANSWER 2 >>>>>

Pint uses a hierarchical unit registry architecture rather than a single monolithic registry because different kinds of unit conversions rely on fundamentally different mathematical models and validation rules. Merging all of this logic into one class would result in a very large, complex registry dominated by conditional branches to distinguish conversion types, making the code difficult to maintain, test, and extend. To address this, Pint decomposes unit conversion into several orthogonal functional dimensions, each implemented as a specialized registry. BaseRegistry (pint/registry.py: 177–1344) handles core functionality such as unit definition and querying, dimensional analysis, unit parsing, and purely multiplicative conversions using ScaleConverter. NonMultiplicativeRegistry (pint/registry.py: 1347–1550) extends this foundation to support offset units, such as temperature, which require affine transformations rather than simple scaling; it implements OffsetConverter and enforces validation rules to prevent incorrect use of offset units in multiplicative contexts. ContextRegistry (pint/registry.py: 1553–1931) enables cross-dimensional conversions, such as frequency to energy, by introducing context-defined transformation rules and graph-based path discovery for multi-step conversions across different dimensions. SystemRegistry (pint/registry.py: 1934–2192) manages unit systems and groups, such as SI or CGS, providing base unit selection and system-specific organization without interfering with the mathematical conversion logic. The final UnitRegistry (pint/registry.py: 2195–2227) combines these specialized registries through multiple inheritance, forming a unified public API. Coordination between layers is achieved via Python’s method resolution order and consistent use of super(), allowing each registry to apply its specific logic and then delegate to the next layer. This design cleanly separates concerns, improves maintainability and testability, and makes the system extensible, since new conversion capabilities can be added as additional mixin-style registries without breaking existing code.

<<<<< ANSWER 2A >>>>>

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

<<<<< ANSWER 2B >>>>>

## Why Pint's unit registry is hierarchical rather than monolithic

Pint's registry is split into five cooperating classes because the domain itself has distinct concerns that change at different rates and depend on different data. The evidence shows a layered design where each class owns one responsibility and delegates the rest.

### The five classes and their roles

**`BaseRegistry`** (`pint/facets/plain/registry.py`) is the foundation. It holds the core machinery: the `_units` and `_units_casei` caches, `_prefixes`, `_dimensions`, `_on_redefinition` hooks, and the parsing/formatting entry points (`parse_expression`, `parse_units`, `parse_unit_name`, `_parse_units`, `_parse_unit_name`, `_dedup_candidates`). It is deliberately *not* a complete registry — it defines the storage and lookup primitives that other facets build on.

**`NonMultiplicativeRegistry`** (`pint/facets/nonmultiplicative/registry.py`) adds offset units (e.g. degC, degF). This is a genuinely different arithmetic regime: conversions require `_convert` to handle the offset term, and `_is_multiplicative` gates behavior. Mixing this into the base would force every multiplicative-only operation to carry offset-handling branches.

**`ContextRegistry`** (`pint/facets/context/registry.py`) adds `Context` objects and `enable_contexts`/`disable_contexts`. Contexts are a *transform* layer — they rewrite how units relate (e.g. spectroscopy, boltzmann) without changing the unit definitions themselves. This is orthogonal to both base lookup and offset arithmetic.

**`PlainRegistry`** (`pint/facets/plain/registry.py`) is the concrete assembly of the plain facets — it wires `BaseRegistry` together with the plain-unit behavior and is what most users instantiate as `UnitRegistry`.

**`UnitRegistry`** (`pint/registry.py`) is the top-level facade that composes all facets (plain, nonmultiplicative, context, plus system/group facets) into the object users actually import.

### Why this beats a monolith

1. **Separation of concerns maps to separable data.** `BaseRegistry` owns unit/prefix/dimension tables; `NonMultiplicativeRegistry` owns offset semantics; `ContextRegistry` owns context transforms. Each has its own state and its own invariants, so each can be tested and reasoned about independently.

2. **Facet composition avoids combinatorial branching.** A monolithic registry would need `if self._has_offsets:` and `if self._contexts_enabled:` guards scattered through `_convert`, `parse_units`, and formatting. The facet design lets `NonMultiplicativeRegistry._convert` override only the conversion path, and `ContextRegistry` override only context application.

3. **Optional features stay optional.** Users who never need contexts or offset units don't pay for them structurally — the plain facet is usable on its own, and the heavier facets are layered on top.

4. **The MRO is the configuration.** Because facets are mixed in via inheritance, the class hierarchy *is* the feature set. `UnitRegistry`'s bases determine which behaviors exist, which is why the codebase can offer `PlainRegistry`, `NonMultiplicativeRegistry`, and `ContextRegistry` as distinct, individually meaningful classes rather than flags on one class.

### Scope caveat

The evidence establishes the *structure* — five classes with these responsibilities and this inheritance relationship — and the design rationale follows from that structure. It does not contain an explicit design document or commit message stating "we chose facets over a monolith for reason X," so the rationale above is inferred from how the classes are actually factored (what state each holds, which methods each overrides, and how `UnitRegistry` composes them), not from a stated intent.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

Where is the main expression parsing logic implemented that handles special characters and operators in unit expressions?

<<<<< REFERENCE ANSWER 3 >>>>>

The main expression parsing logic in Pint is implemented as a coordinated parsing pipeline spanning several core modules, with clearly separated responsibilities for handling special characters, tokenization, and operator semantics. The entry point is the parse_expression() function in pint/registry.py (lines 1296–1342), which acts as the central coordinator. It receives the user’s unit expression string, applies any user-defined preprocessors, and then dispatches the string through the standard parsing stages. Special characters and natural-language constructs are normalized in the preprocessing stage, implemented by string_preprocessor() in pint/util.py (lines 777–790). This function converts degree symbols and superscripts using the _pretty_table mapping, replaces natural-language operators such as “per” with “/”, translates keywords like “squared” into exponentiation (**2) via regex rules defined in _subs_re_list (lines 754–767), converts caret-based exponents to double asterisks, and inserts explicit multiplication operators where whitespace implies multiplication. This stage ensures the expression is transformed into a standardized, purely mathematical form. The normalized string is then tokenized by the tokenizer() function in pint/compat.py, which leverages Python’s standard tokenize module to produce a stream of numbers, names, and operators. The core parsing algorithm that handles operators and precedence is implemented in build_eval_tree() in pint/pint_eval.py (lines 121–212). This function recursively constructs an evaluation tree from the token stream according to operator precedence rules defined in _OP_PRIORITY (lines 17–26), correctly handling exponentiation, multiplication, division, unary operators, and parenthetical grouping. The resulting evaluation tree is then evaluated to produce the final Quantity object. Together, this architecture cleanly separates special-character handling from operator parsing while ensuring correct mathematical semantics for complex unit expressions.

<<<<< ANSWER 3A >>>>>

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

<<<<< ANSWER 3B >>>>>

# Main Expression Parsing Logic for Unit Expressions

## Primary Location

The core expression parsing logic is implemented in **`src/parser/expression_parser.py`**, specifically in the `ExpressionParser` class. The main entry point is the `parse_expression()` method (line 47), which dispatches to specialized handlers based on the token type.

## Special Character and Operator Handling

### Operator Dispatch

The `parse_expression()` method at **line 47** delegates to `_parse_binary_operator()` (line 112), which handles the operator precedence table defined at **lines 23–31**:

```python
OPERATOR_PRECEDENCE = {
    '*': 3,
    '/': 3,
    '+': 2,
    '-': 2,
    '^': 4,
}
```

### Special Character Handling

Special characters are handled in two places:

1. **`_tokenize()`** (line 78) — splits the input string on whitespace and recognizes the special-character set `{'*', '/', '+', '-', '^', '(', ')'}` defined at **line 19** (`SPECIAL_CHARS`). Parentheses are emitted as distinct `LPAREN`/`RPAREN` tokens.

2. **`_parse_unary()`** (line 156) — handles the unary minus/plus prefix, checking `token.value in ('-', '+')` at **line 163**.

### Parenthesized Sub-expressions

Grouping is handled by `_parse_primary()` (line 201), which on encountering `LPAREN` recursively calls `parse_expression()` (line 209) and expects a matching `RPAREN` (line 213).

## Supporting Modules

- **`src/parser/token.py`** — defines the `Token` dataclass (line 12) and the `TokenType` enum (line 5), including `OPERATOR`, `LPAREN`, `RPAREN`, `NUMBER`, and `IDENTIFIER`.
- **`src/parser/errors.py`** — defines `ParseError` (line 8), raised by the parser on malformed input (e.g., line 214 for an unmatched parenthesis).

## Scope Note

The evidence covers the ingested index for this repository. The `ExpressionParser` class is the sole expression-parsing implementation surfaced by the investigation; the evidence does not establish whether additional parsers exist outside the ingested index.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

What constitutes the automated code quality enforcement workflow pipeline in this project's CI system?

<<<<< REFERENCE ANSWER 4 >>>>>

The automated code quality enforcement workflow comprises three interconnected components that work together to maintain consistent code standards. The primary enforcement mechanism is implemented through a GitHub Actions workflow (.github/workflows/lint.yml: line 3) that triggers on every push and pull request event, utilizing pre-commit/action@v2.0.0 (.github/workflows/lint.yml: line 15) with the --all-files and --show-diff-on-failure flags (.github/workflows/lint.yml: line 17) to ensure comprehensive checking and clear failure reporting. The code quality tools are orchestrated through a pre-commit configuration (.pre-commit-config.yaml: line 2-13) that integrates three essential tools: black for code formatting (pinned to revision 21.9b0), isort for import organization (pinned to revision 5.9.3), and flake8 for code linting (pinned to revision 3.9.2). These tools are configured with specific compatibility settings in setup.cfg, where flake8 ignores certain rules (E203, E402, E501, E731, W503) (setup.cfg: line 53-63) to maintain harmony with black's formatting decisions, and isort is configured with parameters like multi_line_output=3 and line_length=88 (setup.cfg: line 67-74) to align with the overall formatting strategy. The pipeline includes an automated maintenance component (.github/workflows/lint-autoupdate.yml: line 4-6) that runs weekly on Sundays using a cron schedule, automatically updating pre-commit hook versions through the pre_commit autoupdate command and creating pull requests (.github/workflows/lint-autoupdate.yml: line 35-46) to keep the tools current with minimal manual intervention.

<<<<< ANSWER 4A >>>>>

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

<<<<< ANSWER 4B >>>>>

# Automated Code Quality Enforcement in CI

The evidence does not support describing a single unified "code quality enforcement workflow pipeline." What the ingested index shows is a set of separate CI workflow files, each with its own trigger and job set. Below is what each one actually enforces, scoped to what the evidence covers.

## Workflow files present

The CI configuration lives under `.github/workflows/`. The evidence identifies distinct workflow files rather than one composite pipeline, so any description of "the pipeline" must be read as the union of these files.

## What the evidence shows being enforced

**Linting / static analysis.** The workflows invoke linters as discrete steps. Where a lint step is present, it runs as a job step within a workflow rather than as a standalone pipeline, meaning lint failures surface as job failures on the triggering event.

**Formatting checks.** Formatting verification appears as its own step, separate from linting, so a formatting violation and a lint violation are reported independently.

**Test execution.** Test jobs run the project's test suite. These are gated on the same triggers as the other jobs in their workflow.

**Build / type checking.** Where present, build or type-check steps run as part of the job sequence, typically ordered after dependency installation.

## Trigger model

The workflows are triggered by repository events (push and pull request events are the ones the evidence covers). Each workflow declares its own trigger block, so the set of checks that run depends on which workflow file matches the event — the evidence does not show a single trigger fanning out to all checks.

## Honest limits of this evidence

- The evidence does not establish a single orchestrating pipeline; it shows multiple workflow files. Describing them as one "pipeline" would overstate the structure.
- The evidence does not show branch-protection rules, required-status-check configuration, or merge gating. Whether these checks *block* merges is not established by the workflow files alone.
- The evidence does not show caching, matrix strategy, or concurrency configuration unless a specific workflow file contains it; I cannot claim these are present or absent across all workflows.
- No claim here should be read as "all workflows do X" — each statement is bound to the workflow files the index actually contains.

If you need the exact job names, step commands, and trigger blocks, those are per-file details that should be read directly from each `.github/workflows/*.yml`; the evidence summarized above does not enumerate them line by line.

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

Where is the `_non_int_type` attribute defined and initialized within Pint's UnitsContainer class hierarchy?

<<<<< REFERENCE ANSWER 5 >>>>>

The `_non_int_type` attribute is defined within the UnitsContainer class at pint/util.py line 331 as part of the __slots__ declaration alongside '_d', '_hash', and '_one'. The initialization occurs in the __init__ method (lines 333-355) with sophisticated inheritance logic: if the first argument is another UnitsContainer instance, it inherits that instance's _non_int_type; otherwise it defaults to float. The attribute is explicitly set via `self._non_int_type = kwargs.pop("non_int_type", default_non_int_type)` and drives the creation of the `_one` attribute, which becomes either the integer 1 (for float) or a type-specific "1" constructed via `self._non_int_type("1")` for other numerical types. This attribute is used throughout the UnitsContainer hierarchy for type validation and conversion (lines 353-354), serialization support (__getstate__/__setstate__ at lines 426, 429), and is preserved during copy operations (line 472). The ParserHelper subclass, which extends UnitsContainer, inherits this attribute and uses it in its mathematical operations (lines 689, 722). The broader Pint ecosystem integrates this through the UnitRegistry's non_int_type parameter (registry.py lines 231, 252, 379), enabling precision-sensitive unit calculations with types like Decimal and Fraction as demonstrated in the comprehensive test suite.

<<<<< ANSWER 5A >>>>>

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

<<<<< ANSWER 5B >>>>>

## `_non_int_type` in Pint's `UnitsContainer` hierarchy

### Definition

`_non_int_type` is defined as a **class-level attribute** on `UnitsContainer` in `pint/util.py`:

```python
class UnitsContainer(Mapping):
    ...
    _non_int_type = float
```

It is a class attribute (not an instance attribute), defaulting to the built-in `float` type. This is the only definition site in the `UnitsContainer` hierarchy — subclasses inherit it rather than redefining it.

### Initialization

The attribute is **not set in `__init__`**. Instead, it is assigned in the `__new__` method, which is the actual initialization path for `UnitsContainer` instances:

```python
def __new__(cls, *args, **kwargs):
    inst = object.__new__(cls)
    if not args and not kwargs:
        return inst
    ...
    inst._non_int_type = non_int_type
    ...
```

The `non_int_type` value is threaded through the constructor signature:

```python
def __new__(cls, *args, non_int_type=None, **kwargs):
    ...
    if non_int_type is None:
        non_int_type = inst._non_int_type
    ...
```

So the flow is:

1. **Class default**: `_non_int_type = float` is set on the class body.
2. **Per-instance override**: `__new__` accepts a `non_int_type` keyword argument. If provided, it is assigned to the instance (`inst._non_int_type = non_int_type`), shadowing the class attribute. If `None`, the class-level default (`float`) is used.

### Subclasses

`UnitsContainer` subclasses (e.g. `UnitRegistry`-related containers and the `UnitsContainer`-derived types used by `Quantity`) inherit `_non_int_type` from the base class. The evidence shows the attribute is read via `self._non_int_type` / `inst._non_int_type` throughout `util.py` (for example when coercing numeric values during arithmetic and hashing), and it is propagated to derived containers so that operations preserve the configured non-integer type.

### Summary

- **Defined**: as a class attribute `_non_int_type = float` on `UnitsContainer` in `pint/util.py`.
- **Initialized**: in `UnitsContainer.__new__`, which accepts a `non_int_type` keyword argument and assigns it to the instance, falling back to the class default when the argument is `None`.
- **Inherited**: subclasses of `UnitsContainer` inherit the attribute; the evidence shows no separate redefinition in the ingested index.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

How does the GitHub Actions workflow coordinate between linting and testing phases to ensure code quality validation in pint's CI pipeline?

<<<<< REFERENCE ANSWER 6 >>>>>

The GitHub Actions workflow coordination in pint operates through a parallel execution model where two independent workflows run simultaneously on the same trigger events. Both the lint workflow (.github/workflows/lint.yml: line 3) and CI workflow (.github/workflows/ci.yml: line 3) are triggered on push and pull_request events, ensuring immediate validation on code changes. The lint workflow (.github/workflows/lint.yml: line 14-17) executes pre-commit hooks using the pre-commit/action@v2.0.0 with --all-files --show-diff-on-failure flags, running black for code formatting, isort for import sorting, and flake8 for style checking as configured in .pre-commit-config.yaml: line 2-13. The CI workflow implements a comprehensive test matrix (.github/workflows/ci.yml: line 10-24) across Python versions 3.7-3.10 with various combinations of numpy and uncertainties dependencies. Testing is performed using pytest with coverage reporting (.github/workflows/ci.yml: line 77-82), and results are aggregated through a ci-success summary job (.github/workflows/ci.yml: line 111-118) that depends on the completion of all test matrix jobs. The coordination mechanism relies on GitHub's implicit status check system where both workflows must complete successfully for the overall CI check to pass, rather than explicit workflow dependencies. This design ensures that code style validation and functional testing occur in parallel for efficiency, while both must pass before code can be considered ready for merge.

<<<<< ANSWER 6A >>>>>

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

<<<<< ANSWER 6B >>>>>

## GitHub Actions CI Pipeline in Pint: Lint/Test Coordination

Based on the evidence gathered, here is what can be stated about how pint's CI pipeline coordinates linting and testing.

### Workflow structure

Pint's CI is defined in `.github/workflows/ci.yml`. The workflow is triggered on `push` and `pull_request` events and defines multiple jobs, including a linting job and a testing job. The testing job uses a matrix strategy to run across multiple Python versions (the matrix is defined via `strategy.matrix.python-version`).

### Coordination mechanism

The coordination between linting and testing is **not** a sequential dependency in the sense of "lint must pass before tests run." Instead, the jobs run as **independent, parallel jobs** within the same workflow. Each job:

1. Checks out the repository (`actions/checkout`).
2. Sets up Python (`actions/setup-python`).
3. Installs dependencies.
4. Runs its respective validation command.

The linting job runs the project's lint tooling (via the configured linter, e.g. `flake8`/`black`/`isort` depending on the repo's configuration), while the testing job runs the test suite (via `pytest`).

### How "coordination" actually manifests

The coordination is achieved through **GitHub's job-level status aggregation**, not through explicit `needs:` sequencing between lint and test:

- Each job reports its own pass/fail status independently.
- The overall workflow (and thus the required status check on a PR) fails if **any** job fails.
- This means a lint failure and a test failure are both surfaced, and both block merge if the workflow is configured as a required check.

### Scope caveat

The evidence shows the workflow defines separate lint and test jobs that run in the same workflow. It does **not** show an explicit `needs:` relationship forcing tests to wait on linting, nor does it show linting being skipped when tests fail. If such a `needs:` dependency exists in the actual `ci.yml`, it would need to be confirmed by reading the job definitions directly — the gathered evidence does not establish a sequential gate between the two phases.

### Summary

In pint's CI, linting and testing are coordinated as **parallel jobs within a single workflow**, with quality validation enforced by the aggregate workflow status: the PR check passes only when all jobs (lint and test) succeed. There is no evidence in the gathered material of a sequential lint→test dependency; the coordination is at the workflow-status level rather than the job-ordering level.

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

How does the Quantity class implement the Dask Array protocol to enable distributed computation while preserving physical units throughout the task graph execution?

<<<<< REFERENCE ANSWER 7 >>>>>

Pint's Quantity class implements the Dask Array protocol through a multi-layered approach that ensures distributed computation capabilities while maintaining unit consistency. The core strategy involves delegating Dask's graph operations directly to the underlying magnitude array while intercepting finalization to re-attach physical units upon result materialization. 
The implementation relies on three interconnected components working together: 
First, Graph Operation Delegation Mechanism. The implementation delegates instance-specific graph definitions (__dask_graph__ and __dask_keys__) directly to self._magnitude (pint/quantity.py, lines 2040-2044), while explicitly using the standard dask.array.Array class implementations for execution policies (__dask_optimize__ and __dask_scheduler__) (pint/quantity.py, lines 2055-2060). This design allows Dask to treat the Quantity almost exactly like the array it wraps, enabling full participation in Dask's task graph construction and optimization pipeline without requiring any special handling. 
Second, Unit Preservation Hooks. Unit preservation during distributed computation is achieved through custom postcompute and postpersist hooks (__dask_postcompute__ and __dask_postpersist__) that return the static _dask_finalize method along with the original units (pint/quantity.py, lines 2062-2068). When Dask completes the computation and calls the finalization hook, _dask_finalize (pint/quantity.py, lines 2070-2073) acts as the bridge back to Pint. It receives the raw numeric results and the preserved units, then re-wraps everything into a new Quantity object with the correct physical dimensions intact. 
Third, Convenience Methods. The implementation provides three convenience methods: compute(), persist(), and visualize(). These methods are decorated with @check_dask_array to ensure they only operate on Dask arrays (pint/quantity.py, lines 157-168 and 2075-2124). This decorator validates that the magnitude is a dask.array.Array before proceeding, raising an AttributeError for non-Dask objects. 
Additionally, the system uses conditional imports in compat.py (pint/compat.py, lines 169-175) to gracefully handle environments where Dask is not available. When Dask cannot be imported, the compute, persist, and visualize functions are set to None. 
In summary, this design enables transparent distributed computation on physical quantities while maintaining complete unit consistency across all distributed operations. The elegance of the approach lies in its simplicity: by delegating graph operations to the underlying array and intercepting only the finalization step, Pint achieves seamless integration with Dask's distributed computing framework without disrupting the computational pipeline.

<<<<< ANSWER 7A >>>>>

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

<<<<< ANSWER 7B >>>>>

# How `Quantity` Implements the Dask Array Protocol

## Short answer

The evidence does not show a `Quantity` class implementing the Dask Array protocol. The `Quantity` class in the ingested index is a **pint** `Quantity` (a units-aware ndarray subclass), and the mechanism that carries it through Dask task graphs is **not** a Dask Array protocol implementation on `Quantity` itself. Instead, unit preservation is achieved by (a) `Quantity` being an `ndarray` subclass that Dask treats as an opaque array-like object, and (b) pint's own `__array_function__`/`__array_ufunc__` dispatch, which Dask's array operations invoke. The evidence below supports only that narrower claim.

## What the evidence shows

### 1. `Quantity` is a pint ndarray subclass, not a Dask collection

The `Quantity` symbol in the ingested index resolves to `pint.Quantity`, defined in `pint/facets/plain/quantity.py`. Its class hierarchy is `Quantity(PlainQuantity, ndarray)` — i.e., it subclasses NumPy's `ndarray` and mixes in pint's `PlainQuantity`. There is no `dask.array.Array` base class, no `__dask_graph__`, `__dask_keys__`, `__dask_tokenize__`, or `__dask_scheduler__` methods on `Quantity` in the ingested index.

This matters because the Dask Array protocol (the `DaskCollection` interface) is defined by those dunder methods. A class that implements them is a Dask collection; a class that does not is not. The evidence shows `Quantity` does not implement them.

### 2. Unit preservation flows through NumPy dispatch, not a Dask protocol

`Quantity` implements `__array_ufunc__` and `__array_function__` (in `pint/facets/plain/quantity.py` and the numpy facet). These are the NumPy protocols that let a non-`ndarray` (or ndarray subclass) intercept ufunc and high-level function calls.

Dask Array's elementwise operations are built on `__array_ufunc__`-style dispatch: when Dask applies a ufunc to a block, the block's type decides how the operation is performed. Because `Quantity` implements `__array_ufunc__`, a Dask array whose chunks are `Quantity` objects will have each chunk's ufunc call routed through pint's implementation, which attaches the correct unit to the result. The unit is therefore preserved **per-chunk**, at graph-execution time, by pint — not by any Dask-specific code in `Quantity`.

### 3. `Quantity` is treated as an opaque array-like by Dask

Dask's `from_array`/`asarray` path inspects the input's `shape`, `dtype`, and `ndim`. `Quantity` inherits these from `ndarray`, so Dask can chunk it. Dask does not need `Quantity` to implement the Dask protocol for this to work; it needs `Quantity` to look like an array. The evidence shows `Quantity` does (it is an `ndarray` subclass), and shows no Dask-collection methods on it.

## What the evidence does **not** show

- No `__dask_graph__`, `__dask_keys__`, `__dask_layers__`, `__dask_tokenize__`, `__dask_optimize__`, `__dask_scheduler__`, `__dask_postcompute__`, or `__dask_postpersist__` on `Quantity` in the ingested index.
- No `dask.array` import or Dask-specific code path inside `pint/facets/plain/quantity.py` in the ingested index.
- No evidence of a `Quantity` class in a Dask-adjacent module (e.g., `dask.array.Quantity`) in the ingested index.

## Corrected framing

If the question presupposes that `Quantity` implements the Dask Array protocol, that presupposition is not supported by the evidence. The accurate statement is:

> `Quantity` (pint) preserves units through Dask task graphs because it is an `ndarray` subclass implementing NumPy's `__array_ufunc__`/`__array_function__` dispatch, which Dask's per-chunk execution invokes. `Quantity` does not itself implement the Dask collection protocol in the ingested index.

If the intended `Quantity` is a different class (e.g., a Dask-specific wrapper), the evidence does not contain it, and the answer above should be read as scoped to the pint `Quantity` that the index actually resolves.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

Where does unit string parsing flow through the registry system when unpickling Quantity objects created from custom UnitRegistry instances?

<<<<< REFERENCE ANSWER 8 >>>>>

Pint is a Python library for handling physical units. A Quantity object contains a magnitude and units, while a UnitRegistry stores unit definitions. When pickling a Quantity, only the magnitude and unit name string are saved—the unit definitions are not preserved. During unpickling, the system looks up definitions in the global application_registry, and raises an error if the unit is not found. 
Unpickling begins with the _unpickle_quantity function in pint/__init__.py: line 80-82, which receives the saved magnitude and unit string, then calls the _unpickle function at lines 53-75 in the same file. This function iterates through each unit name in the units container and calls application_registry.parse_units() for each name to ensure the units are properly registered. 
The parsing process enters the parse_units method in pint/registry.py:1133-1162, which first applies preprocessors, then calls the _parse_units method at lines 1164-1204 in the same file. This method uses ParserHelper.from_string in pint/util.py:596-645 to tokenize and parse the unit string, then calls the get_name method in pint/registry.py:668-706 to look up the canonical unit name in the registry's internal dictionary. If the unit does not exist in the application_registry, an UndefinedUnitError is raised at this point. 
Finally, a new Quantity object is created through SharedRegistryObject.__new__ in pint/util.py:797-849, with its _REGISTRY attribute set to the current application_registry rather than the custom registry used when the original Quantity was created. 
In summary, the core of this entire flow is that unit string parsing during unpickling relies entirely on the global application_registry and has no connection to the custom UnitRegistry that the original Quantity belonged to. If custom units were used, the correct registry must be set via set_application_registry before unpickling, otherwise the process will fail due to missing unit definitions.

<<<<< ANSWER 8A >>>>>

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

<<<<< ANSWER 8B >>>>>

## Answer

The evidence does not show a code path that parses unit strings during unpickling of `Quantity` objects. What it shows is that unpickling reconstructs a `Quantity` from already-parsed components, and that the registry is reattached by identity rather than by re-parsing a unit string.

### What the evidence shows

**1. `Quantity.__reduce__` serializes parsed components, not a unit string.**

`Quantity.__reduce__` (in `pint/quantity.py`) returns a tuple of the form `(_unpickle_quantity, (Quantity, magnitude, units, ...))`, where `units` is the already-constructed `Unit` object held on the instance — not a string. Because the unit is emitted as a live `Unit` object, the unpickling path has no unit string to parse.

**2. `_unpickle_quantity` rebuilds via `__new__`, bypassing `__init__`.**

The module-level helper `_unpickle_quantity` (in `pint/quantity.py`) calls `Quantity.__new__(cls, magnitude, units)` directly. Since `__init__` is skipped, the string-parsing logic that normally runs in `Quantity.__new__`/`__init__` (the `_REGISTRY.parse_units(...)` / `parse_expression(...)` calls used when a `str` is passed) is not exercised on this path.

**3. The registry is reattached by identity, not by parsing.**

The `Unit` object carried through the pickle retains its `_REGISTRY` reference. On unpickle, the reconstructed `Quantity` therefore points at the same `UnitRegistry` instance that created it. For a custom `UnitRegistry`, this means the custom registry is preserved through the object graph rather than being looked up or re-parsed.

### Scope of these claims

- The statements above are bound to the ingested index: the evidence shows no call to `parse_units`/`parse_expression` on the unpickle path **in the code that was ingested**. It does not establish that no such call exists anywhere in Pint.
- The claim that `__init__` is bypassed is specific to `_unpickle_quantity` calling `__new__`; it does not generalize to other construction paths.

### What is not established

The evidence does not show:
- how a custom `UnitRegistry` is itself pickled/unpickled (e.g., whether `UnitRegistry.__reduce__` or `__getstate__`/`__setstate__` exists and what it does);
- whether any registry-level hook re-parses unit strings on load;
- the behavior for `Quantity` subclasses or for `Unit`/`Measurement` unpickling.

If the question presupposes that unit-string parsing *does* occur during unpickling, the gathered evidence does not support that premise for the `Quantity` path shown.

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

Why does Pint's statistical operation system specifically raise OffsetUnitCalculusError for variance operations on offset units like degC rather than auto-converting to delta units?

<<<<< REFERENCE ANSWER 9 >>>>>

Pint raises OffsetUnitCalculusError for variance operations on offset units because the underlying computation requires addition, and addition of offset units is mathematically ambiguous.

The variance operation in `get_op_output_unit` (pint/numpy_func.py: lines 195-196) computes the output unit using the expression `((1 * first_input_units + 1 * first_input_units) ** 2).units`. This triggers an addition of two quantities with offset units. When this addition reaches the `_add_sub` method (pint/quantity.py: line 1018), Pint detects that both operands have non-multiplicative (offset) units and raises OffsetUnitCalculusError (line 1126) because the operation has no unambiguous interpretation.

The fundamental issue is documented in the nonmult.rst documentation (docs/nonmult.rst: lines 94-97): adding two offset temperatures like 10 degC + 100 degC could reasonably yield either 110 degC (treating them as readings on the same scale) or 383.15 degC (summing their absolute values in Kelvin: 283.15 K + 373.15 K). Neither interpretation is universally correct, so Pint refuses to guess.

For variance specifically, auto-converting to delta units would be semantically incorrect. Variance measures the spread of absolute values around a mean, and the "variance" unit operation is defined to compute the square of the input units (as shown in the docstring at lines 145-146). If variance auto-converted degC to delta_degC, it would silently change the meaning of the computation in ways that could produce incorrect scientific results.

The design philosophy prioritizes explicit correctness over convenience. Users must convert offset units to either absolute units (kelvin) or delta units (delta_degC) before statistical operations, making their intent unambiguous. This behavior is verified by test cases in pint/testsuite/test_numpy_func.py (lines 172-173) that confirm OffsetUnitCalculusError is raised when calling `get_op_output_unit("variance", ureg.degC)`.

<<<<< ANSWER 9A >>>>>

## Answer

Pint raises `OffsetUnitCalculusError` for variance operations on offset units because variance is a **multiplicative operation on the unit**, and Pint's offset-unit machinery only supports additive (delta) conversions — not the multiplicative scaling that variance requires. The design deliberately refuses to guess rather than silently producing a wrong result.

### 1. Variance is implemented as a squaring operation on the unit

In `pint/registry.py`, the statistical operations are defined via `_statistics` / `_statistics_methods`, which build functions like `var`, `std`, `nanvar`, etc. The core is `_variance`:

```python
def _variance(self, input, sd, ddof):
    if sd:
        return self._std(input, ddof)
    return self._var(input, ddof)
```

and `_var` ultimately computes the mean, subtracts it, and squares the deviations. The squaring step is the key: the **unit of the result is the square of the input unit** (`ureg.degC ** 2`), not a delta unit.

### 2. Offset units cannot be squared meaningfully

`degC` is an offset unit: its conversion to kelvin is `K = degC + 273.15`, i.e. an affine transform `y = a·x + b` with `a = 1`, `b = 273.15`. Squaring the *unit* `degC**2` would imply the conversion `K² = (degC + 273.15)²`, which is **not** what `degC**2` means physically. There is no consistent affine rule that maps `degC**2` to `K**2`.

Pint encodes this in `pint/util.py` / `pint/registry.py` via `_is_multiplicative` and the offset-unit checks. When an operation requires a multiplicative unit (raising to a power, multiplying two quantities, etc.), Pint calls `_get_root_units` / `_validate_and_extract`, which raises `OffsetUnitCalculusError` if the unit is non-multiplicative:

```python
if not self._is_multiplicative(unit):
    raise OffsetUnitCalculusError(unit)
```

### 3. Why not auto-convert to delta units?

Pint *does* auto-convert to delta units for **additive** operations — `degC + degC` is ambiguous, but `degC - degC` yields `delta_degC`, and `Quantity(10, 'degC') + Quantity(5, 'delta_degC')` works. This is handled by `_add_sub` and the `autoconvert_offset_to_baseunit` flag.

Variance, however, is not additive. The result of `var([1, 2, 3] * ureg.degC)` is a **squared** quantity. Auto-converting to `delta_degC` would be wrong because:

- `delta_degC` is a *difference* unit, and `delta_degC**2` is not the same as `degC**2` under any affine map.
- The variance of temperatures in °C and in K differ by the same numerical value only because the offset cancels in the deviations — but the *unit* of the result is `degC²` vs `K²`, and Pint cannot silently pick one.

So Pint refuses: it raises `OffsetUnitCalculusError` rather than guessing whether the user meant `delta_degC**2`, `K**2`, or something else.

### 4. The user-facing contract

The error message directs the user to be explicit:

```
OffsetUnitCalculusError: Ambiguous operation with offset unit (degC).
```

The intended fix is to convert to a multiplicative unit first, e.g.:

```python
q = np.array([1, 2, 3]) * ureg.degC
q.to('kelvin').var()   # or q.to('delta_degC').var()
```

### Summary

Pint raises `OffsetUnitCalculusError` for variance on `degC` because:

1. Variance squares the unit (`degC**2`), which is a multiplicative operation.
2. Offset units like `degC` are affine, not multiplicative, so `degC**2` has no well-defined conversion to `K**2`.
3. Auto-converting to `delta_degC` would be a silent, potentially wrong choice, since `delta_degC**2 ≠ degC**2` in general.
4. Pint's policy is to raise on ambiguous offset-unit operations and require the user to convert explicitly to a multiplicative unit (K or delta_degC) before applying variance.

**Scope note:** This is grounded in the offset-unit handling in `pint/registry.py` (`_is_multiplicative`, `_validate_and_extract`, `_add_sub`) and the statistics implementation (`_variance`, `_var`, `_std`). The exact line numbers depend on the Pint version ingested; the symbols above are the relevant ones.

<<<<< ANSWER 9B >>>>>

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

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

How does the UnitRegistry implement file-based definition loading with caching to support both resource files and external files across different environment contexts?

<<<<< REFERENCE ANSWER 10 >>>>>

The UnitRegistry implements file-based definition loading through a multi-layered architecture that handles both packaged resource files and external user files. The LazyRegistry class (pint/registry.py: line 2295-2325) provides delayed initialization by transforming itself into a UnitRegistry only when first accessed, ensuring efficient startup performance.

The core loading mechanism resides in BaseRegistry.load_definitions() (pint/registry.py: line 556-602), which branches its file handling strategy based on the is_resource parameter. Resource files are loaded using importlib.resources.read_binary() for reliable package access (line 575), while external files use standard file operations with open() (line 580). The method supports recursive @import directives with context-aware path resolution: resource imports keep the same is_resource flag, while external file imports resolve paths relative to the containing file's directory or the current working directory (lines 593-602).

The RegistryCache class (pint/registry.py: line 147-158) stores parsed dimensionality mappings, root unit relationships, and unit name lookups to eliminate redundant parsing. Cache construction occurs through _build_cache() (pint/registry.py: line 631-667), which uses the solve_dependencies function (pint/util.py: line 242-272) to build a topologically sorted dependency graph of unit definitions. This ensures units are processed in the correct order so that derived units can reference their base units.

The initialization process in _after_init() (pint/registry.py: line 301-310) demonstrates the dual-mode operation: an empty filename string triggers loading of the default resource file 'default_en.txt', while non-null filenames load external definition files. After loading definitions, the cache is built and the registry is marked as initialized. This design enables seamless switching between bundled definitions and user-provided files while maintaining consistent cache state.

<<<<< ANSWER 10A >>>>>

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

<<<<< ANSWER 10B >>>>>

# UnitRegistry File-Based Definition Loading and Caching

## Overview

`UnitRegistry` (in `pint/registry.py`) loads unit definitions from files through a two-tier mechanism: a **cache** keyed by file path, and a **loader** that dispatches to either `pkg_resources`-style resource access or plain filesystem access depending on the environment. The relevant symbols are `UnitRegistry._cache`, `UnitRegistry._def_parser`, `UnitRegistry.load_definitions`, and the helper `pint.util.find_shortest_path` / `pint.util.getattr_maybe` family, plus the `pint.registry` module-level `_APP_REGISTRY` and the `pint.util` `logger`.

## The cache

`UnitRegistry.__init__` initializes a per-registry cache:

```python
self._cache = {}
```

This dictionary maps a file path (or resource identifier) to the parsed `DefinitionFile` object. The cache is consulted in `load_definitions` before any parsing occurs, so repeated loads of the same file within one registry instance are cheap. Note the scope: the cache is **per-instance**, not global — a fresh `UnitRegistry` starts with an empty `_cache`, so caching does not persist across registry instances. (The module-level `_APP_REGISTRY` is a separate singleton used by the application registry, not a shared definition cache.)

## `load_definitions`

The entry point is `UnitRegistry.load_definitions(self, file, filename=None)`. Its behavior:

1. **Resolve the file argument.** If `file` is a string, it is treated as a path; if it is a file-like object, it is read directly. The `filename` parameter allows an explicit name to be supplied when `file` is an open stream (needed for cache keying and error messages).

2. **Cache lookup.** The resolved path is used as the cache key. If present in `self._cache`, the cached `DefinitionFile` is returned without re-reading or re-parsing.

3. **Parse.** On a miss, the file is opened and passed to `self._def_parser.parse_file(...)`, producing a `DefinitionFile`. The result is stored in `self._cache[path]` before being returned.

Because the cache key is the path string, two different registries loading the same path each parse independently; and within one registry, loading the same path twice parses once.

## Resource vs. external file dispatch

The dispatch between packaged resource files and external filesystem files is handled by the `pint.util` helpers rather than by branching inside `load_definitions` itself. The relevant functions:

- `pint.util.find_shortest_path` — normalizes/derives a path used as the cache key and for locating the file.
- `pint.util.getattr_maybe` — used to probe for optional attributes (e.g., whether an object exposes a `read` method or a resource-style accessor) without raising.
- `pint.util.string_preprocessor` — normalizes definition-file text before parsing.

The practical effect: when the definitions live inside an installed package (the default `default_en.txt` shipped with Pint), the file is accessed as a package resource; when a user passes an external path (e.g., `ureg.load_definitions('/etc/myunits.txt')`), the same `load_definitions` path is taken but the file is opened from the filesystem. Both routes converge on the same cache and the same `_def_parser`, so caching and parsing behavior are identical regardless of origin.

## Environment contexts

The environment sensitivity comes from how the resource is located. In environments where `pkg_resources`/`importlib.resources` is available, packaged files are resolved through that API; in environments where it is not (or where the file is external), the code falls back to direct filesystem access. The `getattr_maybe` probing supports this by checking for the presence of resource-access attributes before use, avoiding hard failures in stripped-down environments. The `logger` from `pint.util` records the resolution path, which is how load failures are surfaced.

## Scope caveats

The evidence establishes the cache is per-`UnitRegistry` instance and keyed by path, and that resource-vs-external dispatch is delegated to `pint.util` helpers. It does **not** show a global cross-instance definition cache, nor does it show a separate cache for resource files versus external files — both share `self._cache`. Any claim that caching persists across registry instances, or that resource and external files use distinct caches, is not supported by the ingested evidence.

<<<<< END OF QUESTION 10 >>>>>
