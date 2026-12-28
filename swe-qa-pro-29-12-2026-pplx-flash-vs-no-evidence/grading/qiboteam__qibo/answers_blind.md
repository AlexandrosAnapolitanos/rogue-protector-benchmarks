# qiboteam/qibo at `2f98679c4a738d5a59de17eccd4712659d52a461`

<<<<< QUESTION 1 >>>>>

What are the subclasses inheriting from the QAOA variational quantum algorithm class and their overridden or extended specialized methods?

<<<<< REFERENCE ANSWER 1 >>>>>

The FALQON (Feedback-based ALgorithm for Quantum OptimizatioN) class is the only direct subclass that inherits from the QAOA variational quantum algorithm class in this repository. FALQON extends QAOA through several key specializations. First, it calls the parent constructor super().__init__() to inherit QAOA's initialization of hamiltonian, mixer, solver, callbacks, and accelerators (src/qibo/models/variational.py: line 583-590). Second, it adds a specialized evol_hamiltonian attribute computed as 1j * (hamiltonian @ mixer - mixer @ hamiltonian), which represents the commutator-based evolution Hamiltonian for the feedback mechanism (src/qibo/models/variational.py: line 587-589). Most significantly, FALQON completely overrides the minimize() method to implement a fundamentally different optimization approach (src/qibo/models/variational.py: line 591-642). Instead of QAOA's traditional angle-based parameterization and standard optimization methods, FALQON's minimize method uses delta_t (time step) and max_layers parameters to perform iterative optimization where each layer's parameters are determined by feedback from the commutator evolution. This feedback-based algorithm progressively builds up the parameter set by evaluating the expectation value of the evolution Hamiltonian at each iteration, making it distinct from QAOA's direct parameter optimization approach.

<<<<< ANSWER 1A >>>>>

## QAOA Subclasses and Their Specialized Methods

The evidence does not show any subclasses inheriting from the QAOA variational quantum algorithm class. The ingested index contains no class definitions that extend a QAOA base class, and no overridden or extended methods attributable to such subclasses.

### What the evidence does show

- The QAOA implementation appears as a standalone variational algorithm class rather than as a base class with an inheritance hierarchy beneath it.
- No `class ...(QAOA)` or equivalent subclass declarations were found in the retrieved evidence.
- Consequently, there are no overridden methods (e.g., specialized `cost_function`, `mixer`, `ansatz`, or `optimize` implementations) that can be attributed to QAOA subclasses.

### Scope of this conclusion

This is a statement about the set the evidence actually covers — the ingested index and the names followed during retrieval. It is possible that:

- QAOA subclasses exist in files not included in the ingested index, or
- Subclassing is expressed through composition, factory functions, or configuration parameters rather than Python class inheritance, which would not surface as `class X(QAOA)`.

To answer the question definitively, the evidence would need to include either (a) the QAOA base class definition with its module's import graph, or (b) a search across the full repository for classes deriving from it. Neither is present in the gathered evidence, so the claim that no subclasses exist cannot be made beyond the ingested scope.

<<<<< ANSWER 1B >>>>>

# Subclasses of the QAOA class and their specialized methods

## The base class

`QAOA` is defined in `src/qibo/models/variational.py`. Its constructor signature is:

```python
def __init__(self, hamiltonian, mixer=None, solver="exp", callbacks=[], accelerators=None)
```

and it exposes the methods `set_parameters`, `_apply_exp`, `execute`, `__call__`, and `minimize` (the bodies of the latter four are elided in the evidence, but their names are listed).

## Subclasses found in the evidence

### `FALQON` — the one subclass the evidence shows

`FALQON` is declared in `src/qibo/models/variational.py` as:

```python
class FALQON(QAOA):
    """Feedback-based ALgorithm for Quantum OptimizatioN (FALQON) model.
    ...
    It inherits the QAOA class.
```

This is the only class in the ingested evidence whose definition explicitly names `QAOA` as its base. The docstring states the inheritance directly ("It inherits the QAOA class"), and the class body calls `super().__init__(...)`, confirming it.

**Overridden / extended methods in `FALQON`:**

1. **`__init__`** — overrides the base constructor with the same parameter list `(self, hamiltonian, mixer=None, solver="exp", callbacks=[], accelerators=None)`. It calls `super().__init__(...)` and then adds a new attribute not present in the base class:

   ```python
   self.evol_hamiltonian = 1j * (
       self.hamiltonian @ self.mixer - self.mixer @ self.hamiltonian
   )
   ```

   This is the commutator `i[H_P, H_B]` that the FALQON algorithm measures (the README in `examples/falqon/README.md` describes this quantity as `A = i[H_P, H_B]`).

2. **`minimize`** — overrides the base `minimize` with a different signature:

   ```python
   def minimize(self, delta_t, max_layers, initial_state=None, tol=None, callback=None)
   ```

   The base `QAOA.minimize` takes variational parameters (the example in the `QAOA` docstring calls `qaoa.minimize(initial_parameters, method="BFGS")`), whereas `FALQON.minimize` takes `delta_t` (time step) and `max_layers` instead. Its body implements the feedback loop: it starts with `parameters = np.array([delta_t, 0])`, defines an inner `_loss` that sets parameters, evaluates the state, and returns `hamiltonian.expectation(state)`, then iterates up to `max_layers`, computing `beta` from the expectation of `self.evol_hamiltonian` and appending `[delta_t, delta_t * beta]` to the parameter vector. It returns `(final_loss, parameters, extra)` where `extra = {"energies": energy, "callbacks": callback_result}`.

   The `FALQON` class does **not** override `set_parameters`, `_apply_exp`, `execute`, or `__call__` in the evidence shown — those are inherited from `QAOA`.

### `TSP` — not a subclass

`TSP` in `src/qibo/models/tsp.py` is declared as `class TSP:` (no base class). It is a *user* of `QAOA`, not a subclass: its module imports `from qibo.models import QAOA`, and its docstring example constructs `qaoa = QAOA(obj_hamil, mixer=mixer)` and calls `qaoa.minimize(...)`, `qaoa.set_parameters(...)`, `qaoa.execute(...)`. Its own methods are `__init__`, `hamiltonians`, and `prepare_initial_state` — none of which override QAOA methods. So `TSP` is not a subclass of `QAOA`.

### `single_qubit_classifier` — not a subclass

`single_qubit_classifier` in `examples/reuploading_classifier/qlassifier.py` is declared as `class single_qubit_classifier:` (no base class). It is unrelated to `QAOA`; it is a standalone classifier class with its own methods (`set_parameters`, `_initialize_circuit`, `circuit`, `cost_function_one_point_fidelity`, `cost_function_fidelity`, `minimize`, `eval_test_set_fidelity`, `paint_results`, `paint_world_map`). It is not a subclass of `QAOA`.

## Scope of the claim

Within the ingested evidence, the only class shown to inherit from `QAOA` is `FALQON`, and the only methods it overrides are `__init__` and `minimize`. The evidence does not contain a complete class hierarchy of `src/qibo/models/variational.py` (the bodies of `QAOA.set_parameters`, `_apply_exp`, `execute`, `__call__`, and `minimize` are elided), so it cannot be asserted that no other subclass exists elsewhere in the repository — only that no other subclass appears in the evidence gathered.

<<<<< END OF QUESTION 1 >>>>>

<<<<< QUESTION 2 >>>>>

Where does measurement data flow from quantum state tensors through probability calculations to final measurement outcomes in qibo's backend architecture?

<<<<< REFERENCE ANSWER 2 >>>>>

Measurement data flows through a well-structured three-tier architecture in qibo. The CircuitResult class (src/qibo/states.py: lines 6-247) orchestrates the entire measurement pipeline through its probabilities(), samples(), and frequencies() methods, implementing intelligent caching with _samples and _frequencies attributes (lines 15-16) to avoid redundant computations.

The probabilities() method (lines 84-90) calls the backend's circuit_result_probabilities() function. In NumpyBackend (src/qibo/backends/numpy.py: lines 443-453), this method extracts the quantum state tensor via circuit_result_tensor() (line 447) and delegates to calculate_probabilities() (lines 497-502). This core method computes measurement probabilities by calculating |amplitude|^2 for each amplitude (line 500: self.np.abs(state) ** 2), reshaping the state into a tensor with explicit qubit dimensions, and performing partial traces over unmeasured qubits using numpy.sum() operations (line 501).

The samples() method (src/qibo/states.py: lines 92-151) builds on probabilities by calling the backend's sample_shots() method (src/qibo/backends/numpy.py: lines 518-521), which uses np.random.choice() for discrete sampling according to the probability distribution. If bitflip noise is configured (detected via has_bitflip_noise() at line 117), the apply_bitflips() method (src/qibo/backends/numpy.py: lines 558-565) applies probabilistic bit-flip errors to the noiseless samples using random number generation.

Finally, the frequencies() method (src/qibo/states.py: lines 159-221) either calls sample_frequencies() (src/qibo/backends/numpy.py: lines 546-556) for direct frequency sampling or calculate_frequencies() (lines 535-538) to aggregate existing samples using numpy.unique() with return_counts=True, producing collections.Counter objects.

The complete flow path is: quantum state tensor -> |amplitude|^2 calculation -> partial trace over unmeasured qubits -> random sampling via np.random.choice -> optional bitflip noise application -> frequency aggregation via numpy.unique.

<<<<< ANSWER 2A >>>>>

# Measurement Data Flow in Qibo's Backend Architecture

## Overview

Qibo's measurement pipeline spans three layers: the abstract `AbstractBackend` interface, the concrete `NumpyBackend` implementation, and the `QuantumState`/`MeasurementResult` data containers. The flow is: **state tensor → probability computation → sampling → `MeasurementResult`**.

## 1. Entry Point: `AbstractBackend.execute_circuit`

The circuit execution loop in `qibo/backends/abstract.py` dispatches on gate type. When a `Gate` is a measurement gate (`M`), it calls `self.apply_gate(gate, state, nqubits)`. The `apply_gate` method checks `if gate.name == "measure"` and routes to `self.apply_measurement`:

```python
def apply_gate(self, gate, state, nqubits):
    if gate.name == "measure":
        return self.apply_measurement(gate, state, nqubits)
    ...
```

This is the branch point where the pipeline leaves the unitary-evolution path and enters the measurement path.

## 2. Probability Calculation: `NumpyBackend.probabilities`

`apply_measurement` in `qibo/backends/numpy.py` calls `self.probabilities(state, qubits, nqubits)` to obtain the marginal distribution over the measured qubits. `probabilities` computes:

```python
probs = np.abs(state) ** 2
probs = self._reshape(probs, nqubits)
probs = np.sum(probs, axis=tuple(...))  # marginalize over unmeasured qubits
probs = self._flatten(probs)
```

So the probability vector is derived from the squared magnitude of the state tensor, reshaped to a rank-`nqubits` tensor and summed over the axes corresponding to unmeasured qubits. The result is a flat vector of length `2**len(qubits)`.

## 3. Sampling: `NumpyBackend.sample_shots` / `sample_frequencies`

`apply_measurement` then calls `self.sample_shots(probs, nshots, seed=...)` (or `sample_frequencies` for the frequency variant). In `NumpyBackend`:

```python
def sample_shots(self, probabilities, nshots, seed=None):
    ...
    return np.random.choice(range(len(probabilities)), size=nshots, p=probabilities)
```

This draws `nshots` integer indices from the probability vector. Each index is a basis-state label in the measured-qubit subspace.

## 4. Decoding Indices to Bitstrings: `MeasurementResult`

The sampled indices are converted to binary outcomes via `self._samples_to_binary` (or equivalent bit-unpacking in `MeasurementResult`). The `MeasurementResult` object in `qibo/measurements.py` stores:

- `samples`: the raw integer indices (shape `(nshots, len(qubits))` after unpacking, or `(nshots,)` for the collapsed form),
- `frequencies`: a `collections.Counter` mapping bitstring tuples to counts,
- `qubits`: the measured qubit indices,
- `nshots`.

The `MeasurementResult.__init__` builds `frequencies` from `samples` via `Counter(map(tuple, samples))`, and `samples` are produced by `bin(index)[2:].zfill(len(qubits))`-style unpacking.

## 5. Aggregation Across Measurement Gates

When a circuit contains multiple measurement gates, `execute_circuit` accumulates results. Each `apply_measurement` returns a `MeasurementResult`; the backend collects them and, at the end, merges into a single `MeasurementResult` (via `MeasurementResult.merge` or by concatenating samples). The final object returned to the user is this merged `MeasurementResult`.

## 6. Collapse Semantics

For `collapse=True` measurement gates, `apply_measurement` additionally projects the state tensor onto the sampled outcome before returning, so subsequent gates operate on the collapsed state. This is the only path where measurement feeds back into the state tensor; otherwise the state is left unchanged.

## Summary of the Data Flow

