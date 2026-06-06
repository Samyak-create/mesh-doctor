"""Mesh loading for the mesh_doctor pipeline.

Converts OBJ, STL, and PLY files into validated triangle arrays and basic
geometric metadata. Does not modify topology — no vertex merging, hole
filling, or normal correction.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final, Iterable

import numpy as np
from numpy.typing import NDArray
import trimesh


SUPPORTED_EXTENSIONS: Final[frozenset[str]] = frozenset({".obj", ".ply", ".stl"})

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]
BoundingBox = tuple[FloatArray, FloatArray]


@dataclass(frozen=True, slots=True)
class MeshData:
    """Validated triangle mesh data.

    ``volume`` is None for open meshes, since signed volume is only
    meaningful when the surface encloses a region.
    """

    vertices: FloatArray
    faces: IntArray
    vertex_count: int
    triangle_count: int
    bounding_box: BoundingBox
    surface_area: float
    volume: float | None
    is_watertight: bool


class MeshLoadError(RuntimeError):
    """Raised when a file cannot be loaded as a valid triangular mesh."""


def load_mesh(path: str | Path) -> MeshData:
    """Load an OBJ, PLY, or STL file into ``MeshData``."""

    mesh_path = _validate_path(path)

    try:
        loaded = trimesh.load(mesh_path, force=None, process=False)
    except BaseException as exc:
        raise MeshLoadError(f"Could not load mesh file '{mesh_path}': {exc}") from exc

    mesh = _coerce_to_mesh(loaded, mesh_path)
    vertices, faces = _extract_arrays(mesh, mesh_path)
    faces = _triangulate_faces(faces, mesh_path)

    triangle_mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    _validate_triangle_mesh(triangle_mesh, mesh_path)

    bounds = np.asarray(triangle_mesh.bounds, dtype=np.float64)
    if bounds.shape != (2, 3) or not np.all(np.isfinite(bounds)):
        raise MeshLoadError(f"Mesh '{mesh_path}' has an invalid bounding box.")

    is_watertight = bool(triangle_mesh.is_watertight)
    volume = float(triangle_mesh.volume) if is_watertight else None

    return MeshData(
        vertices=np.asarray(triangle_mesh.vertices, dtype=np.float64),
        faces=np.asarray(triangle_mesh.faces, dtype=np.int64),
        vertex_count=int(len(triangle_mesh.vertices)),
        triangle_count=int(len(triangle_mesh.faces)),
        bounding_box=(bounds[0].copy(), bounds[1].copy()),
        surface_area=float(triangle_mesh.area),
        volume=volume,
        is_watertight=is_watertight,
    )


def _validate_path(path: str | Path) -> Path:
    """Check that the input exists and uses a supported extension."""

    mesh_path = Path(path)
    if not mesh_path.exists():
        raise MeshLoadError(f"Mesh file does not exist: {mesh_path}")
    if not mesh_path.is_file():
        raise MeshLoadError(f"Mesh path is not a file: {mesh_path}")

    extension = mesh_path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise MeshLoadError(
            f"Unsupported mesh format '{extension or '<none>'}' for '{mesh_path}'. "
            f"Supported formats are: {supported}."
        )

    return mesh_path


def _coerce_to_mesh(loaded: object, mesh_path: Path) -> trimesh.Trimesh:
    """Convert Trimesh loader output to a single mesh.

    OBJ and PLY files may contain multiple objects returned as a Scene.
    Concatenating scene geometry gives the detector one vertex array and
    one face array to work with.
    """

    if isinstance(loaded, trimesh.Trimesh):
        return loaded.copy()

    if isinstance(loaded, trimesh.Scene):
        geometries = tuple(_scene_meshes(loaded))
        if not geometries:
            raise MeshLoadError(f"Scene '{mesh_path}' contains no mesh geometry.")
        try:
            return trimesh.util.concatenate(geometries)
        except BaseException as exc:
            raise MeshLoadError(f"Could not combine scene geometry in '{mesh_path}': {exc}") from exc

    raise MeshLoadError(
        f"Trimesh returned unsupported object type {type(loaded).__name__!r} for '{mesh_path}'."
    )


def _extract_arrays(mesh: trimesh.Trimesh, mesh_path: Path) -> tuple[FloatArray, IntArray]:
    """Extract vertices and faces, then validate shape and index ranges."""

    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int64)

    if vertices.ndim != 2 or vertices.shape[1] != 3:
        raise MeshLoadError(
            f"Mesh '{mesh_path}' has malformed vertices: expected shape (V, 3), got {vertices.shape}."
        )
    if faces.ndim != 2 or faces.shape[1] not in (3, 4):
        raise MeshLoadError(
            f"Mesh '{mesh_path}' has malformed faces: expected triangles or quads, got {faces.shape}."
        )
    if len(vertices) == 0:
        raise MeshLoadError(f"Mesh '{mesh_path}' contains no vertices.")
    if len(faces) == 0:
        raise MeshLoadError(f"Mesh '{mesh_path}' contains no faces.")
    if not np.all(np.isfinite(vertices)):
        raise MeshLoadError(f"Mesh '{mesh_path}' contains NaN or infinite vertex coordinates.")
    if faces.min(initial=0) < 0 or faces.max(initial=0) >= len(vertices):
        raise MeshLoadError(f"Mesh '{mesh_path}' contains face indices outside the vertex array.")

    return vertices, faces


def _triangulate_faces(faces: IntArray, mesh_path: Path) -> IntArray:
    """Split quads into triangles along a fixed diagonal.

    A quad (a, b, c, d) becomes (a, b, c) and (a, c, d). STL files are
    already triangular; OBJ and PLY may contain quads.
    """

    if faces.shape[1] == 3:
        return np.asarray(faces, dtype=np.int64)
    if faces.shape[1] != 4:
        raise MeshLoadError(
            f"Mesh '{mesh_path}' contains {faces.shape[1]}-sided faces; only triangles and quads are supported."
        )

    first_half = faces[:, [0, 1, 2]]
    second_half = faces[:, [0, 2, 3]]
    return np.vstack((first_half, second_half)).astype(np.int64, copy=False)


def _validate_triangle_mesh(mesh: trimesh.Trimesh, mesh_path: Path) -> None:
    """Validate final triangle mesh metadata."""

    if mesh.faces.ndim != 2 or mesh.faces.shape[1] != 3:
        raise MeshLoadError(f"Mesh '{mesh_path}' could not be converted to triangles.")
    if len(mesh.vertices) < 3:
        raise MeshLoadError(f"Mesh '{mesh_path}' has fewer than three vertices.")
    if len(mesh.faces) == 0:
        raise MeshLoadError(f"Mesh '{mesh_path}' has no triangles after loading.")
    if not np.isfinite(mesh.area):
        raise MeshLoadError(f"Mesh '{mesh_path}' has non-finite surface area.")
    if float(mesh.area) <= 0.0:
        raise MeshLoadError(f"Mesh '{mesh_path}' has zero surface area.")


def _scene_meshes(scene: trimesh.Scene) -> Iterable[trimesh.Trimesh]:
    """Yield mesh objects from a Trimesh scene."""

    return [item for item in scene.dump(concatenate=False) if isinstance(item, trimesh.Trimesh)]
