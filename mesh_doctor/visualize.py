"""Mesh visualization with defect highlighting.

Uses Polyscope as primary renderer, with a Matplotlib fallback for
headless environments or when Polyscope is unavailable.

Colour key:
  - Boundary edges:     yellow/gold
  - Non-manifold edges: red
  - Degenerate faces:   magenta
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
from numpy.typing import NDArray
from detect import DefectReport

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

try:
    import polyscope as ps
    POLYSCOPE_AVAILABLE = True
except ImportError:
    POLYSCOPE_AVAILABLE = False


def visualize_mesh(
    vertices: FloatArray,
    faces: IntArray,
    report: DefectReport,
    output_path: str | Path,
    title: str = "Mesh Visualization",
    headless: bool = True,
    force_matplotlib: bool = False,
) -> None:
    """Render the mesh with defect highlights and save a screenshot."""
    success = False

    if not force_matplotlib and POLYSCOPE_AVAILABLE:
        try:
            ps.init()
            ps.remove_all_structures()
            ps.set_program_name("Mesh Doctor")

            ps.register_surface_mesh(
                "mesh", vertices, faces, color=(0.8, 0.8, 0.8), smooth_shade=False
            )

            if report.boundary_edges:
                boundary_edges_indices = np.array(
                    [list(r.vertices) for r in report.boundary_edges], dtype=np.int64
                )
                ps.register_curve_network(
                    "boundary_edges",
                    vertices,
                    boundary_edges_indices,
                    color=(1.0, 0.85, 0.0),
                    radius=0.004,
                )

            if report.non_manifold_edges:
                non_manifold_indices = np.array(
                    [list(r.vertices) for r in report.non_manifold_edges], dtype=np.int64
                )
                ps.register_curve_network(
                    "non_manifold_edges",
                    vertices,
                    non_manifold_indices,
                    color=(1.0, 0.0, 0.0),
                    radius=0.006,
                )

            if report.degenerate_triangles:
                degenerate_face_indices = [
                    dt.face_index for dt in report.degenerate_triangles
                ]
                degenerate_faces_arr = faces[degenerate_face_indices]
                ps.register_surface_mesh(
                    "degenerate_faces",
                    vertices,
                    degenerate_faces_arr,
                    color=(1.0, 0.0, 1.0),
                    smooth_shade=False,
                )

            ps.reset_camera_to_home_view()

            out_p = Path(output_path)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            ps.screenshot(str(out_p))

            if not headless:
                ps.show()

            ps.clear_user_callback()
            success = True
        except Exception as exc:
            print(f"Polyscope failed: {exc}. Falling back to Matplotlib...")
            success = False

    if not success:
        _visualize_matplotlib(vertices, faces, report, output_path, title, headless)


def _visualize_matplotlib(
    vertices: FloatArray,
    faces: IntArray,
    report: DefectReport,
    output_path: str | Path,
    title: str,
    headless: bool,
) -> None:
    """Matplotlib 3D fallback renderer."""
    import matplotlib
    if headless:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection, Line3DCollection

    fig = plt.figure(figsize=(10, 10))
    ax = fig.add_subplot(111, projection="3d")
    ax.set_title(title, fontsize=14, fontweight="bold")

    mesh_triangles = vertices[faces]
    poly3d = Poly3DCollection(
        mesh_triangles,
        facecolor="#D0D0D0",
        edgecolor="#606060",
        linewidths=0.2,
        alpha=0.75,
    )
    ax.add_collection3d(poly3d)

    legend_elements = [
        Line2D([0], [0], color="#D0D0D0", lw=6, label="Mesh Triangles")
    ]

    if report.boundary_edges:
        boundary_lines = [
            [vertices[r.vertices[0]], vertices[r.vertices[1]]]
            for r in report.boundary_edges
        ]
        ax.add_collection3d(Line3DCollection(
            boundary_lines, colors="#FFD700", linewidths=2.0,
        ))
        legend_elements.append(
            Line2D([0], [0], color="#FFD700", lw=2, label="Boundary Edges")
        )

    if report.non_manifold_edges:
        non_manifold_lines = [
            [vertices[r.vertices[0]], vertices[r.vertices[1]]]
            for r in report.non_manifold_edges
        ]
        ax.add_collection3d(Line3DCollection(
            non_manifold_lines, colors="#FF0000", linewidths=3.5,
        ))
        legend_elements.append(
            Line2D([0], [0], color="#FF0000", lw=3.5, label="Non-Manifold Edges")
        )

    if report.degenerate_triangles:
        degenerate_indices = [dt.face_index for dt in report.degenerate_triangles]
        degenerate_poly = Poly3DCollection(
            vertices[faces[degenerate_indices]],
            facecolor="#FF00FF",
            edgecolor="#FF00FF",
            linewidths=0.8,
            alpha=1.0,
        )
        ax.add_collection3d(degenerate_poly)
        legend_elements.append(
            Line2D([0], [0], color="#FF00FF", lw=6, label="Degenerate Faces")
        )

    # Uniform axis scaling to preserve aspect ratio.
    if len(vertices) > 0:
        min_b = np.min(vertices, axis=0)
        max_b = np.max(vertices, axis=0)
        center = (min_b + max_b) / 2.0
        r = max(np.max(max_b - min_b) / 2.0, 1.0)

        ax.set_xlim(center[0] - r, center[0] + r)
        ax.set_ylim(center[1] - r, center[1] + r)
        ax.set_zlim(center[2] - r, center[2] + r)

    ax.set_xlabel("X")
    ax.set_ylabel("Y")
    ax.set_zlabel("Z")
    ax.legend(handles=legend_elements, loc="upper right")

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_p, dpi=150, bbox_inches="tight")

    if not headless:
        plt.show()
    plt.close(fig)