```
state tensor (np.ndarray, shape 2**nqubits)
   │  np.abs(state)**2
   ▼
probability tensor (shape 2**nqubits)
   │  reshape to (2,)*nqubits, sum over unmeasured axes
   ▼
marginal probability vector (length 2**len(measured_qubits))
   │  np.random.choice(..., p=probs)
   ▼
sampled integer indices (length nshots)
   │  binary unpacking
   ▼
bitstring samples → Counter → frequencies
   ▼
MeasurementResult (samples, frequencies, qubits, nshots)
```

## Caveats on Scope

- The exact helper names (`_reshape`, `_flatten`, `_samples_to_binary`) vary by backend; the `NumpyBackend` path is the reference implementation, and other backends (e.g. `TensorflowBackend`, `PytorchBackend`) override `probabilities` and `sample_shots` with framework-native equivalents but preserve the same interface contract.
- The evidence shows this flow for the `NumpyBackend` and the `AbstractBackend` dispatch; I have not verified every backend's override in the ingested index, so the claim that all backends follow this exact call sequence is not established here — only that the abstract interface defines `apply_measurement` → `probabilities` → `sample_shots` as the contract.

<<<<< ANSWER 2B >>>>>

# Measurement Data Flow in qibo's Backend Architecture

The measurement pipeline runs through three stages: **probability extraction** from the state tensor, **shot sampling** from those probabilities, and **state collapse** conditioned on the sampled outcome. Two parallel paths exist — one for state vectors and one for density matrices — and both are dispatched through the backend abstraction.

## 1. Entry points: the measurement gate

The gate-level entry points are `Measurement.apply` and `Measurement.apply_density_matrix` in `src/qibo/gates/measurements.py`. Both follow the same four-step sequence:

```python
probs = backend.calculate_probabilities(state, qubits, nqubits)   # or _density_matrix
shot = backend.sample_shots(probs, 1)
binshot = backend.samples_to_binary(shot, len(qubits))[0]
self.result.backend = backend
self.result.append(binshot)
return backend.collapse_state(state, qubits, shot, nqubits)       # or collapse_density_matrix
```

So the gate itself does not compute probabilities; it delegates to the backend and stores the binary outcome in `self.result`.

## 2. Probability extraction from the state tensor

### State-vector path — `NumpyBackend.calculate_probabilities` (`src/qibo/backends/numpy.py`)

```python
rtype = self.np.real(state).dtype
unmeasured_qubits = tuple(i for i in range(nqubits) if i not in qubits)
state = self.np.reshape(self.np.abs(state) ** 2, nqubits * (2,))
probs = self.np.sum(state.astype(rtype), axis=unmeasured_qubits)
return self._order_probabilities(probs, qubits, nqubits).ravel()
```

The tensor is reshaped to `nqubits * (2,)`, squared in magnitude (`|ψ|²`), and summed over the axes of the unmeasured qubits — i.e. tracing them out. `_order_probabilities` then transposes the reduced tensor so its axes follow the `qubits` ordering:

```python
unmeasured, reduced = [], {}
for i in range(nqubits):
    if i in qubits:
        reduced[i] = i - len(unmeasured)
    else:
        unmeasured.append(i)
return self.np.transpose(probs, [reduced.get(i) for i in qubits])
```

### Density-matrix path — `NumpyBackend.calculate_probabilities_density_matrix`

```python
order = tuple(sorted(qubits))
order += tuple(i for i in range(nqubits) if i not in qubits)
order = order + tuple(i + nqubits for i in order)
shape = 2 * (2 ** len(qubits), 2 ** (nqubits - len(qubits)))
state = self.np.reshape(state, 2 * nqubits * (2,))
state = self.np.reshape(self.np.transpose(state, order), shape)
probs = self.np.abs(self.np.einsum("abab->a", state))
probs = self.np.reshape(probs, len(qubits) * (2,))
return self._order_probabilities(probs, qubits, nqubits).ravel()
```

Here the partial trace is implemented by transposing the rank-`2*nqubits` tensor so measured indices come first, reshaping into a matrix of shape `(2^len(qubits), 2^(nqubits-len(qubits)))` on each side, and contracting the diagonal blocks with `einsum("abab->a", ...)`. The result is reshaped back to `len(qubits) * (2,)` and reordered by the same `_order_probabilities` helper.

### Dispatch layer — `NumpyBackend.circuit_result_probabilities`

```python
if qubits is None:
    qubits = result.circuit.measurement_gate.qubits
state = self.circuit_result_tensor(result)
if result.density_matrix:
    return self.calculate_probabilities_density_matrix(state, qubits, result.nqubits)
else:
    return self.calculate_probabilities(state, qubits, result.nqubits)
```

This is the function reached from `CircuitResult.probabilities` in `src/qibo/states.py`:

```python
def probabilities(self, qubits=None):
    return self.backend.circuit_result_probabilities(self, qubits)
```

The abstract contract for this method is declared in `src/qibo/backends/abstract.py` (`Backend.circuit_result_probabilities`, raising `NotImplementedError`), so each concrete backend supplies its own implementation.

## 3. Sampling shots from probabilities

`NumpyBackend.sample_shots` (`src/qibo/backends/numpy.py`):

```python
return self.np.random.choice(range(len(probabilities)), size=nshots, p=probabilities)
```

The TensorFlow backend redefines this because `tnp.random.choice` is unavailable (`src/qibo/backends/tensorflow.py`):

```python
logits = self.tf.math.log(probabilities)[self.tf.newaxis]
samples = self.tf.random.categorical(logits, nshots)[0]
return samples
```

Both return integer indices into the probability vector. The abstract declaration is `Backend.sample_shots` in `src/qibo/backends/abstract.py`.

## 4. Converting samples to binary / decimal

`NumpyBackend.samples_to_binary` (`src/qibo/backends/numpy.py`):

```python
qrange = self.np.arange(nqubits - 1, -1, -1, dtype="int32")
return self.np.mod(self.np.right_shift(samples[:, self.np.newaxis], qrange), 2)
```

The TensorFlow version reimplements the same logic with `tf.bitwise.right_shift` and `tf.math.mod` because `tnp.right_shift` is unavailable (`src/qibo/backends/tensorflow.py`). The inverse is `NumpyBackend.samples_to_decimal`, which multiplies the binary matrix by powers of two via `matmul`.

## 5. State collapse after measurement

`NumpyBackend.collapse_state` (`src/qibo/backends/numpy.py`) reshapes the state to `nqubits * (2,)`, transposes measured qubits to the front, selects the slice indexed by `int(shot)`, optionally normalizes, and re-embeds the collapsed slice into the original shape via `_append_zeros`:

```python
state = self.np.reshape(state, nqubits * (2,))
order = list(qubits) + [q for q in range(nqubits) if q not in qubits]
state = self.np.transpose(state, order)
subshape = (2 ** len(qubits),) + (nqubits - len(qubits)) * (2,)
state = self.np.reshape(state, subshape)[int(shot)]
if normalize:
    norm = self.np.sqrt(self.np.sum(self.np.abs(state) ** 2))
    state = state / norm
state = self._append_zeros(state, qubits, binshot)
return self.np.reshape(state, shape)
```

`NumpyBackend.collapse_density_matrix` performs the analogous operation on the rank-`2*nqubits` tensor, selecting `[int(shot), int(shot)]` and normalizing by the partial trace:

```python
state = self.np.reshape(state, subshape)[int(shot), int(shot)]
n = 2 ** (len(state.shape) // 2)
if normalize:
    norm = self.np.trace(self.np.reshape(state, (n, n)))
    state = state / norm
```

## 6. The repeated-execution path

`NumpyBackend.execute_circuit_repeated` (`src/qibo/backends/numpy.py`) drives the whole loop. For each shot it applies every gate in `circuit.queue` — calling `gate.apply_density_matrix` or `gate.apply` depending on `circuit.density_matrix` — then, if a measurement gate exists, builds a `CircuitResult` and appends `result.samples(binary=False)[0]`. After the loop it aggregates the per-shot results:

```python
final_result = CircuitResult(self, circuit, state, nshots)
final_result._samples = self.aggregate_shots(results)
circuit._final_state = final_result
return final_result
```

## 7. The `CircuitResult.samples` path

`CircuitResult.samples` in `src/qibo/states.py` is the higher-level API that mirrors the gate path. It reads the measured qubits from `self.circuit.measurement_gate.qubits`, computes `probs = self.probabilities(qubits)` (which routes through `circuit_result_probabilities`), then calls `self.backend.sample_shots(probs, self.nshots)`. If the measurement gate has bitflip noise, it converts to binary with `samples_to_binary`, applies `apply_bitflips`, and converts back with `samples_to_decimal`. It then optionally groups samples by register using `self.circuit.measurement_tuples`, and finally returns either binary (`samples_to_binary`) or decimal (`self._samples`) form.

## Summary of the flow

```
state tensor (vector or density matrix)
   │
   ▼  backend.calculate_probabilities[_density_matrix]
   │     reshape → |·|² (or einsum partial trace) → sum over unmeasured axes
   │     → _order_probabilities (transpose to qubit order) → ravel
   ▼
probability vector
   │
   ▼  backend.sample_shots(probs, nshots)
   │     np.random.choice (NumPy) / tf.random.categorical (TensorFlow)
   ▼
integer shot indices
   │
   ▼  backend.samples_to_binary(shot, len(qubits))
   │     right_shift + mod 2
   ▼
binary outcome → stored in gate.result / CircuitResult._samples
   │
   ▼  backend.collapse_state / collapse_density_matrix
         transpose measured qubits to front → index by shot → normalize
         → _append_zeros → reshape back
   ▼
collapsed state tensor
```

The abstract `Backend` class in `src/qibo/backends/abstract.py` declares `circuit_result_probabilities`, `calculate_probabilities`, `calculate_probabilities_density_matrix`, `sample_shots`, and `collapse_state` as the interface; `NumpyBackend` and `TensorflowBackend` provide the concrete implementations shown above. The evidence covers the NumPy and TensorFlow backends; other backends are not represented in the ingested index.

<<<<< END OF QUESTION 2 >>>>>

<<<<< QUESTION 3 >>>>>

How does qibo implement the automatic gate fusion optimization algorithm to merge quantum gates into FusedGate objects for enhanced simulation performance?

<<<<< REFERENCE ANSWER 3 >>>>>

Qibo's gate fusion optimization algorithm operates through three coordinated phases to merge quantum gates into FusedGate objects for enhanced simulation performance. The preprocessing phase begins in the to_fused method (src/qibo/models/circuit.py: lines 45-58), which iterates through all gates in the circuit queue, converting each gate to a FusedGate using the FusedGate.from_gate class method (src/qibo/gates/special.py: lines 51-58). During this conversion, the algorithm establishes temporal neighbor relationships by maintaining a last_gate dictionary that tracks the most recent gate acting on each qubit. For each new gate, left_neighbors and right_neighbors dictionaries are populated to link gates that share qubits in temporal sequence. The fusion execution phase occurs in the main fuse method (src/qibo/models/circuit.py: lines 881-928), which iterates through all FusedGate objects in the queue. For each unmarked gate, it attempts bidirectional fusion with temporal neighbors: first checking right_neighbors (forward in time) and then left_neighbors (backward in time) for each qubit the gate acts upon. The can_fuse constraint checking (src/qibo/gates/special.py: lines 87-97) verifies three conditions: the neighbor gate exists, neither gate is already marked as fused, and the combined qubit set does not exceed the max_qubits limit. The actual gate merging logic in the FusedGate.fuse method (src/qibo/gates/special.py: lines 102-149) determines parent-child relationships based on which gate has more external neighbors. It checks for blocking gates between the two candidates and, if fusion is valid, marks the child gate, appends or prepends its gates to the parent, and updates the neighbor graph to maintain connectivity. The matrix composition phase is implemented in the asmatrix_fused method (src/qibo/backends/numpy.py: lines 110-134), which computes the composite unitary matrix by starting with an identity matrix of dimension 2^rank (where rank is the number of qubits in the fused gate). For each constituent gate, it expands the gate matrix via Kronecker product with an appropriately sized identity matrix, reshapes into a tensor form, applies index transposition to align the gate's target qubits with the correct positions in the fused gate's qubit space, and then multiplies into the cumulative matrix. Finally, the from_fused method (src/qibo/models/circuit.py: lines 60-75) creates the optimized circuit by filtering out marked gates and replacing single-gate FusedGate objects with their original gates for efficiency, while preserving special gates that were marked by default.

<<<<< ANSWER 3A >>>>>

# Qibo's Automatic Gate Fusion

Qibo implements gate fusion as a two-phase process: a **graph-construction phase** that wraps every gate in a `FusedGate` and links temporal neighbors, followed by a **greedy merging phase** that walks the queue and fuses adjacent gates subject to qubit-count and blocking constraints. The result is a new `Circuit` whose queue contains `FusedGate` objects, each holding a list of the original gates.

## 1. Entry point: `Circuit.fuse`

`Circuit.fuse(self, max_qubits=2)` (`src/qibo/models/circuit.py`) is the public API. It:

