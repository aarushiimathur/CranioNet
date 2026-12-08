"""
pipeline/convert.py
===================
File format conversion — accepts STL or GLTF/GLB uploads,
always outputs a path to an STL file for the pipeline.
"""

import os
from pathlib import Path
import trimesh


def convert_to_stl(input_path: str | Path) -> str:
    """
    Accept an uploaded 3D file (STL or GLTF/GLB).
    If already STL, return as-is.
    If GLTF/GLB, convert and save alongside original, return new STL path.

    Parameters
    ----------
    input_path : path to uploaded file

    Returns
    -------
    str — path to STL file

    Raises
    ------
    ValueError if file type is unsupported
    """
    input_path = Path(input_path)
    ext = input_path.suffix.lower()

    if ext == ".stl":
        return str(input_path)

    if ext in (".gltf", ".glb"):
        scene = trimesh.load(str(input_path), force="scene")

        # GLTF can contain multiple meshes — merge all into one
        geometries = [
            g for g in scene.geometry.values()
            if isinstance(g, trimesh.Trimesh)
        ]

        if not geometries:
            raise ValueError("GLTF file contains no usable mesh geometry.")

        mesh = trimesh.util.concatenate(geometries)

        # Sanity check scale — GLTF is in metres, pipeline expects mm
        max_dim = float(max(mesh.bounding_box.extents))
        if max_dim < 0.5:
            # Probably metres — convert to mm
            mesh.apply_scale(1000)
        elif max_dim > 5000:
            # Unexpectedly large — scale down
            mesh.apply_scale(0.1)

        stl_path = str(input_path.with_suffix(".stl"))
        mesh.export(stl_path)
        return stl_path

    raise ValueError(
        f"Unsupported file type '{ext}'. Accepted formats: .stl, .gltf, .glb"
    )
