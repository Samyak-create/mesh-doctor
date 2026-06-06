import numpy as np
import pytest

from detect import (
    analyze_mesh,
    detect_boundary_edges,
    detect_non_manifold_edges,
    detect_degenerate_triangles,
    detect_duplicate_vertices,
    detect_inconsistent_face_normals,
)


class MockMesh:
    def __init__(self, vertices, faces):
        self.vertices = np.asarray(vertices, dtype=np.float64)
        self.faces = np.asarray(faces, dtype=np.int64)


def test_boundary_edges():
    # 1. Single triangle: all 3 edges should be boundary
    vertices = [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]
    faces = [[0, 1, 2]]
    mesh = MockMesh(vertices, faces)
    report = analyze_mesh(mesh)
    
    assert len(report.boundary_edges) == 3
    assert len(report.non_manifold_edges) == 0
    
    boundary_sorted = sorted([record.vertices for record in report.boundary_edges])
    assert boundary_sorted == [(0, 1), (0, 2), (1, 2)]

    # 2. Two triangles sharing a manifold edge (0, 2)
    # Should have 4 boundary edges and 0 non-manifold edges
    vertices_quad = [
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [1.0, 1.0, 0.0],
        [0.0, 1.0, 0.0]
    ]
    faces_quad = [[0, 1, 2], [0, 2, 3]]
    mesh_quad = MockMesh(vertices_quad, faces_quad)
    report_quad = analyze_mesh(mesh_quad)
    
    assert len(report_quad.boundary_edges) == 4
    assert len(report_quad.non_manifold_edges) == 0
    
    boundary_quad_sorted = sorted([record.vertices for record in report_quad.boundary_edges])
    assert boundary_quad_sorted == [(0, 1), (0, 3), (1, 2), (2, 3)]


def test_non_manifold_edges():
    # Three triangles sharing a single edge (0, 1)
    vertices = [
        [0.0, 0.0, 0.0],
        [0.0, 0.0, 1.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [-1.0, 0.0, 0.0]
    ]
    faces = [[0, 1, 2], [0, 1, 3], [0, 1, 4]]
    mesh = MockMesh(vertices, faces)
    report = analyze_mesh(mesh)
    
    assert len(report.non_manifold_edges) == 1
    assert report.non_manifold_edges[0].vertices == (0, 1)


def test_degenerate_triangles():
    # 1. Triangle with repeated indices (0, 0, 1)
    # 2. Triangle with collinear vertices (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (2.0, 0.0, 0.0)
    # 3. Valid triangle
    vertices = [
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [2.0, 0.0, 0.0],
        [0.0, 1.0, 0.0]
    ]
    faces = [
        [0, 0, 1],  # repeated vertex index
        [0, 1, 2],  # collinear (area = 0.0)
        [0, 1, 3]   # valid (area = 0.5)
    ]
    mesh = MockMesh(vertices, faces)
    report = analyze_mesh(mesh, tolerance=1e-9)
    
    assert len(report.degenerate_triangles) == 2
    
    reasons = {dt.face_index: dt.reason for dt in report.degenerate_triangles}
    assert 0 in reasons
    assert 1 in reasons
    assert reasons[0] == "repeated vertex index"
    assert reasons[1] == "area below tolerance"


def test_duplicate_vertices():
    # Vertices 0 and 1 are duplicate within tolerance
    vertices = [
        [0.0, 0.0, 0.0],
        [0.0, 0.0, 1e-10],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0]
    ]
    faces = [[0, 2, 3]]
    mesh = MockMesh(vertices, faces)
    report = analyze_mesh(mesh, tolerance=1e-9)
    
    assert len(report.duplicate_vertex_clusters) == 1
    cluster = report.duplicate_vertex_clusters[0]
    assert cluster.representative == 0
    assert sorted(cluster.members) == [0, 1]


def test_inconsistent_normals():
    # Two triangles sharing edge (0, 1).
    # Triangle A: (0, 1, 2) -> directed edge 0->1
    # Triangle B: (0, 1, 3) -> directed edge 0->1
    # Since both share (0, 1) in the same direction, they are inconsistent.
    vertices = [
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, -1.0, 0.0]
    ]
    faces = [[0, 1, 2], [0, 1, 3]]
    mesh = MockMesh(vertices, faces)
    report = analyze_mesh(mesh)
    
    assert len(report.inconsistent_normal_pairs) == 1
    pair = report.inconsistent_normal_pairs[0]
    assert set([pair.face_a, pair.face_b]) == {0, 1}
    assert pair.shared_edge == (0, 1)