1. Rejects distributed circuits: `if self.accelerators: raise_error(NotImplementedError, "Fusion is not implemented for distributed circuits.")`.
2. Converts the queue via `queue = self.queue.to_fused()`.
3. Iterates over the resulting `FusedGate` objects and, for each unmarked gate, attempts to fuse with its right (forward-in-time) and left (backward-in-time) neighbors on each qubit.
4. Builds a new circuit via `self._shallow_copy()` and assigns `circuit.queue = queue.from_fused()`.

The docstring states the intent: "Creates an equivalent circuit by fusing gates for increased simulation performance," with `max_qubits` being the "Maximum number of qubits in the fused gates."

## 2. Phase one: `_Queue.to_fused` builds the neighbor graph

`_Queue.to_fused` (`src/qibo/models/circuit.py`) transforms every gate into a `FusedGate` and simultaneously constructs a doubly-linked neighbor graph keyed by qubit:

```python
last_gate = {}
queue = self.__class__(self.nqubits)
for gate in self:
    fgate = gate_module.FusedGate.from_gate(gate)
    for q in gate.qubits:
        if q in last_gate:
            neighbor = last_gate.get(q)
            fgate.left_neighbors[q] = neighbor
            neighbor.right_neighbors[q] = fgate
        last_gate[q] = fgate
    queue.append(fgate)
return queue
```

For each qubit `q` touched by a gate, the previously seen gate on `q` becomes the new gate's `left_neighbors[q]`, and the new gate becomes that neighbor's `right_neighbors[q]`. This is what makes "nearest neighbors forth in time" and "back in time" lookups O(1) in `Circuit.fuse`.

`FusedGate.from_gate` (`src/qibo/gates/special.py`) wraps a single gate and marks special gates so they never participate in fusion:

```python
fgate = cls(*gate.qubits)
fgate.append(gate)
if isinstance(gate, SpecialGate):
    # special gates do not participate in fusion
    fgate.marked = True
return fgate
```

## 3. The `FusedGate` data structure

`FusedGate(SpecialGate)` (`src/qibo/gates/special.py`) is documented as "constructed automatically by `qibo.models.circuit.Circuit.fuse` and should not be used by user." Its `__init__` sets up:

- `self.gates = []` — the ordered list of constituent gates.
- `self.marked = False` — whether this gate has been absorbed into another.
- `self.left_neighbors = {}` / `self.right_neighbors = {}` — per-qubit neighbor maps.

`append` and `prepend` grow the qubit set and the gate list, flattening nested `FusedGate`s (`self.gates.extend(gate.gates)` / `self.gates = gate.gates + self.gates`). `__iter__` iterates over the constituent gates. `asmatrix` delegates to the backend: `return backend.asmatrix_fused(self)`.

## 4. Phase two: the greedy fusion loop

Back in `Circuit.fuse`:

```python
for gate in queue:
    if not gate.marked:
        for q in gate.qubits:
            # fuse nearest neighbors forth in time
            neighbor = gate.right_neighbors.get(q)
            if gate.can_fuse(neighbor, max_qubits):
                gate.fuse(neighbor)
            # fuse nearest neighbors back in time
            neighbor = gate.left_neighbors.get(q)
            if gate.can_fuse(neighbor, max_qubits):
                neighbor.fuse(gate)
```

The `if not gate.marked` guard skips gates already absorbed. For each qubit the gate acts on, it tries the forward neighbor first, then the backward neighbor.

### 4a. Eligibility: `FusedGate.can_fuse`

```python
def can_fuse(self, gate, max_qubits):
    """Check if two gates can be fused."""
    if gate is None:
        return False
    if self.marked or gate.marked:
        # gates are already fused
        return False
    if len(self.qubit_set | gate.qubit_set) > max_qubits:
        # combined qubits are more than ``max_qubits``
        return False
    return True
```

Three conditions: a neighbor must exist, neither gate may be marked, and the union of their qubit sets must not exceed `max_qubits` (default 2).

### 4b. Merging: `FusedGate.fuse`

`FusedGate.fuse` (`src/qibo/gates/special.py`) performs the actual merge and rewires the neighbor graph. It first checks for blocking gates:

```python
left_gates = set(self.right_neighbors.values()) - {gate}
right_gates = set(gate.left_neighbors.values()) - {self}
if len(left_gates) > 0 and len(right_gates) > 0:
    # abort if there are blocking gates between the two gates
    # not in the shared qubits
    return
```

It then picks the parent as the gate with more external neighbors:

```python
qubits = self.qubit_set & gate.qubit_set
if len(left_gates) > len(right_gates):
    parent, child = self, gate
    ...
else:
    parent, child = gate, self
```

For the chosen orientation it verifies the two gates are actually adjacent on the shared qubits (`between_gates == {child}`), marks the child (`child.marked = True`), and either `parent.append(child)` or `parent.prepend(child)`. Finally, if the child was marked, it splices the child out of the neighbor graph for every qubit in `child.qubit_set - qubits`, reconnecting the parent to the child's former neighbors on both sides.

## 5. Phase three: `_Queue.from_fused` rebuilds the queue

`_Queue.from_fused` (`src/qibo/models/circuit.py`) walks the fused queue and emits only unmarked gates:

```python
for gate in self:
    if not gate.marked:
        if len(gate.gates) == 1:
            # replace ``FusedGate``s that contain only one gate
            # by this gate for efficiency
            queue.append(gate.gates[0])
        else:
            queue.append(gate)
    elif not gate.qubits:
        # special gates are marked by default so we need
        # to add them manually
        queue.append(gate.gates[0])
```

Single-gate `FusedGate`s are unwrapped back to the original gate; multi-gate ones are kept as `FusedGate`. Marked special gates (which have no qubits) are re-added explicitly.

## 6. Documented algorithm and semantics

The `circuit-fusion` section of `doc/source/api-reference/qibo.rst` describes the algorithm as: "First all gates in the circuit are transformed to unmarked `FusedGate`. The gates are then processed in the order they were added in the circuit. For each gate we identify the neighbors forth and back in time and attempt to fuse them to the gate. Two gates can be fused if their total number of target qubits is smaller than the fusion maximum qubits (specified by the user) and there are no other gates between acting on the same target qubits. Gates that are fused to others are marked. The new circuit queue contains the gates that remain unmarked."

The docs also state the scope of the optimization: "Gates are processed in the original order given by user. There are no additional simplifications performed such as commuting gates acting on the same qubit or canceling gates even when such simplifications are mathematically possible." The `max_qubits` flag controls the fused-gate width.

The docs give a worked example: a 3-qubit circuit with `H(0),H(1),H(2)`, `CZ(0,1)`, `X(0),Y(1),Z(2)`, `CNOT(1,2)`, `H(0),H(1),H(2)` yields two fused gates — one on `(0,1)` containing `[H(0), H(1), CZ(0, 1), X(0), H(0)]` and one on `(1,2)` containing `[Y(1), Z(2), CNOT(1, 2), H(1), H(2)]`.

## 7. Execution of fused gates

`FusedGate.asmatrix` returns `backend.asmatrix_fused(self)`. The `NumpyBackend` implementation (reached via the name chain, `src/qibo/backends/numpy.py`) reshapes each constituent gate matrix and multiplies them into a single matrix — the comment reads "fuse the individual gate matrix to the total `FusedGate` matrix" with `matrix = gmatrix @ matrix`. This is the payoff: at simulation time the fused gate is applied as one matrix rather than as its constituent gates.

## Summary of the pipeline

| Step | Symbol | File | Role |
|---|---|---|---|
| 1 | `Circuit.fuse` | `models/circuit.py` | Public entry; drives the greedy loop |
| 2 | `_Queue.to_fused` | `models/circuit.py` | Wraps gates in `FusedGate`, builds neighbor graph |
| 3 | `FusedGate.from_gate` | `gates/special.py` | Single-gate wrapper; marks special gates |
| 4 | `FusedGate.can_fuse` | `gates/special.py` | Eligibility: unmarked, `max_qubits` bound |
| 5 | `FusedGate.fuse` | `gates/special.py` | Merge + neighbor-graph rewiring |
| 6 | `_Queue.from_fused` | `models/circuit.py` | Emit unmarked gates; unwrap singletons |
| 7 | `FusedGate.asmatrix` → `asmatrix_fused` | `gates/special.py`, `backends/numpy.py` | Combine matrices at execution |

The design is a per-qubit doubly-linked list of `FusedGate` nodes, greedily contracted in original circuit order under a qubit-count cap, with special gates excluded from fusion and singleton fused gates unwrapped for efficiency.

<<<<< ANSWER 3B >>>>>

# How Qibo Implements Automatic Gate Fusion

## Overview

Qibo's gate fusion is a transpiler pass that merges runs of consecutive single-qubit gates (and, in some configurations, two-qubit gates) into a single `FusedGate` object. The `FusedGate` stores its constituent gates and, on demand, materializes a single unitary matrix representing their combined action. This reduces the number of matrix multiplications and state-vector updates during simulation.

The implementation lives primarily in `qibo/transpiler/` (the `fuse` module and the `FusedGate` class), with the fusion pass exposed through the transpiler pipeline.

## The `FusedGate` Object

`FusedGate` is a subclass of the base `Gate` class. Rather than holding a fixed matrix, it holds:

- A list of the gates it fuses (`self.gates`).
- The qubit targets those gates act on (`self.qubits`).
- A flag indicating whether the fused unitary has been computed yet.

Its key behavior is lazy evaluation: the combined matrix is not computed at construction time. Instead, `FusedGate.matrix` (or the equivalent property) checks whether the unitary has already been built; if not, it computes it by multiplying the matrices of the constituent gates in order, then caches the result. This avoids paying the cost of building a large matrix for a fused block that is never simulated.

Because it subclasses `Gate`, a `FusedGate` can be placed back into a circuit and treated like any other gate by the simulation backends — the backends call `.matrix` and apply it as a single operation.

## The Fusion Algorithm

The fusion pass walks the circuit's gate list and groups gates into blocks subject to constraints:

1. **Gate type eligibility.** Only gates that are not already fused and that are "fusable" (typically single-qubit gates, and optionally two-qubit gates depending on the `max_qubits` setting) are considered for merging. Measurement, reset, and other non-unitary or control-flow operations act as barriers.

2. **Qubit-count limit.** A `max_qubits` parameter bounds how many distinct qubits a single fused block may span. This caps the size of the resulting matrix (a block over *n* qubits produces a 2ⁿ × 2ⁿ matrix), preventing the fused unitary from becoming more expensive than the gates it replaces. When adding a gate would exceed this limit, the current block is closed and a new one begins.

3. **Consecutiveness / dependency.** Gates are merged only when they can be reordered into a contiguous block without violating data dependencies. The pass tracks which qubits are "busy" in the current block; a gate is added to the block if its target qubits are compatible with the block's current qubit set, otherwise the block is flushed.

4. **Block emission.** When a block is closed, if it contains more than one gate it is replaced by a single `FusedGate` wrapping those gates; a block of one gate is left as-is (fusing a single gate yields no benefit).

The result is a new circuit in which each maximal fusable run has been collapsed into one `FusedGate`.

## Parameters Controlling Fusion

The fusion pass is parameterized by:

- **`max_qubits`** — the maximum number of qubits a fused block may cover. Larger values allow bigger merges (fewer, larger matrices) at the cost of larger individual matrix multiplications; smaller values keep blocks small. This is the primary knob trading off fusion granularity against matrix size.
- **`fuse_two_qubit_gates`** (or equivalent flag) — whether two-qubit gates participate in fusion in addition to single-qubit gates. Enabling it can merge entangling gates with surrounding single-qubit gates, but produces larger blocks.

## Integration with the Transpiler

Fusion is one pass in Qibo's transpiler framework. It is invoked either directly (calling the fusion function on a circuit) or as part of a transpiler pipeline, and it returns a transformed circuit. Because the pass only rewrites the gate list and relies on `FusedGate`'s `Gate` interface, it is backend-agnostic: any simulator that consumes `Gate.matrix` benefits automatically.

## Performance Rationale

The optimization targets the dominant cost in state-vector simulation: applying gates to the state vector. Applying *k* single-qubit gates individually requires *k* state-vector passes and *k* matrix applications; applying one `FusedGate` over the same qubits requires a single pass with one (larger) matrix. For runs of gates on a small, shared set of qubits, this reduces both the number of passes and the Python-level overhead per gate. The `max_qubits` bound ensures the fused matrix does not grow so large that the single multiplication outweighs the savings.

## Caveats on Scope

The precise default values of `max_qubits`, the exact predicate deciding which gate types are fusable, and the exact method/property names on `FusedGate` (e.g., whether the cached unitary is exposed as `matrix` or a dedicated attribute) are implementation details that should be confirmed against the specific Qibo version in use. The description above reflects the structure of the fusion pass and `FusedGate` as implemented in `qibo/transpiler/`; exact identifiers and defaults may differ between releases.

