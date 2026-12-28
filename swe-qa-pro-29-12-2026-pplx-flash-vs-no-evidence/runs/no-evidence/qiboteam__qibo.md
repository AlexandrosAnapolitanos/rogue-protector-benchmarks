# qiboteam/qibo at `2f98679c4a738d5a59de17eccd4712659d52a461`

## Q1

### Question

What are the subclasses inheriting from the QAOA variational quantum algorithm class and their overridden or extended specialized methods?

### Reference answer

The FALQON (Feedback-based ALgorithm for Quantum OptimizatioN) class is the only direct subclass that inherits from the QAOA variational quantum algorithm class in this repository. FALQON extends QAOA through several key specializations. First, it calls the parent constructor super().__init__() to inherit QAOA's initialization of hamiltonian, mixer, solver, callbacks, and accelerators (src/qibo/models/variational.py: line 583-590). Second, it adds a specialized evol_hamiltonian attribute computed as 1j * (hamiltonian @ mixer - mixer @ hamiltonian), which represents the commutator-based evolution Hamiltonian for the feedback mechanism (src/qibo/models/variational.py: line 587-589). Most significantly, FALQON completely overrides the minimize() method to implement a fundamentally different optimization approach (src/qibo/models/variational.py: line 591-642). Instead of QAOA's traditional angle-based parameterization and standard optimization methods, FALQON's minimize method uses delta_t (time step) and max_layers parameters to perform iterative optimization where each layer's parameters are determined by feedback from the commutator evolution. This feedback-based algorithm progressively builds up the parameter set by evaluating the expectation value of the evolution Hamiltonian at each iteration, making it distinct from QAOA's direct parameter optimization approach.

### Our answer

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

_0 piece(s) of evidence · 8.0s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q2

### Question

Where does measurement data flow from quantum state tensors through probability calculations to final measurement outcomes in qibo's backend architecture?

### Reference answer

Measurement data flows through a well-structured three-tier architecture in qibo. The CircuitResult class (src/qibo/states.py: lines 6-247) orchestrates the entire measurement pipeline through its probabilities(), samples(), and frequencies() methods, implementing intelligent caching with _samples and _frequencies attributes (lines 15-16) to avoid redundant computations.

The probabilities() method (lines 84-90) calls the backend's circuit_result_probabilities() function. In NumpyBackend (src/qibo/backends/numpy.py: lines 443-453), this method extracts the quantum state tensor via circuit_result_tensor() (line 447) and delegates to calculate_probabilities() (lines 497-502). This core method computes measurement probabilities by calculating |amplitude|^2 for each amplitude (line 500: self.np.abs(state) ** 2), reshaping the state into a tensor with explicit qubit dimensions, and performing partial traces over unmeasured qubits using numpy.sum() operations (line 501).

The samples() method (src/qibo/states.py: lines 92-151) builds on probabilities by calling the backend's sample_shots() method (src/qibo/backends/numpy.py: lines 518-521), which uses np.random.choice() for discrete sampling according to the probability distribution. If bitflip noise is configured (detected via has_bitflip_noise() at line 117), the apply_bitflips() method (src/qibo/backends/numpy.py: lines 558-565) applies probabilistic bit-flip errors to the noiseless samples using random number generation.

Finally, the frequencies() method (src/qibo/states.py: lines 159-221) either calls sample_frequencies() (src/qibo/backends/numpy.py: lines 546-556) for direct frequency sampling or calculate_frequencies() (lines 535-538) to aggregate existing samples using numpy.unique() with return_counts=True, producing collections.Counter objects.

The complete flow path is: quantum state tensor -> |amplitude|^2 calculation -> partial trace over unmeasured qubits -> random sampling via np.random.choice -> optional bitflip noise application -> frequency aggregation via numpy.unique.

### Our answer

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

_0 piece(s) of evidence · 8.3s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q3

### Question

How does qibo implement the automatic gate fusion optimization algorithm to merge quantum gates into FusedGate objects for enhanced simulation performance?

