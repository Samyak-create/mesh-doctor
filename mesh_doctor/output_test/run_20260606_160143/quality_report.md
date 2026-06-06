# Mesh Doctor Quality Report

## Mesh Statistics

| Property | Value |
| :--- | :--- |
| Vertex Count | 36 |
| Triangle Count | 12 |
| Bounding Box Min | [0.0000, 0.0000, 0.0000] |
| Bounding Box Max | [1.0000, 1.0000, 1.0000] |
| Surface Area | 5.5 |
| Volume | N/A |
| Is Watertight | False |

## Defect Statistics (Before Repair)

| Defect Type | Count |
| :--- | :--- |
| Boundary Edges | 4 |
| Non-Manifold Edges | 1 |
| Degenerate Triangles | 1 |
| Duplicate Vertex Clusters | 8 |
| Inconsistent Normal Pairs | 3 |

## Repair Statistics

| Operation | Count |
| :--- | :--- |
| Duplicate Vertices Merged | 28 |
| Degenerate Faces Removed | 1 |
| Faces Flipped (Winding Fixed) | 1 |
| Vertices (Before / After) | 36 / 8 |
| Triangles (Before / After) | 12 / 11 |

## Simplification Statistics

| Retention Level | Target Triangles | Actual Triangles | Hausdorff Distance | Watertight |
| :--- | :--- | :--- | :--- | :--- |
| 75% | 8 | 8 | 0.527237 | True |
| 50% | 6 | 4 | 0.722687 | False |
| 25% | 3 | 2 | 0.747822 | True |