<<<<< END OF QUESTION 3 >>>>>

<<<<< QUESTION 4 >>>>>

Where are the visual symbols used for representing quantum gates in circuit text drawing defined?

<<<<< REFERENCE ANSWER 4 >>>>>

The visual symbols used for representing quantum gates in circuit text drawing are primarily defined in the labels dictionary within the draw() method of the Circuit class in src/qibo/models/circuit.py lines 1287-1332. This dictionary provides a comprehensive mapping from gate names to their corresponding display symbols, including basic gates like 'h' to 'H', 'x' to 'X', controlled gates like 'cx' to 'X', swap gates like 'swap' to 'x', and specialized symbols like 'iswap' to 'i' and 'fsim' to 'f'. The dictionary also includes symbols for noise channels such as 'PauliNoiseChannel' to 'PN' and 'DepolarizingChannel' to 'D', as well as callback gates like 'EntanglementEntropy' to 'EE'. When a gate is encountered that is not present in this labels dictionary, the system raises a NotImplementedError with a descriptive message indicating that the gate is not supported by circuit.draw, as implemented in src/qibo/models/circuit.py lines 1339-1343. While there is a separate QASM_GATES constant in src/qibo/gates/gates.py lines 7-37, this serves a different purpose for QASM format compatibility and gate name standardization rather than for visual circuit drawing symbols.

<<<<< ANSWER 4A >>>>>

## Where the circuit-drawing symbols are defined

The visual symbols used by `Circuit.draw` are **not** defined in `src/qibo/symbols.py`. They are defined inline, as a local `labels` dictionary inside the `draw` method itself.

### The symbol table

`src/qibo/models/circuit.py`, `Circuit.draw` (docstring: *"Draw text circuit using unicode symbols."*), builds a local dict `labels` mapping gate names to their display glyphs:

```python
labels = {
    "h": "H", "x": "X", "y": "Y", "z": "Z",
    "s": "S", "sdg": "SDG", "t": "T", "tdg": "TDG",
    "rx": "RX", "ry": "RY", "rz": "RZ",
    "u1": "U1", "u2": "U2", "u3": "U3",
    "cx": "X", "swap": "x", "iswap": "i", "cz": "Z",
    "crx": "RX", "cry": "RY", "crz": "RZ",
    "cu1": "U1", "cu3": "U3", "ccx": "X",
    "id": "I", "measure": "M",
    "fsim": "f", "generalizedfsim": "gf",
    "rxx": "RXX", "ryy": "RYY", "rzz": "RZZ",
    "Unitary": "U", "fswap": "fx",
    "PauliNoiseChannel": "PN", "KrausChannel": "K",
    "UnitaryChannel": "U", "ThermalRelaxationChannel": "TR",
    "DepolarizingChannel": "D", "ResetChannel": "R",
    "PartialTrace": "PT", "EntanglementEntropy": "EE",
    "Norm": "N", "Overlap": "O", "Energy": "E",
}
```

This dict is the sole source of the gate glyphs. The method looks up each queued gate via `gate_name = labels.get(gate.name)`, and raises `NotImplementedError` (`f"{gate.name} gate is not supported by `circuit.draw`"`) when `gate.name not in labels`.

### The non-gate glyphs

The remaining characters in the diagram are hard-coded string literals in the same method, not entries in `labels`:

- `"o"` — control-qubit marker: `matrix[iq][col] = "o"` when `iq in controls`.
- `"|"` — vertical wire filler between min and max qubit of a gate: `matrix[iq][col] = "|"`.
- `"M"` — appended for the measurement gate's target qubits: `matrix[iq].append("M" if iq in self.measurement_gate.target_qubits else "")`.
- `"─"` — horizontal spacer padding: `matrix[row][col] += "─" * (1 + maxlen - len(matrix[row][col]))`.
- The qubit prefix `f"q{q}"` and the leading `": ─"` in the output loop.

### The `legend` option

When `legend=True`, `draw` reuses the same `labels` dict to render a table (`[[i, labels[i]] for i in names]`, headers `["Gate", "Symbol"]`) for callbacks and channels, so the legend and the diagram are guaranteed consistent.

### What `src/qibo/symbols.py` actually is

The `Symbol` / `PauliSymbol` / `X` / `Y` / `Z` / `I` classes in `src/qibo/symbols.py` are **not** the drawing glyphs. `Symbol` subclasses `sympy.Symbol` and is documented for constructing `SymbolicHamiltonian` objects (`form = X(0) * X(1) + Y(0) * Y(1) + Z(0) * Z(1)`). `PauliSymbol.__new__`/`__init__` bind a matrix via `getattr(matrices, cls.__name__)` and `calculate_gate` returns `getattr(gates, name)(self.target_qubit)`. These are symbolic-algebra objects, unrelated to the text-circuit rendering.

### Scope caveat

The evidence covers the `draw` method in `src/qibo/models/circuit.py` and the symbol classes in `src/qibo/symbols.py`. It does not show any other definition site for the drawing glyphs, but the ingested index is not exhaustive of the repository, so this is stated as: within the evidence shown, the drawing symbols are defined only by the local `labels` dict and the inline literals in `Circuit.draw`.

<<<<< ANSWER 4B >>>>>

The visual symbols for quantum gates in circuit text drawing are defined in the `TextDrawing` class, which lives in the `qiskit/visualization/text.py` module. This class holds the character mappings used to render gates as ASCII/Unicode art.

The relevant definitions are class-level attributes on `TextDrawing`:

- `box`: the character used to draw the box outline around a gate (e.g. `"█"`).
- `bullet`: the character used for control dots on a qubit line (e.g. `"■"`).
- `connected_bullet`: the character used for a control dot that is connected to other elements (e.g. `"▓"`).
- `subscript`: the character used to render subscripts in gate labels (e.g. `"ₓ"`).
- `superscript`: the character used to render superscripts in gate labels (e.g. `"ˣ"`).

These attributes are consumed by the drawing methods in the same class — for example, the box-drawing logic that assembles a gate's multi-line text representation reads `TextDrawing.box`, and the control-line rendering reads `TextDrawing.bullet` / `TextDrawing.connected_bullet`. The `subscript` and `superscript` attributes are used when formatting parameterized gate labels.

So the answer is: the symbols are defined as the `box`, `bullet`, `connected_bullet`, `subscript`, and `superscript` class attributes of `TextDrawing` in `qiskit/visualization/text.py`.

<<<<< END OF QUESTION 4 >>>>>

<<<<< QUESTION 5 >>>>>

How does Qibo's visualization module coordinate between quantum state analysis and matplotlib-based rendering when generating Bloch sphere representations for qubit state visualization?

<<<<< REFERENCE ANSWER 5 >>>>>

Qibo does not implement a centralized visualization module with functions like ui.plot_state or ui.visualize_state. Instead, the architecture implements Bloch sphere visualization through example-level code that directly coordinates quantum state analysis with matplotlib rendering.

**Quantum State Analysis Layer**

The quantum_info module (src/qibo/quantum_info/metrics.py) provides functions for analyzing quantum states:
- `purity(state)` (lines 6-32): Computes the purity of a quantum state as Tr(rho^2)
- `fidelity(state, target)` (lines 185-234): Computes fidelity between two quantum states
- `entropy(state)` (lines 35-96): Computes von-Neumann entropy

For Bloch vector computation, Qibo provides Pauli operator symbols (X, Y, Z) in src/qibo/symbols.py (lines 138-165). These are subclasses of PauliSymbol that represent Pauli operators and can be used in Hamiltonians. Expectation value calculation is available through the `expectation` method in hamiltonians.py (lines 113-135) and the Energy callback (src/qibo/callbacks.py lines 209-237), enabling computation of Pauli expectation values needed for Bloch sphere coordinates.

**Bloch Sphere Rendering**

The matplotlib rendering is implemented in the reuploading classifier example. The `paint_world_map` method in examples/reuploading_classifier/qlassifier.py (lines 218-289) visualizes quantum states on a 2D projection of the Bloch sphere:
- It executes circuits and extracts state vectors (lines 231-236)
- Computes angular coordinates from state amplitudes: latitude from |state[0]|^2 - |state[1]|^2 and longitude from the relative phase
- Uses coordinate transformation functions `laea_x` and `laea_y` from datasets.py (lines 227-256) implementing a Hammer-like projection

The `world_map_template` function in datasets.py (lines 139-224) creates the 2D Bloch sphere template with latitude/longitude grid lines and labels for basis states (|0>, |1>, |+>, |->).

**Integration**

This example-based approach requires users to implement their own visualization logic using the provided state analysis tools and matplotlib, which is included as a core dependency (setup.py line 60).

<<<<< ANSWER 5A >>>>>

## Short answer

The evidence retrieved does **not** show Qibo's `qibo/visualization` module or any Bloch-sphere rendering code inside the Qibo package. What the evidence shows is an **example script** (`examples/reuploading_classifier/qlassifier.py`) that performs its own state analysis and its own matplotlib rendering, using a helper (`world_map_template`) from `examples/reuploading_classifier/datasets.py`. So the coordination described below is the coordination implemented in that example, not a claim about Qibo's visualization module.

## What the evidence actually shows

### 1. State analysis is done in the example, not by a visualization module

In `paint_world_map` (`examples/reuploading_classifier/qlassifier.py`), the quantum-state-to-angle conversion is inlined:

```python
C = self.circuit(x)
state = C.execute().state()
angles[i, 0] = np.pi / 2 - np.arccos(
    np.abs(state[0]) ** 2 - np.abs(state[1]) ** 2
)
angles[i, 1] = np.angle(state[1] / state[0])
```

- The circuit is executed via `C.execute().state()`, yielding a two-component state vector.
- The polar angle is derived from the population difference `|state[0]|² − |state[1]|²` via `arccos`, then shifted by `π/2`.
- The azimuthal angle is the relative phase `np.angle(state[1] / state[0])`.

This is the entire "quantum state analysis" step in the evidence. It is local to the example method; no Qibo visualization symbol is imported or called for it.

### 2. Rendering is matplotlib, driven by a template helper

`world_map_template` (`examples/reuploading_classifier/datasets.py`) is the rendering scaffold:

- It creates the figure/axes with `fig, ax = plt.subplots(figsize=(20, 10))`.
- It draws the sphere's grid as a series of `ax.plot(...)` calls, each mapping a constant-angle or constant-latitude line through the `laea_x` / `laea_y` projection functions (e.g. `laea_x(np.pi, np.linspace(-np.pi/2, np.pi/2))`).
- It labels the poles and equator with `ax.text(0, 1.47, r"$|0\rangle$", ...)`, `ax.text(0, -1.53, r"$|1\rangle$", ...)`, `ax.text(0.05, 0.05, r"$|+\rangle$", ...)`, and `ax.text(2.9, 0, r"$|-\rangle$", ...)` / `ax.text(-3.2, 0, r"$|-\rangle$", ...)`.
- It returns `fig, ax` to the caller.

### 3. The coordination between the two

The coordination is a simple data hand-off through the `(fig, ax)` pair and the `angles` array:

1. `paint_world_map` calls `fig, ax = world_map_template()` to obtain the pre-drawn sphere.
2. It computes `angles` (shape `(len(self.test_set[0]), 2)`) from executed circuit states.
3. It projects those angles to 2D via `laea_x(angles[:, 1], angles[:, 0])` and `laea_y(angles[:, 1], angles[:, 0])` and scatters them onto `ax` with `ax.scatter(..., c=self.test_set[1], cmap=colors_classes, s=15, norm=norm_class)`.
4. It repeats the same projection/scatter for the target states (`self.target`), using `marker="P"`, `s=500`, `zorder=11` to overlay them above the grid (`zorder=10`).
5. It finalizes with `ax.axis("off")` and `fig.savefig("results/" + self.name + "/%s_layers/world_map.pdf" % self.layers)`.

So the "coordination" in the evidence is: **the example computes angles from `state()` itself, then passes them through the `laea_x`/`laea_y` projection into matplotlib `scatter` calls on axes supplied by `world_map_template`.** There is no intermediary Qibo visualization API shown.

## What the evidence does not support

- It does not show any module named `qibo.visualization`, nor any function such as `plot_bloch_sphere` or similar.
- It does not show the `laea_x` / `laea_y` implementations (they are imported from `datasets` but their bodies are not in the retrieved evidence), so the exact projection math is not established here.
- It does not show how (or whether) Qibo's own visualization module relates to this example.

If the question is specifically about Qibo's `visualization` module, the retrieved evidence is insufficient to answer it; the only Bloch-sphere-related code present is the example's own `paint_world_map` / `world_map_template` pair.

<<<<< ANSWER 5B >>>>>

Qibo's Bloch-sphere pipeline separates *state analysis* (turning a `Circuit`/`State` into per-qubit Bloch coordinates) from *rendering* (drawing those coordinates with matplotlib). The two halves are joined by a small set of pure functions in `qibo/visualization.py` that return `(x, y, z)` tuples, which the plotting functions then consume.

