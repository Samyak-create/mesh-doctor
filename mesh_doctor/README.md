# Mesh Doctor

Mesh Doctor is an internship-quality, fully featured Python-based command-line pipeline utility designed to load, inspect, repair, simplify, report, and visualize triangular 3D CAD/graphics meshes (OBJ, STL, PLY).

It provides a modular, dependency-injected design combining:
- Fast loading of major formats using `trimesh`
- Direct topological defect detection (using custom graph edge records and kd-trees)
- Strict mathematical repair functions (such as BFS flood-fill normal winding correction)
- Quadric error decimation with approximate Hausdorff distance validation
- High-end 3D visualization using Polyscope (with a beautiful Matplotlib fallback for headless CI/CD systems)
- Complete JSON & Markdown report exports with Markdown tables

---

## Features

- **Multi-Format Input**: Loads `.obj`, `.stl`, and `.ply` mesh files cleanly, converting scenes to unified face/vertex lists.
- **Topology Defect Detection**:
  - Boundary (exposed) edges
  - Non-manifold edges (shared by >2 triangles)
  - Degenerate faces (collinear points or repeated indices)
  - Duplicate near-coincident vertices (via `scipy.spatial.cKDTree` pair querying)
  - Inconsistent normal winding orientations (via edge adjacency checks)
- **Topological & Geometric Repairs**:
  - Redirection of duplicate vertices to single representative indices and topological re-indexing.
  - Full removal of degenerate faces and orphaned vertices.
  - Manual BFS flood-fill normal alignment over manifold edges, plus automatic volume checks to orient closed watertight shells outward.
- **Quadric Error Decimation**: Retains 75%, 50%, and 25% levels, reporting exact actual face count changes.
- **Hausdorff Distance Metrics**: Measures geometric error introduced during simplification using bidirectional nearest-neighbor distance computations via `cKDTree`.
- **Hybrid Rendering**: Runs in primary Polyscope rendering (3D viewer) or falls back to headless Matplotlib 3D views generating `before.png` (with defect highlights) and `after.png` automatically.
- **Quality Reporting**: Generates detailed `quality_report.json` and tabular `quality_report.md`.

---

## Project Structure

```text
mesh_doctor/
├── loader.py         # Mesh importing, format validation, triangulation
├── detect.py         # Defect inspection algorithms (edge maps, kd-trees)
├── repair.py         # Mesh healing algorithms (merging, deletion, BFS normal alignment)
├── simplify.py       # Quadric decimation and cKDTree Hausdorff calculations
├── report.py         # JSON and Markdown tabular report generation
├── visualize.py      # Polyscope 3D viewer & Matplotlib fallback renderer
├── cli.py            # Main command-line application runner
└── tests/            # Test suite
    ├── test_detect.py
    ├── test_repair.py
    └── test_simplify.py
```

---

## Installation

Ensure you have Python 3.9+ installed. Install the dependencies using `pip`:

```powershell
pip install numpy scipy trimesh fast-simplification polyscope matplotlib pytest
```

---

## Usage

### Quick Start Example
To run the analysis and repair pipeline on the provided sample cube mesh:

```powershell
# Run the pipeline and save outputs to the 'output_test' directory
python cli.py sample_meshes/cube.stl output_test/
```

### General Command
Run the pipeline on any mesh file by specifying the input path and the target output directory:

```powershell
python cli.py <path_to_input_mesh> <path_to_output_directory>
```

### CLI Options

| Option | Type | Description |
| :--- | :--- | :--- |
| `input_mesh` | Positional | Path to input OBJ, STL, or PLY file. |
| `output_dir` | Positional | Directory where outputs (repaired/simplified meshes, reports, images) are saved. |
| `--tolerance` | Float | Geometric tolerance for duplicate vertices and degenerates (default: `1e-9`). |
| `--headless` | Flag | Run without showing interactive GUI windows (saves screenshots directly; default: `True`). |
| `--interactive` | Flag | Open interactive GUI windows for visualization (Polyscope/Matplotlib). |
| `--force-matplotlib` | Flag | Skip Polyscope and force rendering with Matplotlib. |

---

## Algorithms and Theory

### Defect Detection Theory
- **Boundary Edges**: Topological edges referenced by exactly 1 face. Represent cracks or boundaries.
- **Non-Manifold Edges**: Edges referenced by more than 2 faces, indicating invalid topological self-intersection where the local surface neighborhood cannot be flattened.
- **Duplicate Vertices**: Distinct vertex indices located closer than the geometric tolerance threshold, causing topological cracks. These are grouped into equivalence classes using a Disjoint-Set Union (DSU / Union-Find) structure.
- **Inconsistent Normals**: Shared manifold edges where both incident faces use the edge in the same direction, violating consistent counter-clockwise orientation.

### Repair Strategy
1. **Vertex Merging**: Collapses all duplicate vertices in a cluster into the representative index.
2. **Face Filtering**: Deletes degenerate triangles and updates indices.
3. **Vertex Cleaning**: Removes unused (orphaned) vertices and maps face references to keep arrays compact.
4. **BFS Normal Winding**: Traverses the face-edge adjacency graph component-by-component. For each unvisited neighbor across a manifold edge, checks winding. If the directed edges align instead of opposing, flips the neighbor's face vertex indices. Finally, if the component is watertight and has negative signed volume, it reverses all normals to point outward.

### Simplification Strategy
Simplifies the repaired mesh to target levels using quadric decimation, which iteratively collapses edges to minimize quadric error metrics. The deviation is validated using a bidirectional approximate Hausdorff distance:
$$H(A, B) = \max \left( \max_{a \in A} \min_{b \in B} \|a - b\|, \max_{b \in B} \min_{a \in A} \|b - a\| \right)$$
which is computed efficiently by building `cKDTree`s on 10,000 points sampled on both surfaces.

---

## Finding the Output Files

Every execution of the pipeline creates a timestamped subdirectory under your specified output directory (`output_dir`). The subdirectory is named in the format `run_YYYYMMDD_HHMMSS`.

For example, if you run `python cli.py sample_meshes/cube.stl output_test/`, the command will print the final path to the generated files, such as:
`output_test/run_20260605_221006/`

Inside that run-specific directory, you will find:

- **Mesh Files**:
  - `repaired_mesh.obj`: The topological and geometric repaired/cleaned-up mesh.
  - `simplified_75.obj`, `simplified_50.obj`, `simplified_25.obj`: Simplified versions representing 75%, 50%, and 25% of the original density.
- **Visualizations**:
  - `before.png`: Screenshot of the original mesh highlight-colored by defect types (e.g. boundary edges in yellow, non-manifold edges in red, degenerate faces in magenta).
  - `after.png`: Screenshot of the successfully repaired mesh.
- **Reports**:
  - `quality_report.json`: Detailed numerical and performance statistics.
  - `quality_report.md`: A human-readable Markdown summary report with tables.

---

## Future Improvements

1. **Feature Preservation**: Implement normal-based quadric weights to preserve sharp features during simplification.
2. **Hole Filling**: Automatically generate triangulation patches over open boundary loops.
3. **Multi-Component Alignment**: Implement ray-casting or distance fields to orient open surface components consistently.