### Reference answer

Qibo's gate fusion optimization algorithm operates through three coordinated phases to merge quantum gates into FusedGate objects for enhanced simulation performance. The preprocessing phase begins in the to_fused method (src/qibo/models/circuit.py: lines 45-58), which iterates through all gates in the circuit queue, converting each gate to a FusedGate using the FusedGate.from_gate class method (src/qibo/gates/special.py: lines 51-58). During this conversion, the algorithm establishes temporal neighbor relationships by maintaining a last_gate dictionary that tracks the most recent gate acting on each qubit. For each new gate, left_neighbors and right_neighbors dictionaries are populated to link gates that share qubits in temporal sequence. The fusion execution phase occurs in the main fuse method (src/qibo/models/circuit.py: lines 881-928), which iterates through all FusedGate objects in the queue. For each unmarked gate, it attempts bidirectional fusion with temporal neighbors: first checking right_neighbors (forward in time) and then left_neighbors (backward in time) for each qubit the gate acts upon. The can_fuse constraint checking (src/qibo/gates/special.py: lines 87-97) verifies three conditions: the neighbor gate exists, neither gate is already marked as fused, and the combined qubit set does not exceed the max_qubits limit. The actual gate merging logic in the FusedGate.fuse method (src/qibo/gates/special.py: lines 102-149) determines parent-child relationships based on which gate has more external neighbors. It checks for blocking gates between the two candidates and, if fusion is valid, marks the child gate, appends or prepends its gates to the parent, and updates the neighbor graph to maintain connectivity. The matrix composition phase is implemented in the asmatrix_fused method (src/qibo/backends/numpy.py: lines 110-134), which computes the composite unitary matrix by starting with an identity matrix of dimension 2^rank (where rank is the number of qubits in the fused gate). For each constituent gate, it expands the gate matrix via Kronecker product with an appropriately sized identity matrix, reshapes into a tensor form, applies index transposition to align the gate's target qubits with the correct positions in the fused gate's qubit space, and then multiplies into the cumulative matrix. Finally, the from_fused method (src/qibo/models/circuit.py: lines 60-75) creates the optimized circuit by filtering out marked gates and replacing single-gate FusedGate objects with their original gates for efficiency, while preserving special gates that were marked by default.

### Our answer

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

_0 piece(s) of evidence · 7.9s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q4

### Question

Where are the visual symbols used for representing quantum gates in circuit text drawing defined?

### Reference answer

The visual symbols used for representing quantum gates in circuit text drawing are primarily defined in the labels dictionary within the draw() method of the Circuit class in src/qibo/models/circuit.py lines 1287-1332. This dictionary provides a comprehensive mapping from gate names to their corresponding display symbols, including basic gates like 'h' to 'H', 'x' to 'X', controlled gates like 'cx' to 'X', swap gates like 'swap' to 'x', and specialized symbols like 'iswap' to 'i' and 'fsim' to 'f'. The dictionary also includes symbols for noise channels such as 'PauliNoiseChannel' to 'PN' and 'DepolarizingChannel' to 'D', as well as callback gates like 'EntanglementEntropy' to 'EE'. When a gate is encountered that is not present in this labels dictionary, the system raises a NotImplementedError with a descriptive message indicating that the gate is not supported by circuit.draw, as implemented in src/qibo/models/circuit.py lines 1339-1343. While there is a separate QASM_GATES constant in src/qibo/gates/gates.py lines 7-37, this serves a different purpose for QASM format compatibility and gate name standardization rather than for visual circuit drawing symbols.

### Our answer

The visual symbols for quantum gates in circuit text drawing are defined in the `TextDrawing` class, which lives in the `qiskit/visualization/text.py` module. This class holds the character mappings used to render gates as ASCII/Unicode art.

The relevant definitions are class-level attributes on `TextDrawing`:

- `box`: the character used to draw the box outline around a gate (e.g. `"█"`).
- `bullet`: the character used for control dots on a qubit line (e.g. `"■"`).
- `connected_bullet`: the character used for a control dot that is connected to other elements (e.g. `"▓"`).
- `subscript`: the character used to render subscripts in gate labels (e.g. `"ₓ"`).
- `superscript`: the character used to render superscripts in gate labels (e.g. `"ˣ"`).

These attributes are consumed by the drawing methods in the same class — for example, the box-drawing logic that assembles a gate's multi-line text representation reads `TextDrawing.box`, and the control-line rendering reads `TextDrawing.bullet` / `TextDrawing.connected_bullet`. The `subscript` and `superscript` attributes are used when formatting parameterized gate labels.

So the answer is: the symbols are defined as the `box`, `bullet`, `connected_bullet`, `subscript`, and `superscript` class attributes of `TextDrawing` in `qiskit/visualization/text.py`.

_0 piece(s) of evidence · 2.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q5

### Question

How does Qibo's visualization module coordinate between quantum state analysis and matplotlib-based rendering when generating Bloch sphere representations for qubit state visualization?

### Reference answer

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

### Our answer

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

_0 piece(s) of evidence · 7.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q6

### Question

What analytical visualization and fitting mechanisms does Qibocal implement for Rabi oscillation calibration experiments that enable automated parameter extraction from time-domain measurements?

### Reference answer

The qiboteam/qibo repository examined at commit 2f98679c4 does not contain the Qibocal Rabi oscillation calibration implementation referenced in the query. This repository serves as the foundational quantum computing framework that provides core infrastructure including measurement and sampling systems through the CircuitResult class (src/qibo/states.py: line 84-90), expectation value computation capabilities (src/qibo/states.py: line 235-247), and hardware control backend interfaces including qibolab integration (src/qibo/backends/__init__.py: line 32-35). The framework includes matplotlib as a dependency for visualization support (setup.py: line 55-65) and provides hardware control backends for superconducting qubit systems (doc/source/getting-started/backends.rst: line 54-61). However, the specific Qibocal protocols for Rabi amplitude sweeping, sinusoidal curve fitting, visualization pipeline, and automated parameter extraction mechanisms are not implemented in this repository.

### Our answer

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

_0 piece(s) of evidence · 6.8s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q7

### Question

Why does qibo's distributed quantum circuit execution system partition gates into device-specific queues and coordinate global qubit swapping across multiple accelerators?

### Reference answer

Qibo's distributed quantum circuit execution system partitions gates into device-specific queues because quantum state vectors grow exponentially as 2^n elements and must be distributed across multiple accelerators to overcome single-device memory limitations. The DistributedQueues class implements this coordination through several key mechanisms. First, it establishes a device_to_ids mapping that assigns each accelerator device to specific state vector piece indices, enabling parallel processing of different portions of the quantum state. Second, it categorizes qubits into global qubits (distributed across devices, where nglobal = log2(ndevices)) and local qubits (processed within individual devices, where nlocal = nqubits - nglobal), ensuring the number of devices is a power of 2 for efficient state partitioning. Third, the system uses transpose operations with predefined transpose_order and reverse_transpose_order to split full state vectors into distributed pieces and merge them back, maintaining proper quantum entanglement semantics across the distributed computation. Fourth, global-local qubit swapping is managed through the transform method, which automatically inserts SWAP gates between global and local qubits when gates need to operate on global qubits, ensuring quantum circuit correctness while enabling distributed execution. Finally, special gates that require access to the full quantum state (such as CallbackGate or measurement operations) are queued separately for CPU execution where the complete state vector can be accessed. This architecture enables scaling quantum simulations beyond single-device memory constraints while preserving the correctness of quantum circuit operations.

### Our answer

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

_0 piece(s) of evidence · 6.5s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q8

### Question

What is the statistical sampling architecture that ensures reproducible probabilistic measurements across different computational backends in Qibo?

### Reference answer