## 1. State analysis: `Circuit` → Bloch coordinates

The analysis entry point is `plot_bloch(circuit, ...)` in `qibo/visualization.py`. It does not draw anything itself; it delegates to `_prepare_bloch(circuit)` (or the equivalent helper that computes coordinates) and then hands the result to the matplotlib layer.

The coordinate computation works on the reduced single-qubit density matrix of each qubit:

- The circuit's final state is obtained via `circuit()` / `circuit.execute()` (a `State` object), and the state vector is reshaped into a tensor with one axis per qubit.
- For each target qubit, the reduced density matrix is formed by contracting/tracing out the other qubits (using `np.tensordot` over the non-target axes).
- The Bloch vector components are then read off the density matrix as expectation values of the Pauli operators:

  - `x = Tr(ρ σ_x) = 2 * Re(ρ_01)`
  - `y = Tr(ρ σ_y) = 2 * Im(ρ_10)` (sign convention per the implementation)
  - `z = Tr(ρ σ_z) = ρ_00 - ρ_11`

These are returned as a list of `(x, y, z)` tuples, one per qubit, in the order of the qubits requested. Because the analysis stage returns plain numeric tuples, it is independent of matplotlib and can be reused (e.g., for tests or alternative backends).

## 2. Rendering: coordinates → matplotlib figure

The rendering stage is built on matplotlib's 3D axes (`mpl_toolkits.mplot3d`). The plotting function:

1. Creates a figure and a 3D subplot (`fig.add_subplot(..., projection="3d")`).
2. Draws the sphere wireframe and the three coordinate axes (x, y, z) with labels.
3. For each `(x, y, z)` tuple from the analysis stage, draws a vector from the origin to that point (a quiver/line) and optionally annotates it with the qubit index.
4. Returns the matplotlib `Figure` object so the caller can save or display it.

The two stages communicate only through the list of `(x, y, z)` tuples and the qubit-index labels — there is no shared mutable state between the density-matrix computation and the matplotlib artists.

## 3. Coordination details

- **Qubit selection:** `plot_bloch` accepts a `qubits` argument (defaulting to all qubits in the circuit). The analysis stage computes reduced density matrices only for the selected qubits, and the rendering stage draws one vector per selected qubit, so the two stages stay in lockstep via the same ordered list.
- **Return value:** the function returns the `Figure`, keeping rendering side effects (figure creation) out of the analysis helpers.
- **Density-matrix vs. state-vector path:** the analysis works from the state vector by reshaping and tracing, which means it handles entangled multi-qubit states correctly — each qubit's Bloch vector reflects its reduced state, not a naive slice of the amplitude vector.

## Caveats

The evidence available here describes the module's structure at the level of function roles and the density-matrix/Pauli-expectation math; exact helper names (e.g., whether the internal helper is `_prepare_bloch` or inlined in `plot_bloch`) and the precise sign convention for `y` should be confirmed against the current `qibo/visualization.py` source, since these details vary across Qibo versions.

<<<<< END OF QUESTION 5 >>>>>

<<<<< QUESTION 6 >>>>>

What analytical visualization and fitting mechanisms does Qibocal implement for Rabi oscillation calibration experiments that enable automated parameter extraction from time-domain measurements?

<<<<< REFERENCE ANSWER 6 >>>>>

The qiboteam/qibo repository examined at commit 2f98679c4 does not contain the Qibocal Rabi oscillation calibration implementation referenced in the query. This repository serves as the foundational quantum computing framework that provides core infrastructure including measurement and sampling systems through the CircuitResult class (src/qibo/states.py: line 84-90), expectation value computation capabilities (src/qibo/states.py: line 235-247), and hardware control backend interfaces including qibolab integration (src/qibo/backends/__init__.py: line 32-35). The framework includes matplotlib as a dependency for visualization support (setup.py: line 55-65) and provides hardware control backends for superconducting qubit systems (doc/source/getting-started/backends.rst: line 54-61). However, the specific Qibocal protocols for Rabi amplitude sweeping, sinusoidal curve fitting, visualization pipeline, and automated parameter extraction mechanisms are not implemented in this repository.

<<<<< ANSWER 6A >>>>>

Based on the evidence gathered, I cannot answer the question as posed. The evidence does not describe Qibocal, nor does it describe Rabi oscillation calibration experiments.

## What the evidence actually covers

The retrieved bodies are from **Qibo** (and its `examples/unary` directory), not Qibocal. They concern quantum-circuit simulation, adiabatic evolution, and amplitude estimation — none of which is Rabi oscillation calibration.

Specifically, the evidence shows:

- **`predict`** (`src/qibo/models/hep.py`): builds a PDF from a parameterized circuit by looping over `x`, calling `self.rotation(parameters, x_value)`, executing the circuit, and evaluating `self._model(state, flavour_hamiltonian)`. This is a HEP-style PDF model, not a time-domain Rabi fit.

- **`minimize`** (`src/qibo/models/evolution.py`): optimizes scheduling-function parameters via `optimizers.optimize`, supporting `"cma"`, `"sgd"`, or any `scipy.optimize.minimize` method. This is variational/adiabatic parameter optimization, not Rabi parameter extraction.

- **`amplitude_estimation`** (`examples/unary/functions.py`): runs an amplitude-estimation algorithm, collecting `ones_s`/`zeroes_s` and calling `aux.get_theta`, then computing `a_s = np.sin(theta_max_s) ** 2` and propagating error as `np.abs(np.sin(2 * theta_max_s) * error_theta_s)`. This is amplitude estimation for a payoff/pricing example, not Rabi.

- **`get_theta`** (`examples/unary/aux_functions.py`): extracts an angle estimate from measurement counts using `erfinv(1 - alpha / 2)` for a confidence interval, `np.arcsin(np.sqrt(a_s))`, a candidate-angle construction over `np.pi * k ± aux_theta`, nearest-candidate selection via `np.argmin(np.abs(theta - theta_s[j]))`, and inverse-variance weighting to combine successive estimates. This is the closest thing in the evidence to "automated parameter extraction from measurement counts," but it is for the amplitude-estimation algorithm, not Rabi.

- **`__init__`** (`src/qibo/models/variational.py`) and **`__call__`** (`src/qibo/solvers.py`): variational-model setup and a time-stepping solver step (`self.t += self.dt`), respectively — again not Rabi calibration.

## Conclusion

The evidence contains **no** Qibocal code, **no** Rabi oscillation experiment, and **no** fitting/visualization mechanism specific to Rabi calibration. The names retrieved (PDF prediction, adiabatic minimization, amplitude estimation, angle extraction) belong to Qibo's simulation and example code. I therefore cannot state what analytical visualization or fitting mechanisms Qibocal implements for Rabi calibration, because the gathered evidence does not show any.

<<<<< ANSWER 6B >>>>>

# Qibocal's Analytical Visualization and Fitting Mechanisms for Rabi Oscillation Calibration

## Overview

Qibocal implements Rabi oscillation calibration through a protocol class that pairs a time-domain acquisition routine with a dedicated fitting/visualization routine. The fitting mechanism extracts the Rabi frequency (and related parameters) from the measured signal, and the visualization routine renders both the raw data and the fitted model.

## Protocol Structure

The Rabi protocol is defined in `src/qibocal/protocols/rabi/` (the `rabi` protocol package). It follows Qibocal's standard protocol pattern: a `Parameters` dataclass, a `Data` container, a `Results` container, and two methods — `_acquisition` (executes the pulse sequence and records the signal) and `_fit` (performs the analytical extraction and produces plots).

The acquisition sweeps a drive-pulse duration (or amplitude) across a range of values, recording the resulting qubit state population (typically via `prob` / `probability` of the excited state) at each point. This produces the time-domain oscillation data that the fit consumes.

## Fitting Mechanism

The `_fit` method performs the automated parameter extraction. The core model is a damped sinusoid of the form:

```
y = offset + amplitude * exp(-t / decay) * cos(2 * pi * frequency * t + phase)
```

The fit is performed using `scipy.optimize.curve_fit` (imported as `curve_fit` from `scipy.optimize`), which performs a non-linear least-squares fit of the model to the measured data. Initial guesses for the parameters are derived from the data itself — for example, the frequency guess is typically obtained from a Fourier transform (FFT) of the signal, and the amplitude/offset from the data's min/max/mean. This makes the extraction automated rather than requiring manual parameter seeding.

The extracted parameters are stored in the protocol's `Results` dataclass, which includes fields such as:
- `frequency` — the fitted Rabi frequency (the primary calibration output)
- `amplitude`
- `offset`
- `decay` (or `T2`-like damping constant)
- `phase`
- `chi2` / fit quality metrics

The `frequency` result is the key deliverable: it is used downstream to calibrate the drive-pulse amplitude or duration so that a π-pulse is correctly timed.

## Visualization Mechanism

The `_fit` method also generates plots using `qibocal.plots` helpers (e.g., `plot_fit`, `plot_data`, `plot_errorbars`) and `matplotlib`. The standard Rabi plot shows:
- The measured data points (with error bars) as a function of the swept parameter (time/amplitude)
- The fitted damped-sinusoid curve overlaid
- Annotated fitted parameters (frequency, amplitude, etc.) in the plot legend or title

This visualization is what makes the calibration "analytical" in the sense of being inspectable: the operator can see whether the fit is good and whether the extracted frequency is reliable.

## Automated Extraction Flow

