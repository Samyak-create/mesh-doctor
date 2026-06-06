import numpy as np
import pytest
import trimesh

from simplify import simplify_mesh, calculate_hausdorff_distance


def test_simplify_decimation():
    # Programmatically create a sphere-like mesh (icosphere) using trimesh
    # An icosphere has clean manifold geometry suitable for decimation
    mesh = trimesh.creation.icosphere(subdivisions=2)
    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int64)

    original_face_count = len(faces)
    assert original_face_count > 20

    # Simplify to 75%, 50%, 25% levels
    simplified_meshes, report = simplify_mesh(
        vertices,
        faces,
        percentages=(0.75, 0.50, 0.25),
        num_samples=1000
    )

    assert report.original_vertex_count == len(vertices)
    assert report.original_triangle_count == original_face_count
    assert len(report.levels) == 3

    # Check 75% level
    lvl_75 = report.levels[0]
    assert lvl_75.target_percentage == 0.75
    assert lvl_75.target_triangle_count == int(round(original_face_count * 0.75))
    assert lvl_75.actual_triangle_count <= original_face_count
    assert lvl_75.hausdorff_distance >= 0.0

    # Check that levels are decreasing in face count
    last_count = original_face_count
    for lvl in report.levels:
        assert lvl.actual_triangle_count <= last_count
        assert lvl.hausdorff_distance >= 0.0
        last_count = lvl.actual_triangle_count


def test_hausdorff_distance_identical():
    # Because of random surface sampling, the approximate Hausdorff distance
    # between a mesh and itself is not exactly 0.0, but it is bounded by the sampling density.
    mesh = trimesh.creation.box()
    h_dist = calculate_hausdorff_distance(mesh, mesh, num_samples=500)
    assert h_dist < 0.25
