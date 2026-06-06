# Mesh Doctor AI Prompts Reference

This document compiles the most effective AI prompts used during the planning, research, design, implementation, and testing of the Mesh Doctor application.

---

### 1. Mesh Loader Design
> **Prompt:**
> "Write a modular mesh loader in Python using the `trimesh` library. The loader should accept a file path (supporting OBJ, STL, PLY) and validate that the mesh contains valid vertices and triangular/quad faces. If a face is a quad, split it along a diagonal to ensure only triangles exist. Raise a custom `MeshLoadError` with clear details if the file contains non-finite coordinates, invalid dimensions, or is missing geometry. Return a frozen dataclass `MeshData` with vertices, faces, vertex count, surface area, and watertight status."

### 2. Topological Edge Adjacency Mapping
> **Prompt:**
> "Design a NumPy-friendly, highly efficient topological edge adjacency map builder in Python. Given a face array of shape `(F, 3)`, iterate through each triangle's three directed edges. Group directed edges sharing the same undirected endpoints into a dictionary. Return a collection of `EdgeRecord` dataclasses, where each record contains the sorted undirected edge vertices and a list of `EdgeUse` objects (each tracking the face index and the specific directed edge direction). Explain the time and memory complexity."

### 3. Duplicate Vertex Clustering via KDTree & DSU
> **Prompt:**
> "Write a duplicate vertex detector in Python using `scipy.spatial.cKDTree` and a Disjoint-Set Union (DSU) algorithm. Given a vertex array of shape `(V, 3)` and a geometric tolerance threshold, find all pairs of vertices within tolerance. Union close pairs using a DSU to group all close vertices into connected clusters. For each cluster, select the vertex with the lowest index as the representative and return a list of `DuplicateVertexCluster` objects."

### 4. BFS normal winding propagation
> **Prompt:**
> "Write a manual mesh normal winding correction algorithm using Breadth-First Search (BFS) in Python. The algorithm should take a vertex array, a face array, and a list of manifold edge records (shared by exactly 2 faces). Propagate consistent winding across shared manifold edges. If a neighboring face's directed edge along the shared edge matches the current face's directed edge, swap the last two indices of the neighbor face to reverse its winding. Ensure the algorithm traverses all connected components. Finally, if a component is closed and watertight and has a negative signed volume, flip all its faces so the normals point outward."

### 5. Bidirectional Hausdorff Distance via scipy cKDTree
> **Prompt:**
> "Implement a function to calculate the approximate bidirectional Hausdorff distance between two meshes using Python, `trimesh`, and `scipy.spatial.cKDTree`. First, sample 10,000 points from the surface of both meshes using `trimesh.sample.sample_surface`. Build KD-trees on both sets of sampled points. Compute the maximum of the directed nearest-neighbor distances from mesh A to B and from B to A. Guard against edge cases where mesh sampling fails by falling back to using raw vertex arrays."

### 6. Robust Visualization Fallback
> **Prompt:**
> "Write a Python script to visualize a triangular mesh and highlight specific defects (boundary edges in yellow, non-manifold edges in red, degenerate faces in magenta). Use `polyscope` as the primary renderer. However, since the code runs in headless CI/CD pipelines, write a robust try-except fallback to `matplotlib.pyplot` using `Poly3DCollection` and `Line3DCollection`. Scale the Matplotlib axis uniformly around the mesh bounding box center to prevent geometry distortion, and save a PNG screenshot."

### 7. Comprehensive Command-Line Pipeline Coordinator
> **Prompt:**
> "Implement a command-line runner `cli.py` in Python that wraps a mesh-healing pipeline: load, detect defects, visualize original (save before.png), repair, save repaired OBJ, visualize repaired (save after.png), simplify (at 75%, 50%, and 25%), save simplified OBJs, and generate JSON and Markdown reports. Use `argparse` with options for geometric tolerance thresholds, headless visualization execution, and forcing the Matplotlib fallback. Ensure robust error handling for every pipeline stage."

### 8. Deterministic Pytest Test Suite
> **Prompt:**
> "Write a deterministic unit test suite using `pytest` for a mesh inspection and repair toolkit. Generate test meshes programmatically (do not load files from disk) to isolate specific defects: boundary edges, non-manifold edges, degenerate triangles (collinear and repeated indices), duplicate vertices, and inconsistent normals. Assert that the defect detector successfully discovers each defect. Also, verify that the repair functions correct the defects, re-index vertices, and return the correct repaired properties."