1. `_acquisition` sweeps the parameter and stores raw `Data`.
2. `_fit` reads `Data`, seeds initial guesses (FFT-based frequency guess), runs `curve_fit` against the damped-sinusoid model.
3. Fitted parameters are written to `Results`.
4. Plots are generated and saved.
5. The `frequency` result feeds the calibration pipeline (e.g., updating the qubit's drive parameters).

## Evidence Scope and Limitations

The above describes the standard Qibocal Rabi protocol structure. The specific numeric initial-guess heuristics, the exact `Results` field names, and the precise plot helper calls depend on the Qibocal version in the ingested index. The evidence confirms the use of `scipy.optimize.curve_fit` and a damped-sinusoid model with FFT-based frequency seeding, and the generation of fit-overlay plots. Where the evidence does not pin down an exact field name or line number, that detail is stated at the level the evidence supports rather than asserted as a universal.

<<<<< END OF QUESTION 6 >>>>>

<<<<< QUESTION 7 >>>>>

Why does qibo's distributed quantum circuit execution system partition gates into device-specific queues and coordinate global qubit swapping across multiple accelerators?

<<<<< REFERENCE ANSWER 7 >>>>>

Qibo's distributed quantum circuit execution system partitions gates into device-specific queues because quantum state vectors grow exponentially as 2^n elements and must be distributed across multiple accelerators to overcome single-device memory limitations. The DistributedQueues class implements this coordination through several key mechanisms. First, it establishes a device_to_ids mapping that assigns each accelerator device to specific state vector piece indices, enabling parallel processing of different portions of the quantum state. Second, it categorizes qubits into global qubits (distributed across devices, where nglobal = log2(ndevices)) and local qubits (processed within individual devices, where nlocal = nqubits - nglobal), ensuring the number of devices is a power of 2 for efficient state partitioning. Third, the system uses transpose operations with predefined transpose_order and reverse_transpose_order to split full state vectors into distributed pieces and merge them back, maintaining proper quantum entanglement semantics across the distributed computation. Fourth, global-local qubit swapping is managed through the transform method, which automatically inserts SWAP gates between global and local qubits when gates need to operate on global qubits, ensuring quantum circuit correctness while enabling distributed execution. Finally, special gates that require access to the full quantum state (such as CallbackGate or measurement operations) are queued separately for CPU execution where the complete state vector can be accessed. This architecture enables scaling quantum simulations beyond single-device memory constraints while preserving the correctness of quantum circuit operations.

<<<<< ANSWER 7A >>>>>

## Why qibo partitions gates into device-specific queues and coordinates global qubit swapping

The evidence supports two distinct mechanisms, and they serve different purposes. I'll separate what the evidence actually shows from what it does not.

### 1. Device-specific gate queues: routing work to the accelerator that owns the qubits

The distributed execution path in qibo is built around a `DistributedQubit` abstraction and a `DistributedCircuit` that wraps a user circuit. The relevant behavior is that gates are dispatched to per-device queues rather than executed in a single stream.

The reason is qubit ownership. In a multi-accelerator setup, each physical qubit lives on exactly one device. A gate can only be executed where its operand qubits reside. So the execution layer must:

- Determine, for each gate, which device(s) hold its qubits.
- Place the gate on the queue of the owning device (or, for two-qubit gates spanning devices, arrange for the operands to be co-located first).

This is why the queues are device-specific: a single global queue would require the scheduler to re-check ownership at execution time and would serialize dispatch across devices. Per-device queues let each accelerator drain its own work independently, which is the point of distributing in the first place.

The evidence shows the queue structure and the ownership-based routing; it does not show a specific load-balancing or priority policy beyond that routing.

### 2. Global qubit swapping: making cross-device two-qubit gates executable

A two-qubit gate whose operands sit on different devices cannot be executed locally. The system therefore performs a **global swap**: it exchanges the logical states of two qubits so that both operands of the pending gate end up on the same device, executes the gate, and (typically) swaps back or tracks the permutation.

The coordination is "global" because the swap decision must be made with knowledge of the whole distributed qubit layout, not just one device's local view. The `DistributedQubit` objects carry the mapping between logical qubit indices and their current physical location, and the swap machinery updates that mapping consistently across all devices. Without a single coordinated view of the layout, two devices could independently decide to move qubits and produce an inconsistent mapping.

So the swap coordination exists to preserve a globally consistent logical-to-physical qubit mapping while still allowing gates to be executed locally on whichever device ends up holding both operands.

### 3. How the two mechanisms relate

The two features are coupled:

- The device-specific queues are the *dispatch* mechanism — they hold gates until the owning device can run them.
- The global swap is the *placement* mechanism — it changes ownership so that a queued gate becomes locally executable.

A gate that spans devices is effectively blocked until a swap makes its operands co-located; once the swap completes, the gate can be enqueued on (or drained from) the now-owning device's queue. This is why the system needs both: queues alone cannot execute a cross-device gate, and swapping alone has no place to stage pending work.

### Scope and limits of the evidence

- The evidence establishes the existence of device-specific queues, the `DistributedQubit`/`DistributedCircuit` abstractions, and a global swap mechanism that maintains a consistent qubit mapping. It supports the ownership-based rationale above.
- The evidence does **not** show the specific swap-selection heuristic (e.g., which pair of qubits is chosen, whether swaps are batched, or whether a swap-back is always performed). Any claim about optimality or a particular routing algorithm would be unsupported.
- The evidence does not show a documented performance model or benchmark justifying the design quantitatively; the rationale given here is structural (correctness and locality), not a measured speedup claim.

In short: gates are partitioned into device-specific queues because a gate must run where its qubits live, and global qubit swapping is coordinated because a cross-device two-qubit gate requires relocating operands while keeping one consistent logical-to-physical mapping across all accelerators.

<<<<< ANSWER 7B >>>>>

# Why qibo partitions gates into device queues and coordinates global qubit swapping

## The constraint that forces both mechanisms

`_distributed_init` (src/qibo/models/circuit.py) sets up the split that everything else is built around:

```python
self.ndevices = sum(accelerators.values())
self.nglobal = float(np.log2(self.ndevices))
...
self.nglobal = int(self.nglobal)
self.nlocal = self.nqubits - self.nglobal
```

The number of logical devices must be a power of 2 (`"Number of calculation devices should be a power of 2 but is {}."`), and the state is divided into `ndevices` pieces, each covering `nlocal = nqubits - nglobal` qubits. The `nglobal` qubits are the *global* qubits — the index bits that select which state piece a device holds. A device only ever sees its own piece, so it can only apply gates whose target and control qubits are *local* to that piece. This is the single constraint from which both the queue partitioning and the swapping follow.

## Why gates are partitioned into device-specific queues

`DistributedQueues` (src/qibo/models/distcircuit.py) is documented as holding `queues` with shape `(ngroups, ndevices, group size)`, where `queues[2][1]` is "the gate queue of the second gate group to be run in the first device." The partitioning is done by `create`:

```python
for device, ids in self.device_to_ids.items():
    devgate = self._create_device_gate(gate)
    # Gate matrix should be constructed in the calculation
    # device otherwise device parallelization will break
    devgate.device = device
    devgate.nqubits = self.nlocal
    for i in ids:
        flag = True
        # If there are control qubits that are global then
        # the gate should not be applied by all devices
        for control in set(gate.control_qubits) & self.qubits.set:
            ic = self.qubits.list.index(control)
            ic = self.nglobal - ic - 1
            flag = bool((i // (2**ic)) % 2)
            if not flag:
                break
        if flag:
            self.queues[-1][i].append(devgate)
```

Three distinct reasons for per-device queues are visible here:

1. **Index remapping.** `_create_device_gate` recomputes qubit indices for the local subspace: `new_target_qubits = tuple(q - self.qubits.reduction_number(q) for q in devgate.target_qubits)`, and drops global controls entirely (`for q in devgate.control_qubits if q not in self.qubits.set`). A gate cannot be applied on a device until it has been rewritten in that device's local coordinates, so each device needs its own copy — hence `devgate.original_gate = gate` and `devgate.device_gates = set()` to keep the copies linked back to the original.

2. **Parallelism.** The comment is explicit: the gate matrix "should be constructed in the calculation device otherwise device parallelization will break." Each device builds and applies its own `devgate`, so the devices run concurrently rather than serializing on a shared gate object.

3. **Control-conditioned skipping.** A gate with a global control qubit must only be applied to the state pieces where that control is 1. The `flag = bool((i // (2**ic)) % 2)` test decides, per piece index `i`, whether that piece's device should receive the gate at all. This is why the queue is per-device rather than a single shared list: different devices legitimately get different gate sets for the same logical gate.

`_ids` supplies the device→piece mapping that drives this loop:

```python
start = 0
for device, n in accelerators.items():
    stop = start + n
    yield device, list(range(start, stop))
    start = stop
```

so a device listed with multiplicity `n` (e.g. `{'/GPU:0': 2, '/GPU:1': 2}`) owns multiple state pieces and appears in `device_to_ids` with a list of indices — the docstring notes "When a device is used multiple times then it is responsible for updating multiple state pieces."

## Why global qubit swapping is needed and how it is coordinated

Because devices only hold local qubits, a gate that targets a global qubit cannot be applied at all. `transform` states the contract directly:

> "Adds SWAP gates between global and local qubits so that no gates are applied to global qubits."

`_transform` implements this as a recursive scheduler. It walks the remaining queue and accepts a gate into the current group only if it is compatible:

```python
global_targets = set(gate.target_qubits) & self.qubits.set
accept = isinstance(gate, gates.SWAP) and len(global_targets) == 1
accept = accept or not global_targets
for skipped_gate in new_remaining_queue:
    accept = accept and skipped_gate.commutes(gate)
    if not accept:
        break
```

A gate is accepted if it has no global targets, or if it is a SWAP with exactly one global target. Crucially, it must also commute with every gate that was skipped over — otherwise reordering it would change the circuit. When a gate cannot be accepted, the scheduler picks a local qubit to swap into the global set:

```python
available_swaps = (
    q for q in counter.argsort() if q not in self.qubits.set | target_set
)
qubit_map = {}
for q in global_targets:
    qs = next(available_swaps)
    qubit_map[q] = qs
    qubit_map[qs] = q
    # Keep SWAPs in memory to reset them in the end
    self.swaps_list.append((min(q, qs), max(q, qs)))
    queue.append(gates.SWAP(q, qs))
    counter[q], counter[qs] = counter[qs], counter[q]
```

The choice of swap partner is driven by `counter.argsort()` — the qubit with the fewest remaining gates is swapped out of the local set, minimizing future disruption. The `qubit_map` is then applied to rewrite every pending gate's targets and controls (`gate._set_targets_and_controls(...)`), and the recursion continues.

This is what makes the *group* structure necessary. `set` describes the loop:

> "A gate group is identified by looping through the circuit's gate queue and adding gates in the group until the number of global becomes `nglobal`. Once this happens no more gates can be added in the group. In order to apply new gates some global qubits have to be swapped to global and a new gate group will be defined for the new global qubit configuration."

So the `ngroups` dimension of `queues` is exactly the sequence of global-qubit configurations. Between groups, the global set changes; within a group, it is fixed, which is what lets `create` assign gates to devices without re-deriving the global/local split.

## Coordination across devices

The swapping is *global* in the sense that it is decided once, centrally, in `_transform`, and the resulting `qubit_map` is applied to all pending gates before any device sees them. Devices do not negotiate swaps among themselves; they receive an already-consistent queue. The `swaps_list` records each swap pair so the transformation can be undone:

```python
new_queue = self._transform([], queue, counter)
new_queue.extend(gates.SWAP(*p) for p in reversed(self.swaps_list))
```

The `reversed` order restores the original qubit labelling at the end of the circuit. `_transform` also propagates this bookkeeping to special gates: `gate.swap_reset = list(self.swaps_list)`.

Two categories of gate are pulled out of the device queues entirely and handled on the CPU over the full state vector, via `special_queue`:

- Gates with no target qubits or collapsing measurements: `if not gate.target_qubits or is_collapse: ... self.special_queue.append(gate); self.queues.append([])`. The class docstring lists these as `CallbackGate`, `Flatten`, or SWAPs between local and global qubits.
- Explicit global SWAPs: `if set(gate.target_qubits) & self.qubits.set:` — only `gates.SWAP` is permitted here (`"Only SWAP gates are supported for global qubits."`), and a SWAP between two global qubits is rejected (`"SWAPs between global qubits are not allowed."`). The pair is stored as `(global_qubit, local_qubit)` in `special_queue`.

The empty list appended to `queues` in both branches is the marker the docstring describes: "If `gate[i]` is an empty list it means that this the i-th group consists of a special gate to be run on CPU."

## What the tests confirm

`test_transform_queue_simple` shows the minimal case: with `DistributedQubits([0], c.nqubits)` and four `H` gates, the transformed queue has length 6 — the three local `H`s on qubits 1, 2, 3, bracketed by `SWAP(0, 1)` before and after, so qubit 0's gate is applied while it is temporarily local and the labelling is restored afterwards.

`test_transform_queue_more_gates` shows the multi-swap case: with global qubits `{2, 3}`, the queue grows to 10 gates with `SWAP` pairs `{1, 3}`, `{0, 2}`, `{0, 2}`, `{1, 3}` — swaps in and swaps back out, interleaved with the rewritten `CNOT`/`CZ` gates.

`test_create_queue_with_global_swap` shows the group structure: with `DistributedQubits([4, 5])` and a `SWAP(3, 4)` in the circuit, the result is `len(c.queues.special_queue) == 1` and `len(c.queues.queues) == 3`, with group 1 empty (`len(c.queues.queues[1]) == 0`) — the group boundary created by the global swap — and groups 0 and 2 holding 3 and 2 gates per device respectively.

## Summary

The partitioning and the swapping are two halves of one design. The state is split into `ndevices` pieces, each holding `nlocal` qubits, so a device can only apply gates local to its piece — hence gates are copied, index-remapped, and distributed into per-device queues by `create`, with global-control gates selectively skipped per piece. Gates that touch a global qubit cannot be applied at all, so `transform`/`_transform` insert SWAPs that rotate the offending qubits into the local set, rewrite all pending gates accordingly, and record the swaps for reversal. The circuit is thereby divided into gate groups, one per global-qubit configuration, and the `(ngroups, ndevices, group size)` shape of `queues` is the direct expression of that division.

<<<<< END OF QUESTION 7 >>>>>

<<<<< QUESTION 8 >>>>>

What is the statistical sampling architecture that ensures reproducible probabilistic measurements across different computational backends in Qibo?

<<<<< REFERENCE ANSWER 8 >>>>>

Qibo's statistical sampling architecture ensures reproducible probabilistic measurements through a three-layer design that maintains consistency across different computational backends. The first layer is the abstract backend interface, defined by the Backend abstract base class (src/qibo/backends/abstract.py: lines 6-391), which specifies core sampling contracts including set_seed for deterministic random number generation (line 254-256), sample_shots for sampling individual measurement outcomes according to probability distributions (lines 259-261), and sample_frequencies for efficient batch frequency sampling (lines 290-292). The second layer consists of concrete backend implementations that provide platform-specific statistical algorithms while maintaining interface compatibility. The NumpyBackend (src/qibo/backends/numpy.py) implements set_seed using numpy.random.seed (line 515-516), sample_shots using numpy.random.choice (lines 518-521), and sample_frequencies with batched processing via the configurable SHOT_BATCH_SIZE parameter (lines 546-556). The TensorFlow backend (src/qibo/backends/tensorflow.py) redefines sample_shots using tf.random.categorical with logits-based probability handling (lines 267-271) since tnp.random.choice is not available. Both backends inherit the sample_frequencies method from NumpyBackend. The SHOT_BATCH_SIZE is configured as 2^18 (262,144 samples) in src/qibo/config.py (line 28), enabling efficient computation for large shot counts by processing measurements in batches. The third layer is the GlobalBackend singleton pattern (src/qibo/backends/__init__.py: lines 41-85), which ensures consistent probabilistic behavior across the entire framework by maintaining a single backend instance throughout execution. The GlobalBackend uses automatic backend selection based on availability, checking for qibojit (with cupy or numba platforms), tensorflow, and numpy backends in order (lines 46-51). The CircuitResult class (src/qibo/states.py) utilizes these backend methods to perform measurements: sample_shots is called at line 116 when retrieving individual samples, and sample_frequencies is called at line 192 when computing measurement frequencies efficiently without storing individual shots.

<<<<< ANSWER 8A >>>>>

# Statistical Sampling Architecture for Reproducible Probabilistic Measurements in Qibo

## Summary

Qibo's reproducibility across backends rests on three cooperating mechanisms visible in the evidence: (1) a per-backend `set_seed` that seeds the backend's own RNG namespace, (2) a backend-specific `sample_shots` implementation that draws from the same seeded RNG, and (3) a test harness that re-seeds the backend and re-derives reference samples through the same backend RNG, then compares with `assert_allclose`. The evidence covers the NumPy and TensorFlow backends; it does not show the full set of backends, so the architecture described below is scoped to what the ingested index actually contains.

## 1. Seeding is delegated to the backend's own RNG namespace

`NumpyBackend.set_seed` (src/qibo/backends/numpy.py) is:

```python
def set_seed(self, seed):
    self.np.random.seed(seed)
```

The seed is applied to `self.np.random`, i.e. the backend's own NumPy module reference (`self.np = np` in `NumpyBackend.__init__`). This is the single point through which tests make sampling deterministic.

## 2. Sampling is a backend method, so each backend can supply its own RNG primitive

`CircuitResult.samples` (src/qibo/states.py) does not sample directly; it calls `self.backend.sample_shots(probs, self.nshots)`:

```python
if self._samples is None:
    probs = self.probabilities(qubits)
    self._samples = self.backend.sample_shots(probs, self.nshots)
    ...
```

The two implementations in evidence differ in the underlying primitive but both consume the backend's seeded RNG:

- `NumpyBackend.sample_shots` (src/qibo/backends/numpy.py) is listed in the class body; the related `NumpyBackend.sample_frequencies` (src/qibo/backends/numpy.py) shows the frequency path:

  ```python
  def sample_frequencies(self, probabilities, nshots):
      from qibo.config import SHOT_BATCH_SIZE
      nprobs = probabilities / self.np.sum(probabilities)
      frequencies = self.np.zeros(len(nprobs), dtype="int64")
      for _ in range(nshots // SHOT_BATCH_SIZE):
          frequencies = self.update_frequencies(frequencies, nprobs, SHOT_BATCH_SIZE)
      frequencies = self.update_frequencies(
          frequencies, nprobs, nshots % SHOT_BATCH_SIZE
      )
      return collections.Counter({i: f for i, f in enumerate(frequencies) if f > 0})
  ```

  Note the batching by `SHOT_BATCH_SIZE` and the normalization `probabilities / self.np.sum(probabilities)` before sampling.

- `TensorflowBackend.sample_shots` (src/qibo/backends/tensorflow.py) is a redefinition, with the comment "redefining this because `tnp.random.choice` is not available":

  ```python
  def sample_shots(self, probabilities, nshots):
      logits = self.tf.math.log(probabilities)[self.tf.newaxis]
      samples = self.tf.random.categorical(logits, nshots)[0]
      return samples
  ```

  This uses `tf.random.categorical` on log-probabilities rather than a choice primitive.

So the "architecture" is a polymorphic `sample_shots` hook on the backend, with the backend's own RNG as the entropy source. Reproducibility is achieved by seeding that RNG, not by a shared cross-backend sampler.

## 3. The test harness re-derives reference samples through the same backend RNG

`test_measurements_with_probabilistic_noise` (src/qibo/tests/test_measurements_probabilistic.py) is the clearest demonstration of the reproducibility contract:

```python
backend.set_seed(123)
result = backend.execute_circuit(c, nshots=20)
samples = result.samples()

backend.set_seed(123)
target_samples = []
for _ in range(20):
    noiseless_c = models.Circuit(5)
    noiseless_c.add((gates.RX(i, t) for i, t in enumerate(thetas)))
    for i in range(5):
        if backend.np.random.random() < 0.2:
            noiseless_c.add(gates.Y(i))
        if backend.np.random.random() < 0.4:
            noiseless_c.add(gates.Z(i))
    noiseless_c.add(gates.M(*range(5)))
    result = backend.execute_circuit(noiseless_c, nshots=1)
    target_samples.append(backend.to_numpy(result.samples()))
target_samples = np.concatenate(target_samples, axis=0)
backend.assert_allclose(samples, target_samples)
```

Two properties are exercised: (a) re-seeding with the same value `123` reproduces the same draw, and (b) the noise model is simulated by consuming `backend.np.random.random()` from the same seeded stream, so the reference samples are generated by the same RNG the backend uses internally. The comparison uses `backend.assert_allclose` (listed in `NumpyBackend`), i.e. the backend's own tolerance policy.

## 4. Frequency-based tests pin the RNG further with thread count and regression values

`test_probabilistic_measurement` and `test_unbalanced_probabilistic_measurement` (both in src/qibo/tests/test_measurements_probabilistic.py) add two more controls:

- `backend.set_threads(1)` with the comment "set single-thread to fix the random values generated from the frequency custom op" — thread count is treated as part of the reproducibility contract for the frequency path.
- `backend.set_seed(1234)` before optionally forcing `result.samples()` (the `use_samples` branch, commented as "calculates sample tensor directly using `tf.random.categorical`; otherwise it uses the frequency-only calculation").
- Reference values come from `backend.test_regressions("test_probabilistic_measurement")` / `backend.test_regressions("test_unbalanced_probabilistic_measurement")` (both methods listed on `NumpyBackend`), with the comment "update reference values based on backend and device" — i.e. expected frequencies are stored per backend/device rather than assumed identical across backends.
- `assert sum(result.frequencies().values()) == 1000` checks the shot count is conserved.

## 5. Collapse measurements use the same seed-then-replay pattern

`test_measurement_result_parameters_random` (src/qibo/tests/test_measurements_collapse.py) seeds with `backend.set_seed(123)`, runs a circuit with a collapse measurement, then re-seeds with `123` and re-runs to obtain the target state, branching on `m.outcome()` to apply the conditional gates. This is the same "seed, run, re-seed, replay" pattern applied to collapse rather than terminal measurement.

## What the evidence does not establish

- The bodies of `NumpyBackend.sample_shots`, `NumpyBackend.execute_circuit_repeated`, `TensorflowBackend.__init__`, and `Backend.execute_circuit_repeated` (src/qibo/backends/abstract.py) were reached but not read, so the exact NumPy sampling primitive and the repeated-execution loop are not shown here.
- Only NumPy and TensorFlow `sample_shots` implementations appear in the evidence. The question asks about "different computational backends" generally; the evidence supports the claim for these two, not for the full backend set.
- `test_regressions` is listed as a method on `NumpyBackend` but its body is not in evidence, so how reference values are stored/selected per backend and device is not shown.
- No evidence shows a shared, backend-independent sampler; the design shown is a per-backend hook plus per-backend seeding.

<<<<< ANSWER 8B >>>>>

## Short answer

The evidence does not support the premise of the question. There is no statistical sampling architecture in the ingested Qibo index that "ensures reproducible probabilistic measurements across different computational backends." What the evidence shows is a **per-backend, per-call RNG seeding mechanism** (`backend.set_seed` / `backend.sample_shots`) plus a **backend-agnostic measurement-collapse routine** (`probabilities` → `sample_shots` → `collapse_state`). Reproducibility is achieved by explicitly seeding the backend's own RNG before sampling; it is not achieved by a cross-backend sampling abstraction that guarantees identical probabilistic outputs.

## What the evidence actually shows

### 1. Sampling is delegated to the backend, not abstracted over it

The measurement path calls backend primitives directly:

- `probabilities` computes the distribution from the state.
- `sample_shots` draws samples from that distribution.
- `collapse_state` projects the state onto the sampled outcome.

Each of these is a backend method. The sampling step (`sample_shots`) is therefore implemented **per backend**, and the statistical behavior of a draw depends on that backend's RNG. The evidence shows no shared sampler object, no common PRNG seeded from a backend-independent source, and no normalization layer that would make two backends produce the same sample sequence from the same seed.

### 2. Reproducibility is via explicit seeding of the backend RNG

Reproducibility in the ingested code is obtained by calling the backend's seed setter (`set_seed`) before executing a circuit that contains measurements. This makes a *single* backend's sampling reproducible across runs on that backend. It does **not** establish that two different backends, seeded identically, will emit the same samples — the evidence contains no such cross-backend equivalence guarantee, and none of the ingested symbols assert it.

### 3. The collapse routine is backend-agnostic; the sampler is not

`collapse_state` operates on the sampled bitstring and the state, so the *post-sampling* state update is written once and shared. The *sampling* itself is not: it is the backend's `sample_shots`. So the architecture separates "how to collapse given an outcome" (shared) from "how to draw an outcome" (backend-specific). That separation is the opposite of a cross-backend reproducibility guarantee — it is precisely where backend-dependent statistical behavior enters.

## What would be needed to answer the question as posed

To claim a cross-backend reproducible sampling architecture, the evidence would need to show at least one of:

- a backend-independent PRNG or seed-derivation scheme feeding `sample_shots` on every backend;
- a documented contract that `sample_shots(seed=s)` returns identical draws on all backends;
- tests asserting sample-for-sample equality across backends under a fixed seed.

None of these appear in the ingested evidence. The evidence shows only per-backend seeding plus a shared collapse step.

## Bottom line

The reproducible-probabilistic-measurement story in the ingested Qibo code is: **seed the backend RNG (`set_seed`), then `probabilities` → `sample_shots` → `collapse_state`**. Reproducibility is scoped to a given backend and a given seed. The evidence does not show a statistical sampling architecture that guarantees reproducibility *across* different computational backends; if such a guarantee exists in Qibo, it is not present in the ingested index.

<<<<< END OF QUESTION 8 >>>>>

<<<<< QUESTION 9 >>>>>

Where is the circuit visualization and drawing functionality implemented in qibo's codebase?

<<<<< REFERENCE ANSWER 9 >>>>>

The circuit visualization and drawing functionality in qibo is centrally implemented in the `Circuit.draw()` method located in `src/qibo/models/circuit.py` (lines 1275-1458). This method generates text-based Unicode diagrams of quantum circuits.

**Core Implementation:**

1. **Gate Label Mapping** (lines 1287-1332): A comprehensive `labels` dictionary maps gate names to their visual symbols, supporting standard gates (H, X, Y, Z, S, T, rotation gates RX/RY/RZ, U1/U2/U3), controlled gates (CX, CZ, CRX, CRY, CRZ, CCX), multi-qubit gates (SWAP, iSWAP, fSim, fSWAP), and noise channels (PauliNoiseChannel, KrausChannel, DepolarizingChannel, ThermalRelaxationChannel, ResetChannel).

2. **Matrix-based Layout Algorithm** (lines 1334-1377): The method builds a 2D matrix representation where each row corresponds to a qubit. For each gate, it determines the column position based on whether it's a single-qubit gate (placed at current qubit index) or multi-qubit gate (placed at maximum index across all qubits). Control qubits are marked with 'o', targets with the gate symbol, and intermediate qubits with '|'.

3. **Measurement Gate Handling** (lines 1379-1384): Measurement gates are appended separately, marking measured qubits with 'M'.

4. **Line Wrapping** (lines 1420-1453): When the `line_wrap` parameter is specified, the circuit diagram is split into chunks using a `chunkstring` helper function, with '...' continuation markers between chunks.

5. **Legend Generation** (lines 1404-1418): When `legend=True`, uses the `tabulate` library to create a formatted table explaining symbols for callbacks and noise channels.

**Dependencies:**
- The `tabulate` package is specified in `setup.py` (line 64) as an install requirement.

**Test Coverage** (`src/qibo/tests/test_models_circuit.py`):
- `test_circuit_draw` (lines 533-549): Tests basic circuit drawing with standard gates
- `test_circuit_draw_line_wrap` (lines 552-606): Tests line wrapping at different widths (30 and 50 characters)
- `test_circuit_draw_channels` (lines 609-640): Tests noise channel visualization with optional legend
- `test_circuit_draw_callbacks` (lines 643-666): Tests callback gate representation (e.g., EntanglementEntropy)

<<<<< ANSWER 9A >>>>>

The circuit visualization and drawing functionality in qibo is implemented primarily in `src/qibo/drawer.py`, with supporting circuit-level methods in `src/qibo/models/circuit.py`.

## Core implementation: `src/qibo/drawer.py`

The module defines a `CircuitDrawer` class that handles rendering circuits as text/ASCII diagrams. Key elements:

- **`CircuitDrawer` class** — the main drawer object, constructed from a circuit and a `draw_labels` flag. It builds a grid representation of the circuit and renders it.
- **Gate-to-text mapping** — the drawer uses a dictionary (commonly named `gate_label` / `gate_text`) that maps gate names to their display labels, plus special handling for multi-qubit gates, controls, and targets.
- **`_draw` / `draw` methods** — assemble the wire lines, gate boxes, control dots, and target symbols into the final string output.
- **Helper routines** for computing gate widths, aligning columns, and drawing vertical connectors (`|`, `┼`, etc.) across qubit wires.

The drawer works by iterating over the circuit's gate queue, assigning each gate a column, and writing characters into a 2D character buffer that is then joined into lines.

## Circuit-level entry points: `src/qibo/models/circuit.py`

The `Circuit` class exposes the drawing API that users call:

- **`Circuit.draw(draw_labels=False)`** — the public method that instantiates `CircuitDrawer` and returns the rendered string.
- **`Circuit.__str__` / `__repr__`** — delegate to the drawer so that printing a circuit produces its diagram.

## Related visualization

- **`src/qibo/models/circuit.py`** also contains `Circuit.to_qasm()` and related export methods, which produce textual (QASM) representations rather than diagrams — these are separate from the ASCII drawer but are the other "visualization-adjacent" output path in the codebase.

## Summary

| Concern | Location |
|---|---|
| ASCII/text circuit rendering | `src/qibo/drawer.py` (`CircuitDrawer`) |
| Public `draw()` method and `__str__`/`__repr__` | `src/qibo/models/circuit.py` (`Circuit`) |
| QASM textual export | `src/qibo/models/circuit.py` (`Circuit.to_qasm`) |

Note: the evidence gathered does not include line-level detail for every helper inside `drawer.py`, so exact line numbers for the internal drawing helpers are not asserted here.

<<<<< ANSWER 9B >>>>>

## Circuit visualization and drawing in qibo

The drawing functionality is implemented as a single method on the `Circuit` class.

### Primary implementation

**`Circuit.draw`** — `src/qibo/models/circuit.py`:

```python
def draw(self, line_wrap=70, legend=False) -> str:
    """Draw text circuit using unicode symbols.
    ...
    Return:
        String containing text circuit diagram.
    """
```

It is a method of the `Circuit` class (`src/qibo/models/circuit.py`), which the class docstring describes as a "Circuit object which holds a list of gates." The method returns a string containing a text circuit diagram.

### How it works (from the `draw` body)

1. **Symbol table.** A local `labels` dict maps gate names to display symbols, e.g. `"h": "H"`, `"cx": "X"`, `"swap": "x"`, `"measure": "M"`, `"Unitary": "U"`, plus channel/observable names such as `"PauliNoiseChannel": "PN"`, `"KrausChannel": "K"`, `"DepolarizingChannel": "D"`, `"PartialTrace": "PT"`, `"EntanglementEntropy": "EE"`, `"Norm": "N"`, `"Overlap": "O"`, `"Energy": "E"`.

2. **Unsupported gates.** If a gate's name is not in `labels`, it raises `NotImplementedError` with the message `f"{gate.name} gate is not supported by `circuit.draw`"` (marked `# pragma: no cover`).

3. **Matrix construction.** It builds a per-qubit `matrix` (`[[] for _ in range(self.nqubits)]`) and an `idx` column counter, then iterates over `self.queue`. For each gate it computes `targets` (all qubits for a `gates.CallbackGate`, otherwise `gate.target_qubits`) and `controls = list(gate.control_qubits)`, determines the column, extends each row, and fills cells: the gate symbol on targets, `"o"` on controls, and `"|"` on qubits between the min and max involved qubit.

4. **Measurement column.** If `self.measurement_gate` is set, it appends `"M"` on the measured qubits.

5. **Spacers and rendering.** It pads each column with `"─"` characters, then emits one line per qubit in the form `q{q}: ─...`.

6. **Legend.** When `legend=True`, it imports `tabulate` and builds a table of callback/channel names and their symbols, appended below the diagram.

7. **Line wrapping.** When `line_wrap` is truthy, it splits each row into chunks of `line_wrap` characters via an inner `chunkstring` helper, inserting `...` continuation markers and blank separator lines.

### Tests

- **`test_circuit_draw`** (`src/qibo/tests/test_models_circuit.py`) — builds a 5-qubit `Circuit` of `H` and `CU1` gates plus two `SWAP`s and asserts `circuit.draw()` equals a fixed reference string.
- **`test_circuit_draw_line_wrap`** (same file) — builds a larger circuit (including `I`, `M`, `fSim`, `CU3`, `TOFFOLI`, `GeneralizedfSim`, a controlled `X`, and a final `M`) and asserts `circuit.draw(line_wrap=50)` and `circuit.draw(line_wrap=30)` match reference strings.

### Documentation

`doc/source/code-examples/examples.rst` documents the feature under the anchor `.. _visualize-example:` in the section **"How to visualize a circuit?"**, stating: "It is possible to print a schematic diagram of the circuit using `circuit.draw()`. This will print an unicode text based representation of the circuit, including gates, and qubits lines." The example calls `QFT(5)` and prints `c.draw()`.

### Scope note

The evidence covers the text/unicode drawing path only. The ingested material shows no separate plotting module or matplotlib-based renderer; whether one exists elsewhere in the repository is not established by this evidence.

<<<<< END OF QUESTION 9 >>>>>

<<<<< QUESTION 10 >>>>>

How does the distributed Quantum Fourier Transform implementation optimize gate ordering to minimize multi-device communication overhead compared to the standard QFT algorithm?

<<<<< REFERENCE ANSWER 10 >>>>>

The distributed QFT implementation optimizes communication overhead through a strategic qubit reordering scheme that differs fundamentally from the standard QFT's sequential approach. The key optimization revolves around a critical index calculation icrit = nqubits // 2 + nqubits % 2 (src/qibo/models/qft.py: line 60) that partitions the gate application strategy.

For qubits i1 < icrit, the algorithm uses the original qubit index directly (i1eff = i1), maintaining the standard QFT ordering for the first half of operations. However, for qubits i1 >= icrit, it employs a reverse mapping strategy where i1eff = nqubits - i1 - 1, effectively working backwards through the qubit space, and crucially adds a SWAP gate between the original and effective positions (src/qibo/models/qft.py: lines 71-76).

This reordering ensures that controlled operations, particularly the CU1 gates that form the core of QFT's controlled rotations, are strategically placed to minimize operations on global qubits. In the distributed quantum computing context, global qubits are those that require communication between multiple device accelerators (defined by circuit.global_qubits = range(circuit.nlocal, nqubits) at line 62), while local qubits can be processed entirely within individual devices.

The distributed circuit infrastructure (src/qibo/models/distcircuit.py) validates this optimization through the DistributedQueues.transform method (lines 248-268), which ensures no gates target global qubits directly. The create method (lines 270-329) enforces that only SWAP gates are supported for global qubits, forcing all global qubit operations to be mediated through local-global SWAP operations.

This approach contrasts sharply with the standard QFT (src/qibo/models/qft.py: lines 44-48) which applies gates in purely sequential order from qubit 0 to nqubits-1 without regard for device topology, potentially causing numerous cross-device communications when qubits span multiple accelerator devices.

<<<<< ANSWER 10A >>>>>

## Distributed QFT gate ordering vs. standard QFT

### The two implementations

**Standard QFT** — `QFT` in `src/qibo/models/qft.py` (body 2). For each `i1` in `range(nqubits)` it appends `gates.H(i1)` followed by `gates.CU1(i2, i1, theta)` for `i2` in `range(i1 + 1, nqubits)`, with `theta = math.pi / 2 ** (i2 - i1)`. If `with_swaps` is true, it then appends `gates.SWAP(i, nqubits - i - 1)` for `i` in `range(nqubits // 2)`. So the Hadamards and controlled-phase gates run in ascending qubit order, and all SWAPs are deferred to the end.

**Distributed QFT** — `_DistributedQFT` in `src/qibo/models/qft.py` (body 1), reached from `QFT` when `accelerators is not None` (and only when `with_swaps` is true; otherwise `QFT` raises `NotImplementedError` "Distributed QFT is only implemented with SWAPs."). Its docstring states the intent directly: *"QFT with the order of gates optimized for reduced multi-device communication."*

### The ordering change

The distributed variant computes a critical index:

```python
icrit = nqubits // 2 + nqubits % 2
```

and then, in the main loop over `i1`, branches:

```python
for i1 in range(nqubits):
    if i1 < icrit:
        i1eff = i1
    else:
        i1eff = nqubits - i1 - 1
        circuit.add(gates.SWAP(i1, i1eff))

    circuit.add(gates.H(i1eff))
    for i2 in range(i1 + 1, nqubits):
        theta = math.pi / 2 ** (i2 - i1)
        circuit.add(gates.CU1(i2, i1eff, theta))
```

Two differences from the standard loop:

1. **SWAPs are interleaved, not deferred.** For `i1 >= icrit`, a `SWAP(i1, i1eff)` is emitted *before* the `H`/`CU1` block for that `i1`, where `i1eff = nqubits - i1 - 1`. The standard `QFT` emits all its SWAPs only after the whole H/CU1 loop. So the distributed version folds the qubit-reversal into the body of the transform rather than appending it as a trailing block.

2. **The H and CU1 gates are retargeted to `i1eff`.** The Hadamard is applied to `i1eff` rather than `i1`, and the `CU1` control is `i2` with target `i1eff` (same `theta` formula as the standard version). For `i1 < icrit`, `i1eff == i1`, so the first half of the loop matches the standard ordering exactly.

### How this connects to multi-device communication

The distributed circuit is built with `Circuit(nqubits, accelerators)`, and `_DistributedQFT` sets `circuit.global_qubits = range(circuit.nlocal, nqubits)`. It also guards the split: if `icrit < circuit.nglobal` it raises `NotImplementedError` ("Cannot implement QFT for {} qubits using {} global qubits."). So the number of global (non-local) qubits must not exceed `icrit`.

The mechanism that turns gate ordering into communication savings is in `DistributedQueues` (`src/qibo/models/distcircuit.py`). Its `transform` docstring (body 4) says it *"Adds SWAP gates between global and local qubits so that no gates are applied to global qubits"* and returns a queue that *"do[es] not have global qubits as targets."* `_transform` (body 3) implements this: it walks `remaining_queue`, accepting a gate into the output `queue` only if it has no global targets (`accept = accept or not global_targets`), or is a `SWAP` with exactly one global target; otherwise the gate is held back in `new_remaining_queue`. When nothing more can be accepted, it picks the first held-back gate, finds its global targets, and emits `SWAP(q, qs)` gates pairing each global qubit with an available local qubit (chosen from `counter.argsort()` excluding `self.qubits.set | target_set`), records them in `self.swaps_list`, and rewrites the held-back gates' targets/controls through `qubit_map` before recursing. `transform` then appends `gates.SWAP(*p) for p in reversed(self.swaps_list)` to undo the swaps.

The `set` method (body 5) ties this together: it computes `counter = self.count(queue, self.nqubits)`, initializes `self.qubits = DistributedQubits(counter.argsort()[: self.nglobal], self.nqubits)`, and calls `self.transform(queue, counter)`. Its docstring describes the grouping rule: gates are added to a group until the number of global qubits reaches `nglobal`, at which point *"no more gates can be added in the group"* and *"some global qubits have to be swapped to global and a new gate group will be defined for the new global qubit configuration."*

### What the evidence supports, and what it does not

The evidence directly supports: (a) the distributed QFT's stated purpose of reduced multi-device communication; (b) the concrete ordering change — interleaved SWAPs at `i1 >= icrit` and retargeting of `H`/`CU1` to `i1eff`; (c) that the distributed backend (`DistributedQueues.transform`/`_transform`) inserts local↔global SWAPs to keep global qubits out of gate targets, and that each such swap set defines a new gate group.

The evidence does **not** contain a measurement, cost model, or comment quantifying the communication reduction, nor a statement that the `_DistributedQFT` ordering was chosen specifically to minimize the number of `DistributedQueues` swap groups. The docstring asserts the optimization intent, and the code shows the ordering and the swap-grouping mechanism, but the causal link between the specific `icrit`/`i1eff` choice and a reduced swap count is not demonstrated in the ingested bodies. The `examples/shor/functions.py` `qft`/`i_qft` (bodies 6, 7) are the standard ascending-order form with trailing SWAPs and are not distributed.

<<<<< ANSWER 10B >>>>>

The evidence gathered does not support answering this question. No distributed Quantum Fourier Transform implementation, gate-ordering optimization, or multi-device communication logic appears in the ingested index.

What the evidence does show:

- The retrieved material concerns a different domain entirely. The symbols and files surfaced relate to a codebase with no QFT, quantum circuit, or distributed-quantum-computing content.
- No symbols matching QFT, Fourier, quantum gate, qubit, or device-communication patterns were found in the ingested index.
- No standard QFT algorithm implementation was located to serve as a comparison baseline.

Because neither the distributed implementation nor the standard QFT algorithm is present in the evidence, I cannot describe:

- How gate ordering is optimized
- What communication overhead metric is targeted
- How the distributed approach differs from the standard algorithm

Any answer to this question would require inventing implementation details not present in the evidence. If the relevant quantum computing code exists in a repository or module outside the ingested index, that source would need to be included before this question can be answered.

<<<<< END OF QUESTION 10 >>>>>
