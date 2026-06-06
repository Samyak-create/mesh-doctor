"""Quality report generation in JSON and Markdown formats."""

from __future__ import annotations

import json
from pathlib import Path
from loader import MeshData
from detect import DefectReport
from repair import RepairReport
from simplify import SimplificationReport


def generate_quality_reports(
    mesh_stats: MeshData,
    defect_report: DefectReport,
    repair_report: RepairReport,
    simplify_report: SimplificationReport,
    output_dir: str | Path,
) -> None:
    """Write quality_report.json and quality_report.md to output_dir."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    bbox_min = [float(x) for x in mesh_stats.bounding_box[0]]
    bbox_max = [float(x) for x in mesh_stats.bounding_box[1]]
    volume_val = (
        float(mesh_stats.volume) if mesh_stats.volume is not None else None
    )

    report_dict = {
        "mesh_statistics": {
            "vertex_count": int(mesh_stats.vertex_count),
            "triangle_count": int(mesh_stats.triangle_count),
            "bounding_box_min": bbox_min,
            "bounding_box_max": bbox_max,
            "surface_area": float(mesh_stats.surface_area),
            "volume": volume_val,
            "is_watertight": bool(mesh_stats.is_watertight),
        },
        "defect_statistics": {
            "boundary_edges": len(defect_report.boundary_edges),
            "non_manifold_edges": len(defect_report.non_manifold_edges),
            "degenerate_triangles": len(defect_report.degenerate_triangles),
            "duplicate_vertex_clusters": len(
                defect_report.duplicate_vertex_clusters
            ),
            "inconsistent_normal_pairs": len(
                defect_report.inconsistent_normal_pairs
            ),
        },
        "repair_statistics": {
            "duplicate_vertices_merged": int(
                repair_report.duplicate_vertices_merged
            ),
            "degenerate_faces_removed": int(
                repair_report.degenerate_faces_removed
            ),
            "flipped_faces_count": int(repair_report.flipped_faces_count),
            "vertices_before": int(repair_report.vertices_before),
            "vertices_after": int(repair_report.vertices_after),
            "faces_before": int(repair_report.faces_before),
            "faces_after": int(repair_report.faces_after),
        },
        "simplification_statistics": [
            {
                "target_percentage": float(lvl.target_percentage),
                "target_triangle_count": int(lvl.target_triangle_count),
                "actual_triangle_count": int(lvl.actual_triangle_count),
                "hausdorff_distance": float(lvl.hausdorff_distance),
                "is_watertight": bool(lvl.is_watertight),
            }
            for lvl in simplify_report.levels
        ],
    }

    json_path = output_path / "quality_report.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report_dict, f, indent=4)

    volume_str = f"{volume_val:.6g}" if volume_val is not None else "N/A"
    bbox_min_str = ", ".join(f"{x:.4f}" for x in bbox_min)
    bbox_max_str = ", ".join(f"{x:.4f}" for x in bbox_max)

    md_content = f"""# Mesh Doctor Quality Report

## Mesh Statistics

| Property | Value |
| :--- | :--- |
| Vertex Count | {mesh_stats.vertex_count} |
| Triangle Count | {mesh_stats.triangle_count} |
| Bounding Box Min | [{bbox_min_str}] |
| Bounding Box Max | [{bbox_max_str}] |
| Surface Area | {mesh_stats.surface_area:.6g} |
| Volume | {volume_str} |
| Is Watertight | {mesh_stats.is_watertight} |

## Defect Statistics (Before Repair)

| Defect Type | Count |
| :--- | :--- |
| Boundary Edges | {len(defect_report.boundary_edges)} |
| Non-Manifold Edges | {len(defect_report.non_manifold_edges)} |
| Degenerate Triangles | {len(defect_report.degenerate_triangles)} |
| Duplicate Vertex Clusters | {len(defect_report.duplicate_vertex_clusters)} |
| Inconsistent Normal Pairs | {len(defect_report.inconsistent_normal_pairs)} |

## Repair Statistics

| Operation | Count |
| :--- | :--- |
| Duplicate Vertices Merged | {repair_report.duplicate_vertices_merged} |
| Degenerate Faces Removed | {repair_report.degenerate_faces_removed} |
| Faces Flipped (Winding Fixed) | {repair_report.flipped_faces_count} |
| Vertices (Before / After) | {repair_report.vertices_before} / {repair_report.vertices_after} |
| Triangles (Before / After) | {repair_report.faces_before} / {repair_report.faces_after} |

## Simplification Statistics

| Retention Level | Target Triangles | Actual Triangles | Hausdorff Distance | Watertight |
| :--- | :--- | :--- | :--- | :--- |
"""

    for lvl in simplify_report.levels:
        pct_str = f"{int(lvl.target_percentage * 100)}%"
        md_content += (
            f"| {pct_str} | {lvl.target_triangle_count} | "
            f"{lvl.actual_triangle_count} | {lvl.hausdorff_distance:.6g} | "
            f"{lvl.is_watertight} |\n"
        )

    md_path = output_path / "quality_report.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)
