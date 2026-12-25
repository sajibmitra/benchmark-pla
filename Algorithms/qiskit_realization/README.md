# Heron-basis realization

Run from the root of `benchmark-pla` (Python with `qiskit==2.6.2`):

```sh
python3 Algorithms/qiskit_realization/verify_pla_covers.py
python3 Algorithms/qiskit_realization/heron.py \
  --csv Algorithms/qiskit_realization/heron_rep20.csv \
  --tex /path/to/Source/table_rep20_heron.tex
```

This processes the 20 names in manuscript Table XI in order. All evaluated
covers live in `benchmarks/esop-pla`. The corresponding PLA ON-sets remain in
`benchmarks/mcnc/Combinational/pla/All_PLAs`. For `chkn`, `dk17`, `f51m`,
`ibm`, `misex3c`, and `ryy6`, the original archived files matched the source
PLA ON-sets under OR but not under XOR. The verifier compares canonical
decision diagrams and, when needed, replaces those six `esop-pla/*.esop`
files with disjoint ESOPs derived from the original ON-sets, setting
don't-cares outside the ON-set to zero.
`--covers` selects another ESOP directory, `--benchmarks` selects a subset,
and `--qpy-dir` optionally exports both compiled circuits per available cover.
The CSV records input hashes, the Qiskit version, native gate counts,
total operations, full depth, allocated qubits, and the number of input vectors
checked per output-target setting.

Both circuits implement `|x,0,y> -> |x,0,y xor f(x)>`. The NCT baseline
uses an independent Toffoli chain for each product. The proposed trie shares
ordered prefixes and places one Toffoli at each distinct prefix; both methods
allocate a clean work qubit per AND instance and apply the inverse compute
schedule. They use the same output
incidences and literal order (static occurrence frequency, except for the
published running-example order on `misex1`). The checker simulates the
pre-transpilation instruction schedule against the original ESOP rows,
exhaustively through 12 inputs and on 4096 deterministic vectors otherwise.

Qiskit translates the circuits to `rz`, `sx`, `cz`, and `x` using optimization
level 2 and seed 42. This is basis compilation only, with no processor capacity
limit, calibrated device target, coupling map, routing, or readout. A reported
width can exceed the capacity of a single Heron processor.

## Two-product comparison

```sh
python3 Algorithms/qiskit_realization/two_product.py \
  --csv Algorithms/qiskit_realization/heron_two_product.csv \
  --tex /path/to/Source/table_rep20_heron_two.tex \
  --misex1-qpy-dir /path/to/figure-circuits
```

The two-product table uses the same covers and compiler as Table XI, but
measures only one pair per cover. The `misex1` pair is fixed to the running
example. For every other cover, the pair has the longest common signed
prefix under the full-cover ordering, with ties broken by lexicographic
input-pattern order. This favors sharing opportunities by design. The CSV
records the full patterns, their output masks, and the active port mapping.
The optional `misex1` QPY exports can be passed as a directory to the
manuscript's two-product figure renderer.
