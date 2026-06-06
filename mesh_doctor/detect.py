"""Mesh defect detection.

Treats a mesh as two arrays — vertices (V, 3) and faces (F, 3) — and
runs structural checks without delegating to Trimesh defect helpers.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray
from scipy.spatial import cKDTree


FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]


class TriangleMeshLike(Protocol):
    """Minimal mesh interface consumed by this module."""

    vertices: FloatArray
    faces: IntArray


@dataclass(frozen=True, slots=True)
class EdgeUse:
    """A directed edge as used by one face.

    For face (a, b, c), the directed uses are a->b, b->c, and c->a.
    Direction is what lets us detect inconsistent winding.
    """

    face_index: int
    directed_edge: tuple[int, int]


@dataclass(frozen=True, slots=True)
class EdgeRecord:
    """An undirected edge and every face that references it."""

    vertices: tuple[int, int]
    uses: tuple[EdgeUse, ...]

    @property
    def face_indices(self) -> tuple[int, ...]:
        return tuple(use.face_index for use in self.uses)


@dataclass(frozen=True, slots=True)
class DegenerateTriangle:
    """Triangle with zero or near-zero area."""

    face_index: int
    area: float
    reason: str


@dataclass(frozen=True, slots=True)
class DuplicateVertexCluster:
    """Vertices within the configured duplicate tolerance."""

    representative: int
    members: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class InconsistentNormalPair:
    """Adjacent faces whose shared edge has incompatible winding."""

    face_a: int
    face_b: int
    shared_edge: tuple[int, int]
    directed_edge_a: tuple[int, int]
    directed_edge_b: tuple[int, int]


@dataclass(frozen=True, slots=True)
class DefectReport:
    """Complete defect report for a triangular mesh."""

    vertex_count: int
    triangle_count: int
    edge_count: int
    boundary_edges: tuple[EdgeRecord, ...]
    non_manifold_edges: tuple[EdgeRecord, ...]
    degenerate_triangles: tuple[DegenerateTriangle, ...]
    duplicate_vertex_clusters: tuple[DuplicateVertexCluster, ...]
    inconsistent_normal_pairs: tuple[InconsistentNormalPair, ...]

    @property
    def has_defects(self) -> bool:
        return any(
            (
                self.boundary_edges,
                self.non_manifold_edges,
                self.degenerate_triangles,
                self.duplicate_vertex_clusters,
                self.inconsistent_normal_pairs,
            )
        )


def analyze_mesh(mesh: TriangleMeshLike, *, tolerance: float = 1.0e-9) -> DefectReport:
    """Run all defect detectors and return a DefectReport.

    Topology checks run on a vertex-merged representation so that STL files,
    which store one independent vertex triple per face, produce correct edge
    adjacency instead of inflated boundary-edge counts.
    """

    vertices = _as_vertices(mesh.vertices)
    faces = _as_faces(mesh.faces)
    _validate_face_indices(vertices, faces)

    # Build the edge map on topology-merged faces so that duplicate raw STL
    # vertices do not inflate boundary-edge counts or hide winding issues.
    merged_faces = _merge_faces_for_topology(vertices, faces, tolerance)
    edge_records = build_edge_map(merged_faces)

    return DefectReport(
        vertex_count=int(len(vertices)),
        triangle_count=int(len(faces)),
        edge_count=int(len(edge_records)),
        boundary_edges=detect_boundary_edges(edge_records),
        non_manifold_edges=detect_non_manifold_edges(edge_records),
        degenerate_triangles=detect_degenerate_triangles(vertices, faces, tolerance=tolerance),
        duplicate_vertex_clusters=detect_duplicate_vertices(vertices, tolerance=tolerance),
        inconsistent_normal_pairs=detect_inconsistent_face_normals(edge_records),
    )


def build_edge_map(faces: IntArray) -> tuple[EdgeRecord, ...]:
    """Build an edge incidence map from a face array.

    Each triangle contributes three directed edges. Sorting the endpoints
    of each edge gives the undirected key used to group both uses together.
    """

    faces = _as_faces(faces)
    edge_uses: dict[tuple[int, int], list[EdgeUse]] = defaultdict(list)

    for face_index, (a, b, c) in enumerate(faces):
        for start, end in ((a, b), (b, c), (c, a)):
            start_i = int(start)
            end_i = int(end)
            undirected = tuple(sorted((start_i, end_i)))
            edge_uses[undirected].append(
                EdgeUse(face_index=int(face_index), directed_edge=(start_i, end_i))
            )

    records = [
        EdgeRecord(vertices=edge, uses=tuple(uses))
        for edge, uses in edge_uses.items()
    ]
    records.sort(key=lambda record: record.vertices)
    return tuple(records)


def detect_non_manifold_edges(edge_records: tuple[EdgeRecord, ...]) -> tuple[EdgeRecord, ...]:
    """Return edges shared by more than two faces."""
    return tuple(record for record in edge_records if len(record.uses) > 2)


def detect_boundary_edges(edge_records: tuple[EdgeRecord, ...]) -> tuple[EdgeRecord, ...]:
    """Return edges referenced by exactly one face (open boundary)."""
    return tuple(record for record in edge_records if len(record.uses) == 1)


def detect_degenerate_triangles(
    vertices: FloatArray,
    faces: IntArray,
    *,
    tolerance: float = 1.0e-12,
) -> tuple[DegenerateTriangle, ...]:
    """Detect triangles with repeated indices or near-zero area.

    Area is computed as 0.5 * ||cross(b - a, c - a)||. Faces with repeated
    indices are flagged before the area test.
    """

    vertices = _as_vertices(vertices)
    faces = _as_faces(faces)
    triangles = vertices[faces]
    cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    areas = 0.5 * np.linalg.norm(cross, axis=1)

    repeated = (
        (faces[:, 0] == faces[:, 1])
        | (faces[:, 1] == faces[:, 2])
        | (faces[:, 2] == faces[:, 0])
    )

    defects: list[DegenerateTriangle] = []
    for face_index, area in enumerate(areas):
        if repeated[face_index]:
            reason = "repeated vertex index"
        elif area <= tolerance:
            reason = "area below tolerance"
        else:
            continue
        defects.append(
            DegenerateTriangle(
                face_index=int(face_index),
                area=float(area),
                reason=reason,
            )
        )

    return tuple(defects)


def detect_duplicate_vertices(
    vertices: FloatArray,
    *,
    tolerance: float = 1.0e-9,
) -> tuple[DuplicateVertexCluster, ...]:
    """Detect clusters of vertices within ``tolerance`` of each other.

    Uses cKDTree.query_pairs to find close vertex pairs, then unions them
    into connected clusters via a Disjoint-Set Union structure.
    """

    vertices = _as_vertices(vertices)
    if len(vertices) == 0:
        return ()
    if tolerance < 0:
        raise ValueError("tolerance must be non-negative.")

    tree = cKDTree(vertices)
    close_pairs = tree.query_pairs(r=tolerance)
    if not close_pairs:
        return ()

    parent = list(range(len(vertices)))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(a: int, b: int) -> None:
        root_a = find(a)
        root_b = find(b)
        if root_a != root_b:
            parent[max(root_a, root_b)] = min(root_a, root_b)

    for a, b in close_pairs:
        union(int(a), int(b))

    groups: dict[int, list[int]] = defaultdict(list)
    for index in range(len(vertices)):
        groups[find(index)].append(index)

    clusters = [
        DuplicateVertexCluster(representative=members[0], members=tuple(members))
        for members in groups.values()
        if len(members) > 1
    ]
    clusters.sort(key=lambda cluster: cluster.representative)
    return tuple(clusters)


def detect_inconsistent_face_normals(
    edge_records: tuple[EdgeRecord, ...],
) -> tuple[InconsistentNormalPair, ...]:
    """Detect winding disagreements across adjacent manifold faces.

    Two consistently wound triangles traverse their shared edge in opposite
    directions. If both use the same direction (e.g., both u->v), one face
    is flipped relative to the other.
    """

    inconsistent: list[InconsistentNormalPair] = []

    for record in edge_records:
        if len(record.uses) != 2:
            continue

        use_a, use_b = record.uses
        if use_a.directed_edge == use_b.directed_edge:
            inconsistent.append(
                InconsistentNormalPair(
                    face_a=use_a.face_index,
                    face_b=use_b.face_index,
                    shared_edge=record.vertices,
                    directed_edge_a=use_a.directed_edge,
                    directed_edge_b=use_b.directed_edge,
                )
            )

    return tuple(inconsistent)


def _as_vertices(vertices: FloatArray) -> FloatArray:
    array = np.asarray(vertices, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 3:
        raise ValueError(f"vertices must have shape (V, 3), got {array.shape}.")
    if not np.all(np.isfinite(array)):
        raise ValueError("vertices contain NaN or infinite coordinates.")
    return array


def _as_faces(faces: IntArray) -> IntArray:
    array = np.asarray(faces, dtype=np.int64)
    if array.ndim != 2 or array.shape[1] != 3:
        raise ValueError(f"faces must have shape (F, 3), got {array.shape}.")
    if len(array) and array.min(initial=0) < 0:
        raise ValueError("faces contain negative vertex indices.")
    return array


def _validate_face_indices(vertices: FloatArray, faces: IntArray) -> None:
    """Ensure every face index references an existing vertex."""

    if len(faces) and faces.max(initial=0) >= len(vertices):
        raise ValueError("faces contain vertex indices outside the vertex array.")


def _merge_faces_for_topology(
    vertices: FloatArray,
    faces: IntArray,
    tolerance: float,
) -> IntArray:
    """Return a face array where near-coincident vertices are collapsed to one index.

    STL files store one independent vertex triple per face, so every vertex
    is unique even when two faces share the same geometric point. Without
    this merge step, every edge in an STL mesh appears as a boundary edge.
    The merged array is used for topology checks only; geometry checks still
    use the original arrays.
    """

    if len(vertices) == 0 or len(faces) == 0:
        return faces

    tree = cKDTree(vertices)
    close_pairs = tree.query_pairs(r=tolerance)

    parent = list(range(len(vertices)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in close_pairs:
        ra, rb = find(int(a)), find(int(b))
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    # Remap to a contiguous index range over the representative vertices.
    canonical = np.array([find(i) for i in range(len(vertices))], dtype=np.int64)
    unique_reps = np.unique(canonical)
    reindex = np.zeros(len(vertices), dtype=np.int64)
    reindex[unique_reps] = np.arange(len(unique_reps))

    return reindex[canonical[faces]]
