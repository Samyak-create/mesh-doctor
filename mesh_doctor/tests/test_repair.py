import numpy as np
import pytest

from repair import (
    repair_mesh,
    merge_duplicate_vertices,
    remove_degenerate_faces,
    fix_face_winding,
)


class MockMesh:
    def __init__(self, vertices, faces):
        self.vertices = np.asarray(vertices, dtype=np.float64)
        self.faces = np.asarray(faces, dtype=np.int64)


def test_repair_duplicate_vertices():
    # 4 vertices where 0 and 1 are identical.
    # Face referencing vertex 1 should be updated to refer to vertex 0.
    # Unused vertex 1 should be removed, and vertex indices remapped.
    vertices = [
        [0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0],  # duplicate of 0
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0]
    ]
    faces = [[1, 2, 3]]
    mesh = MockMesh(vertices, faces)
    
    new_verts, new_faces, report = repair_mesh(mesh, tolerance=1e-9)
    
    # Vertices before: 4, after: 3. One duplicate vertex merged.
    assert report.vertices_before == 4
    assert report.vertices_after == 3
    assert report.duplicate_vertices_merged == 1
    
    # Old vertices [0, 2, 3] are kept and re-indexed to [0, 1, 2].
    # Face [1, 2, 3] -> [0, 2, 3] -> [0, 1, 2].
    assert new_faces.tolist() == [[0, 1, 2]]
    assert new_verts.tolist() == [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]


def test_repair_degenerate_faces():
    # Face 0 is degenerate, Face 1 is valid.
    vertices = [
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [2.0, 0.0, 0.0]
    ]
    faces = [
        [0, 0, 1],  # degenerate
        [0, 1, 2]   # valid
    ]
    mesh = MockMesh(vertices, faces)
    
    new_verts, new_faces, report = repair_mesh(mesh, tolerance=1e-9)
    
    assert report.faces_before == 2
    assert report.faces_after == 1
    assert report.degenerate_faces_removed == 1
    # Face index 0 was removed. Valid face remains.
    # Unused vertex 3 is also removed from vertex array.
    assert report.vertices_after == 3


def test_repair_winding_consistent():
    # Inconsistent normals sharing edge (0, 1)
    # Face 0: (0, 1, 2)
    # Face 1: (0, 1, 3)
    vertices = [
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, -1.0, 0.0]
    ]
    faces = [[0, 1, 2], [0, 1, 3]]
    mesh = MockMesh(vertices, faces)
    
    new_verts, new_faces, report = repair_mesh(mesh)
    
    assert report.flipped_faces_count == 1
    # Face 0: (0, 1, 2)
    # Face 1 should have been flipped to (0, 3, 1)
    assert new_faces[0].tolist() == [0, 1, 2]
    assert new_faces[1].tolist() == [0, 3, 1]


def test_repair_winding_outward_closed():
    # Tetrahedron: (0,0,0), (1,0,0), (0,1,0), (0,0,1)
    vertices = [
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0]
    ]
    # Wound inward:
    faces_inward = [
        [0, 1, 2],
        [0, 3, 1],
        [0, 2, 3],
        [1, 3, 2]
    ]
    
    mesh = MockMesh(vertices, faces_inward)
    new_verts, new_faces, report = repair_mesh(mesh)
    
    # Calculate the volume of the repaired mesh, should be positive
    a = new_verts[new_faces[:, 0]]
    b = new_verts[new_faces[:, 1]]
    c = new_verts[new_faces[:, 2]]
    vol = np.sum(np.sum(a * np.cross(b, c), axis=1)) / 6.0
    assert vol > 0.0