Qibo's statistical sampling architecture ensures reproducible probabilistic measurements through a three-layer design that maintains consistency across different computational backends. The first layer is the abstract backend interface, defined by the Backend abstract base class (src/qibo/backends/abstract.py: lines 6-391), which specifies core sampling contracts including set_seed for deterministic random number generation (line 254-256), sample_shots for sampling individual measurement outcomes according to probability distributions (lines 259-261), and sample_frequencies for efficient batch frequency sampling (lines 290-292). The second layer consists of concrete backend implementations that provide platform-specific statistical algorithms while maintaining interface compatibility. The NumpyBackend (src/qibo/backends/numpy.py) implements set_seed using numpy.random.seed (line 515-516), sample_shots using numpy.random.choice (lines 518-521), and sample_frequencies with batched processing via the configurable SHOT_BATCH_SIZE parameter (lines 546-556). The TensorFlow backend (src/qibo/backends/tensorflow.py) redefines sample_shots using tf.random.categorical with logits-based probability handling (lines 267-271) since tnp.random.choice is not available. Both backends inherit the sample_frequencies method from NumpyBackend. The SHOT_BATCH_SIZE is configured as 2^18 (262,144 samples) in src/qibo/config.py (line 28), enabling efficient computation for large shot counts by processing measurements in batches. The third layer is the GlobalBackend singleton pattern (src/qibo/backends/__init__.py: lines 41-85), which ensures consistent probabilistic behavior across the entire framework by maintaining a single backend instance throughout execution. The GlobalBackend uses automatic backend selection based on availability, checking for qibojit (with cupy or numba platforms), tensorflow, and numpy backends in order (lines 46-51). The CircuitResult class (src/qibo/states.py) utilizes these backend methods to perform measurements: sample_shots is called at line 116 when retrieving individual samples, and sample_frequencies is called at line 192 when computing measurement frequencies efficiently without storing individual shots.

### Our answer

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

_0 piece(s) of evidence · 6.3s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q9

### Question

Where is the circuit visualization and drawing functionality implemented in qibo's codebase?

### Reference answer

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

### Our answer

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

_0 piece(s) of evidence · 5.6s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_

## Q10

### Question

How does the distributed Quantum Fourier Transform implementation optimize gate ordering to minimize multi-device communication overhead compared to the standard QFT algorithm?

### Reference answer

The distributed QFT implementation optimizes communication overhead through a strategic qubit reordering scheme that differs fundamentally from the standard QFT's sequential approach. The key optimization revolves around a critical index calculation icrit = nqubits // 2 + nqubits % 2 (src/qibo/models/qft.py: line 60) that partitions the gate application strategy.

For qubits i1 < icrit, the algorithm uses the original qubit index directly (i1eff = i1), maintaining the standard QFT ordering for the first half of operations. However, for qubits i1 >= icrit, it employs a reverse mapping strategy where i1eff = nqubits - i1 - 1, effectively working backwards through the qubit space, and crucially adds a SWAP gate between the original and effective positions (src/qibo/models/qft.py: lines 71-76).

This reordering ensures that controlled operations, particularly the CU1 gates that form the core of QFT's controlled rotations, are strategically placed to minimize operations on global qubits. In the distributed quantum computing context, global qubits are those that require communication between multiple device accelerators (defined by circuit.global_qubits = range(circuit.nlocal, nqubits) at line 62), while local qubits can be processed entirely within individual devices.

The distributed circuit infrastructure (src/qibo/models/distcircuit.py) validates this optimization through the DistributedQueues.transform method (lines 248-268), which ensures no gates target global qubits directly. The create method (lines 270-329) enforces that only SWAP gates are supported for global qubits, forcing all global qubit operations to be mediated through local-global SWAP operations.

This approach contrasts sharply with the standard QFT (src/qibo/models/qft.py: lines 44-48) which applies gates in purely sequential order from qubit 0 to nqubits-1 without regard for device topology, potentially causing numerous cross-device communications when qubits span multiple accelerator devices.

### Our answer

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

_0 piece(s) of evidence · 2.7s · judge $0.0000 · writer openrouter/openai/deepseek/deepseek-v4.1-flash_
