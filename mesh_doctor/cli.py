"""Command Line Interface for the Mesh Doctor pipeline.

Usage:
    python cli.py input_mesh.obj output_directory/ [options]

Pipeline:
1. Load mesh (OBJ, STL, PLY).
2. Detect initial defects.
3. Visualize defects on original mesh (saves before.png).
4. Repair defects (merging vertices, removing degenerate faces, fixing winding).
5. Save repaired_mesh.obj.
6. Visualize repaired mesh (saves after.png).
7. Simplify repaired mesh at 75%, 50%, 25% levels.
8. Save simplified meshes (simplified_75.obj, simplified_50.obj, simplified_25.obj).
9. Output quality_report.json and quality_report.md.
"""

from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path
import trimesh

from loader import load_mesh, MeshLoadError
from detect import analyze_mesh
from repair import repair_mesh
from simplify import simplify_mesh
from report import generate_quality_reports
from visualize import visualize_mesh


class MeshWrapper:
    """Simple wrapper to satisfy TriangleMeshLike protocol."""

    def __init__(self, vertices, faces):
        self.vertices = vertices
        self.faces = faces


def _print_defect_summary(label: str, report) -> None:
    """Print a structured defect summary block to stdout."""
    print(f"\n  === {label} ===")
    print(f"  Boundary Edges:            {len(report.boundary_edges)}")
    print(f"  Non-Manifold Edges:        {len(report.non_manifold_edges)}")
    print(f"  Degenerate Faces:          {len(report.degenerate_triangles)}")
    print(f"  Duplicate Vertex Clusters: {len(report.duplicate_vertex_clusters)}")
    print(f"  Inconsistent Normals:      {len(report.inconsistent_normal_pairs)}")


def _print_repair_summary(report) -> None:
    """Print a structured repair summary block to stdout."""
    print("\n  Repair Summary:")
    print(f"  Merged Vertices:  {report.duplicate_vertices_merged}")
    print(f"  Removed Faces:    {report.degenerate_faces_removed}")
    print(f"  Flipped Faces:    {report.flipped_faces_count}")
    print()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Mesh Doctor: Pipeline to load, detect, repair, simplify, report, and visualize triangle meshes."
    )
    parser.add_argument(
        "input_mesh",
        type=Path,
        help="Path to the input mesh file (.obj, .stl, or .ply).",
    )
    parser.add_argument(
        "output_dir",
        type=Path,
        help="Directory where output files (repaired, simplified, reports, screenshots) will be saved.",
    )
    parser.add_argument(
        "--tolerance",
        type=float,
        default=1.0e-9,
        help="Geometric tolerance for vertex merging and degenerate area check (default: 1e-9).",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        default=True,
        help="Run visualization in headless mode without showing interactive GUI windows (default: True).",
    )
    parser.add_argument(
        "--interactive",
        action="store_false",
        dest="headless",
        help="Run visualization in interactive mode (shows GUI window).",
    )
    parser.add_argument(
        "--force-matplotlib",
        action="store_true",
        help="Force the visualization to use Matplotlib fallback even if Polyscope is available.",
    )

    args = parser.parse_args()

    # Create timestamped subdirectory inside output directory
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = Path(args.output_dir) / f"run_{timestamp}"
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        print(f"Error creating output directory '{output_dir}': {exc}", file=sys.stderr)
        return 1

    # 1. Load Mesh
    print(f"Loading mesh: {args.input_mesh}")
    try:
        mesh_data = load_mesh(args.input_mesh)
    except MeshLoadError as exc:
        print(f"Error loading mesh: {exc}", file=sys.stderr)
        return 1

    # 2. Detect initial defects
    print("Detecting defects on original mesh...")
    try:
        before_report = analyze_mesh(mesh_data, tolerance=args.tolerance)
    except Exception as exc:
        print(f"Error during defect detection: {exc}", file=sys.stderr)
        return 1

    _print_defect_summary("BEFORE REPAIR", before_report)

    # 3. Visualize defects (before.png)
    before_img_path = output_dir / "before.png"
    print(f"Generating visualization for original mesh (before) -> {before_img_path}")
    try:
        visualize_mesh(
            mesh_data.vertices,
            mesh_data.faces,
            before_report,
            before_img_path,
            title="Original Mesh (with defects highlighted)",
            headless=args.headless,
            force_matplotlib=args.force_matplotlib,
        )
    except Exception as exc:
        print(f"Warning: original mesh visualization failed: {exc}", file=sys.stderr)

    # 4. Repair mesh
    print("Repairing mesh defects...")
    try:
        repaired_vertices, repaired_faces, repair_report = repair_mesh(
            mesh_data, tolerance=args.tolerance
        )
    except Exception as exc:
        print(f"Error during mesh repair: {exc}", file=sys.stderr)
        return 1

    # 5. Save repaired mesh
    repaired_mesh_path = output_dir / "repaired_mesh.obj"
    print(f"Saving repaired mesh -> {repaired_mesh_path}")
    try:
        repaired_mesh = trimesh.Trimesh(
            vertices=repaired_vertices, faces=repaired_faces, process=False
        )
        repaired_mesh.export(str(repaired_mesh_path))
    except Exception as exc:
        print(f"Error saving repaired mesh: {exc}", file=sys.stderr)
        return 1

    # 6. Analyze repaired mesh and visualize (after.png)
    repaired_wrapper = MeshWrapper(repaired_vertices, repaired_faces)
    try:
        after_report = analyze_mesh(repaired_wrapper, tolerance=args.tolerance)
    except Exception as exc:
        print(f"Error during post-repair detection: {exc}", file=sys.stderr)
        return 1

    _print_defect_summary("AFTER REPAIR", after_report)
    _print_repair_summary(repair_report)

    after_img_path = output_dir / "after.png"
    print(f"Generating visualization for repaired mesh (after) -> {after_img_path}")
    try:
        visualize_mesh(
            repaired_vertices,
            repaired_faces,
            after_report,
            after_img_path,
            title="Repaired Mesh",
            headless=args.headless,
            force_matplotlib=args.force_matplotlib,
        )
    except Exception as exc:
        print(f"Warning: repaired mesh visualization failed: {exc}", file=sys.stderr)

    # 7 & 8. Simplify repaired mesh and save
    print("Simplifying repaired mesh...")
    try:
        simplified_meshes, simplify_report = simplify_mesh(
            repaired_vertices,
            repaired_faces,
            percentages=(0.75, 0.50, 0.25),
            num_samples=10000,
        )
    except Exception as exc:
        print(f"Error during mesh simplification: {exc}", file=sys.stderr)
        return 1

    for pct, (s_vertices, s_faces) in simplified_meshes.items():
        pct_int = int(pct * 100)
        simplified_mesh_path = output_dir / f"simplified_{pct_int}.obj"
        print(f"Saving simplified mesh ({pct_int}%) -> {simplified_mesh_path}")
        try:
            s_mesh = trimesh.Trimesh(
                vertices=s_vertices, faces=s_faces, process=False
            )
            s_mesh.export(str(simplified_mesh_path))
        except Exception as exc:
            print(f"Error saving simplified mesh ({pct_int}%): {exc}", file=sys.stderr)
            return 1

    # 9. Generate reports
    print("Generating quality reports...")
    try:
        generate_quality_reports(
            mesh_stats=mesh_data,
            defect_report=before_report,
            repair_report=repair_report,
            simplify_report=simplify_report,
            output_dir=output_dir,
        )
    except Exception as exc:
        print(f"Error generating quality reports: {exc}", file=sys.stderr)
        return 1

    print(f"Pipeline complete! Output files generated in: {output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
