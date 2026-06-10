#!/usr/bin/env python3
"""
Generate low-poly convex-hull collision meshes from the high-poly visual STLs.

Reads every *.STL in meshes/ and writes a convex-hull STL into meshes/collision/.
Used only by the Gazebo URDF — RViz/MoveIt still use the originals.
"""
import struct
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull


def read_stl(path: Path) -> np.ndarray:
    """Return Nx3x3 array of triangle vertices. Supports binary and ASCII STL."""
    data = path.read_bytes()
    # ASCII STL starts with "solid " followed by text; binary STL has 80-byte header.
    if data[:5] == b"solid" and b"facet normal" in data[:512]:
        return _read_ascii(path)
    return _read_binary(data)


def _read_binary(data: bytes) -> np.ndarray:
    n = struct.unpack_from("<I", data, 80)[0]
    expected = 84 + n * 50
    if len(data) != expected:
        # File claimed binary but size mismatch — fall back to ASCII parse.
        return _read_ascii_from_bytes(data)
    # Each triangle = 12 floats (normal + 3 verts) + 2 byte attr.
    dtype = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    arr = np.frombuffer(data, dtype=dtype, count=n, offset=84)
    return arr["v"].copy()


def _read_ascii(path: Path) -> np.ndarray:
    return _read_ascii_from_bytes(path.read_bytes())


def _read_ascii_from_bytes(data: bytes) -> np.ndarray:
    verts = []
    for line in data.decode("utf-8", errors="ignore").splitlines():
        s = line.strip()
        if s.startswith("vertex"):
            verts.append([float(x) for x in s.split()[1:4]])
    arr = np.asarray(verts, dtype=np.float32)
    return arr.reshape(-1, 3, 3)


def write_binary_stl(path: Path, tris: np.ndarray) -> None:
    """tris: Nx3x3 vertex array."""
    n = tris.shape[0]
    # Compute normals (right-handed).
    v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
    normals = np.cross(v1 - v0, v2 - v0)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    lengths[lengths == 0] = 1.0
    normals = (normals / lengths).astype(np.float32)

    dtype = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    rec = np.zeros(n, dtype=dtype)
    rec["n"] = normals
    rec["v"] = tris.astype(np.float32)

    with path.open("wb") as f:
        f.write(b"\0" * 80)
        f.write(struct.pack("<I", n))
        f.write(rec.tobytes())


def convex_hull_triangles(tris: np.ndarray) -> np.ndarray:
    pts = tris.reshape(-1, 3)
    # Deduplicate to keep the hull build fast.
    pts = np.unique(pts, axis=0)
    hull = ConvexHull(pts)
    return pts[hull.simplices]  # (M, 3, 3)


def main() -> None:
    here = Path(__file__).resolve().parent.parent
    src_dir = here / "meshes"
    dst_dir = src_dir / "collision"
    dst_dir.mkdir(exist_ok=True)

    stls = sorted(src_dir.glob("*.STL")) + sorted(src_dir.glob("*.stl"))
    print(f"Processing {len(stls)} mesh(es) into {dst_dir}")
    for src in stls:
        tris = read_stl(src)
        hull_tris = convex_hull_triangles(tris)
        dst = dst_dir / src.name
        write_binary_stl(dst, hull_tris)
        print(
            f"  {src.name:30s}  {tris.shape[0]:>7d} tris ({src.stat().st_size/1e6:5.2f} MB)"
            f"  ->  {hull_tris.shape[0]:>5d} tris ({dst.stat().st_size/1e3:6.1f} KB)"
        )


if __name__ == "__main__":
    main()
