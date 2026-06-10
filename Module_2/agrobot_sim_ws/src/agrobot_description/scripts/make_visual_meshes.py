#!/usr/bin/env python3
"""
Generate decimated visual meshes for Gazebo into meshes/gazebo_visual/.

The originals in meshes/*.STL stay untouched (RViz / MoveIt still use those).

Uses pure-numpy vertex clustering: divide the bounding box into a 3D grid,
snap every vertex in a cell to that cell's centroid, drop degenerate triangles.
Preserves overall shape (unlike a convex hull) at a fraction of the triangle
count, so OGRE / Wayland don't choke uploading 28 MB of geometry.
"""
import struct
from pathlib import Path

import numpy as np

# Importing helpers from the collision-mesh script keeps the STL I/O code in
# one place.
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_collision_meshes import read_stl, write_binary_stl  # noqa: E402

# Per-axis voxel resolution. 48 ≈ ~2-4 mm cells for our links, gives ~1-3k
# triangles per mesh — small enough for OGRE, detailed enough to recognise.
GRID_RES = 48


def vertex_cluster(tris: np.ndarray, grid_res: int = GRID_RES) -> np.ndarray:
    verts = tris.reshape(-1, 3)
    lo = verts.min(axis=0)
    hi = verts.max(axis=0)
    extent = np.maximum(hi - lo, 1e-9)
    cell = extent / grid_res

    # Voxel index per vertex.
    idx = np.floor((verts - lo) / cell).astype(np.int64)
    idx = np.clip(idx, 0, grid_res - 1)
    keys = idx[:, 0] * grid_res * grid_res + idx[:, 1] * grid_res + idx[:, 2]

    # Map each unique voxel to a new vertex = centroid of vertices in it.
    unique_keys, inv, counts = np.unique(keys, return_inverse=True, return_counts=True)
    new_verts = np.zeros((len(unique_keys), 3), dtype=np.float64)
    np.add.at(new_verts, inv, verts)
    new_verts /= counts[:, None]

    # Rebuild triangles using new vertex indices (3 per old triangle).
    new_tri_idx = inv.reshape(-1, 3)
    # Drop degenerate triangles where two or three indices collapsed together.
    keep = (
        (new_tri_idx[:, 0] != new_tri_idx[:, 1])
        & (new_tri_idx[:, 1] != new_tri_idx[:, 2])
        & (new_tri_idx[:, 0] != new_tri_idx[:, 2])
    )
    new_tri_idx = new_tri_idx[keep]

    return new_verts[new_tri_idx].astype(np.float32)


def main() -> None:
    here = Path(__file__).resolve().parent.parent
    src_dir = here / "meshes"
    dst_dir = src_dir / "gazebo_visual"
    dst_dir.mkdir(exist_ok=True)

    stls = sorted(src_dir.glob("*.STL")) + sorted(src_dir.glob("*.stl"))
    print(f"Processing {len(stls)} mesh(es) into {dst_dir} (grid={GRID_RES})")
    for src in stls:
        tris = read_stl(src)
        if tris.shape[0] < 1500:
            # Small meshes (cutters, camera) — leave as is; they're already cheap.
            new_tris = tris
            tag = "copy"
        else:
            new_tris = vertex_cluster(tris)
            tag = "cluster"
        dst = dst_dir / src.name
        write_binary_stl(dst, new_tris)
        print(
            f"  [{tag}] {src.name:30s}  {tris.shape[0]:>7d} ({src.stat().st_size/1e6:5.2f} MB)"
            f"  ->  {new_tris.shape[0]:>5d} tris ({dst.stat().st_size/1e3:6.1f} KB)"
        )


if __name__ == "__main__":
    main()
