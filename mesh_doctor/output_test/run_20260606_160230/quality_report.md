# Mesh Doctor Quality Report

## Mesh Statistics

| Property | Value |
| :--- | :--- |
| Vertex Count | 36 |
| Triangle Count | 12 |
| Bounding Box Min | [0.0000, 0.0000, 0.0000] |
| Bounding Box Max | [1.0000, 1.0000, 1.0000] |
| Surface Area | 6 |
| Volume | N/A |
| Is Watertight | False |

## Defect Statistics (Before Repair)

| Defect Type | Count |
| :--- | :--- |
| Boundary Edges | 0 |
| Non-Manifold Edges | 0 |
| Degenerate Triangles | 0 |
| Duplicate Vertex Clusters | 8 |
| Inconsistent Normal Pairs | 0 |

## Repair Statistics

| Operation | Count |
| :--- | :--- |
| Duplicate Vertices Merged | 28 |
| Degenerate Faces Removed | 0 |
| Faces Flipped (Winding Fixed) | 0 |
| Vertices (Before / After) | 36 / 8 |
| Triangles (Before / After) | 12 / 12 |

## Simplification Statistics

| Retention Level | Target Triangles | Actual Triangles | Hausdorff Distance | Watertight |
| :--- | :--- | :--- | :--- | :--- |
| 75% | 9 | 8 | 0.47444 | True |
| 50% | 6 | 6 | 0.585531 | True |
| 25% | 3 | 2 | 0.690844 | True |
