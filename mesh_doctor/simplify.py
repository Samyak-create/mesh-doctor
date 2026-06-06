"""Mesh simplification using quadric decimation."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from numpy.typing import NDArray
import trimesh
from scipy.spatial import cKDTree

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]


@dataclass(frozen=True, slots=True)
class SimplificationLevelReport:
    """Report for a single simplification level."""

    target_percentage: float
    target_triangle_count: int
    actual_triangle_count: int
    hausdorff_distance: float
    is_watertight: bool


@dataclass(frozen=True, slots=True)
class SimplificationReport:
    """Report summarising the full simplification run."""

    original_vertex_count: int
    original_triangle_count: int
    levels: tuple[SimplificationLevelReport, ...]


def calculate_hausdorff_distance(
    mesh_a: trimesh.Trimesh,
    mesh_b: trimesh.Trimesh,
    num_samples: int = 10000,
) -> float:
    """Return the approximate bidirectional Hausdorff distance between two meshes.

    Samples points from both surfaces and uses cKDTree nearest-neighbour
    queries in both directions, taking the maximum of the two directed distances.
    Falls back to raw vertices if surface sampling fails.
    """
    try:
        samples_a, _ = trimesh.sample.sample_surface(mesh_a, num_samples)
    except Exception:
        samples_a = np.asarray(mesh_a.vertices, dtype=np.float64)

    try:
        samples_b, _ = trimesh.sample.sample_surface(mesh_b, num_samples)
    except Exception:
        samples_b = np.asarray(mesh_b.vertices, dtype=np.float64)

    if len(samples_a) == 0 or len(samples_b) == 0:
        return 0.0

    tree_a = cKDTree(samples_a)
    tree_b = cKDTree(samples_b)

    dists_a_to_b, _ = tree_b.query(samples_a, k=1)
    dists_b_to_a, _ = tree_a.query(samples_b, k=1)

    return max(float(np.max(dists_a_to_b)), float(np.max(dists_b_to_a)))


def simplify_mesh(
    vertices: FloatArray,
    faces: IntArray,
    percentages: tuple[float, ...] = (0.75, 0.50, 0.25),
    num_samples: int = 10000,
) -> tuple[dict[float, tuple[FloatArray, IntArray]], SimplificationReport]:
    """Simplify a mesh to target face-count fractions using quadric decimation.

    Args:
        vertices: Vertex array of shape (V, 3).
        faces: Face array of shape (F, 3).
        percentages: Fractions of the original triangle count to retain.
        num_samples: Surface samples used for Hausdorff distance estimation.

    Returns:
        simplified_meshes: Dict mapping each percentage to (vertices, faces).
        report: SimplificationReport with per-level statistics.
    """
    original_mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    original_vertex_count = len(vertices)
    original_triangle_count = len(faces)

    simplified_meshes: dict[float, tuple[FloatArray, IntArray]] = {}
    level_reports: list[SimplificationLevelReport] = []

    for pct in percentages:
        target_tri_count = int(round(original_triangle_count * pct))

        # trimesh's simplify_quadric_decimation treats `percent` as the fraction
        # to REMOVE, so we pass (1 - pct) to retain `pct` of the faces.
        try:
            simplified = original_mesh.simplify_quadric_decimation(percent=1.0 - pct)
        except Exception as exc:
            raise RuntimeError(
                f"Simplification to {pct * 100}% failed: {exc}"
            ) from exc

        simp_vertices = np.asarray(simplified.vertices, dtype=np.float64)
        simp_faces = np.asarray(simplified.faces, dtype=np.int64)

        simplified_meshes[pct] = (simp_vertices, simp_faces)

        h_dist = calculate_hausdorff_distance(
            original_mesh, simplified, num_samples=num_samples
        )

        level_reports.append(
            SimplificationLevelReport(
                target_percentage=pct,
                target_triangle_count=target_tri_count,
                actual_triangle_count=len(simp_faces),
                hausdorff_distance=h_dist,
                is_watertight=bool(simplified.is_watertight),
            )
        )

    report = SimplificationReport(
        original_vertex_count=original_vertex_count,
        original_triangle_count=original_triangle_count,
        levels=tuple(level_reports),
    )

    return simplified_meshes, report
