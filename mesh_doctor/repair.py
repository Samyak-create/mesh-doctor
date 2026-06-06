"""Mesh defect repair algorithms.

Implements three repair passes in order:
1. Merge duplicate vertices within a geometric tolerance.
2. Remove degenerate faces (zero area or repeated indices).
3. Fix inconsistent face winding using BFS flood-fill.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from detect import (
    DegenerateTriangle,
    DuplicateVertexCluster,
    EdgeRecord,
    TriangleMeshLike,
    build_edge_map,
    detect_degenerate_triangles,
    detect_duplicate_vertices,
)

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]


@dataclass(frozen=True, slots=True)
class RepairReport:
    """Summary of actions taken during mesh repair."""

    vertices_before: int
    vertices_after: int
    faces_before: int
    faces_after: int
    duplicate_vertices_merged: int
    degenerate_faces_removed: int
    flipped_faces_count: int


def merge_duplicate_vertices(
    vertices: FloatArray,
    faces: IntArray,
    duplicate_clusters: tuple[DuplicateVertexCluster, ...],
) -> tuple[FloatArray, IntArray, int]:
    """Merge duplicate vertices and remap face indices.

    Returns updated vertices, updated faces, and the number of vertices removed.
    """
    if len(vertices) == 0:
        return vertices.copy(), faces.copy(), 0

    vertex_map = np.arange(len(vertices), dtype=np.int64)
    for cluster in duplicate_clusters:
        rep = cluster.representative
        for member in cluster.members:
            vertex_map[member] = rep

    unique_targets = np.unique(vertex_map)
    new_vertices = vertices[unique_targets]

    reindex_map = np.zeros(len(vertices), dtype=np.int64)
    reindex_map[unique_targets] = np.arange(len(unique_targets))

    new_faces = reindex_map[vertex_map[faces]]

    merged_count = len(vertices) - len(new_vertices)
    return new_vertices, new_faces, merged_count


def remove_degenerate_faces(
    vertices: FloatArray,
    faces: IntArray,
    degenerate_triangles: tuple[DegenerateTriangle, ...],
) -> tuple[FloatArray, IntArray, int]:
    """Remove degenerate faces and return the updated arrays.

    Returns the original vertex array (unused vertices cleaned up by
    remove_unused_vertices), filtered faces, and the number removed.
    """
    if len(faces) == 0 or len(degenerate_triangles) == 0:
        return vertices.copy(), faces.copy(), 0

    degenerate_indices = {dt.face_index for dt in degenerate_triangles}

    keep_mask = np.ones(len(faces), dtype=bool)
    for idx in degenerate_indices:
        if 0 <= idx < len(faces):
            keep_mask[idx] = False

    new_faces = faces[keep_mask]
    removed_count = len(faces) - len(new_faces)

    return vertices.copy(), new_faces, removed_count


def remove_unused_vertices(
    vertices: FloatArray,
    faces: IntArray,
) -> tuple[FloatArray, IntArray, int]:
    """Remove vertices not referenced by any face and re-index faces."""
    if len(faces) == 0:
        removed_count = len(vertices)
        return np.empty((0, 3), dtype=np.float64), faces.copy(), removed_count

    used_vertices = np.unique(faces)
    new_vertices = vertices[used_vertices]

    reindex_map = np.zeros(len(vertices), dtype=np.int64)
    reindex_map[used_vertices] = np.arange(len(used_vertices))

    new_faces = reindex_map[faces]

    removed_count = len(vertices) - len(new_vertices)
    return new_vertices, new_faces, removed_count


def fix_face_winding(
    vertices: FloatArray,
    faces: IntArray,
    edge_records: tuple[EdgeRecord, ...],
) -> tuple[IntArray, int]:
    """Fix face winding to be consistent using BFS flood-fill.

    Traverses connected components via manifold edges. When a neighbour's
    directed edge along the shared edge matches the current face (instead of
    opposing it), the neighbour's last two indices are swapped to reverse its
    winding. After propagation, any closed component with negative signed
    volume is fully flipped so normals point outward.
    """
    faces_original = faces
    faces = faces_original.copy()
    F = len(faces)
    if F == 0:
        return faces, 0

    # Adjacency over manifold edges only (exactly 2 face uses).
    adj = defaultdict(list)
    for record in edge_records:
        if len(record.uses) == 2:
            use_a, use_b = record.uses
            adj[use_a.face_index].append((use_b.face_index, record.vertices))
            adj[use_b.face_index].append((use_a.face_index, record.vertices))

    visited = np.zeros(F, dtype=bool)
    components: list[list[int]] = []

    for seed in range(F):
        if visited[seed]:
            continue

        component = []
        queue = [seed]
        visited[seed] = True

        head = 0
        while head < len(queue):
            curr = queue[head]
            head += 1
            component.append(curr)

            for nbr, shared_edge in adj[curr]:
                if not visited[nbr]:
                    u, v = shared_edge
                    dir_curr = _get_directed_edge(faces[curr], u, v)
                    dir_nbr = _get_directed_edge(faces[nbr], u, v)

                    if dir_curr == dir_nbr:
                        faces[nbr] = faces[nbr][[0, 2, 1]]

                    visited[nbr] = True
                    queue.append(nbr)

        components.append(component)

    face_to_edges = defaultdict(list)
    for record in edge_records:
        for use in record.uses:
            face_to_edges[use.face_index].append(record)

    for component in components:
        is_closed = True
        for f in component:
            for record in face_to_edges[f]:
                if len(record.uses) != 2:
                    is_closed = False
                    break
            if not is_closed:
                break

        if is_closed:
            vol = _calculate_component_volume(vertices, faces, component)
            if vol < 0:
                for f in component:
                    faces[f] = faces[f][[0, 2, 1]]

    flipped_count = int(np.sum(faces[:, 1] != faces_original[:, 1]))
    return faces, flipped_count


def _get_directed_edge(face: IntArray, u: int, v: int) -> tuple[int, int]:
    """Return the directed edge of a face that matches undirected vertices u and v."""
    a, b, c = face[0], face[1], face[2]
    if (a == u and b == v) or (a == v and b == u):
        return (int(a), int(b))
    if (b == u and c == v) or (b == v and c == u):
        return (int(b), int(c))
    if (c == u and a == v) or (c == v and a == u):
        return (int(c), int(a))
    raise ValueError(f"Edge ({u}, {v}) is not present in face {face}")


def _calculate_component_volume(
    vertices: FloatArray, faces: IntArray, component_faces: list[int]
) -> float:
    """Return the signed volume of a mesh component using the divergence theorem."""
    comp_faces_tri = faces[component_faces]
    a = vertices[comp_faces_tri[:, 0]]
    b = vertices[comp_faces_tri[:, 1]]
    c = vertices[comp_faces_tri[:, 2]]
    return float(np.sum(np.sum(a * np.cross(b, c), axis=1)) / 6.0)


def repair_mesh(
    mesh: TriangleMeshLike,
    *,
    tolerance: float = 1.0e-9,
) -> tuple[FloatArray, IntArray, RepairReport]:
    """Repair a triangle mesh and return the cleaned arrays with a RepairReport.

    Passes in order: merge duplicates → remove degenerates → fix winding.
    """
    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int64)

    vertices_before = len(vertices)
    faces_before = len(faces)

    # 1. Merge duplicate vertices
    duplicate_clusters = detect_duplicate_vertices(vertices, tolerance=tolerance)
    vertices, faces, merged_count = merge_duplicate_vertices(
        vertices, faces, duplicate_clusters
    )

    # 2. Remove degenerate faces (re-detect on the merged mesh)
    degenerate_triangles = detect_degenerate_triangles(
        vertices, faces, tolerance=tolerance
    )
    vertices, faces, removed_count = remove_degenerate_faces(
        vertices, faces, degenerate_triangles
    )

    vertices, faces, _ = remove_unused_vertices(vertices, faces)

    # 3. Fix face winding
    edge_records = build_edge_map(faces)
    faces, flipped_count = fix_face_winding(vertices, faces, edge_records)

    report = RepairReport(
        vertices_before=vertices_before,
        vertices_after=len(vertices),
        faces_before=faces_before,
        faces_after=len(faces),
        duplicate_vertices_merged=merged_count,
        degenerate_faces_removed=removed_count,
        flipped_faces_count=flipped_count,
    )

    return vertices, faces, report
