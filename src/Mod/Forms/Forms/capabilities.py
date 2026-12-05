# SPDX-License-Identifier: LGPL-2.1-or-later
"""Representation constraints enforced at operation boundaries, including Python calls."""


def has_local_topology(obj):
    return bool(getattr(obj, "TMeshData", "") or getattr(obj, "LocalEdgeInserts", ()))


def require_base_topology(obj, operation):
    if has_local_topology(obj) or getattr(obj, "DissolvedEdges", ()):
        raise ValueError(
            f"{operation} requires a base control cage; existing local edits would be lost"
        )


def reject_edge_dissolve(obj, operation):
    # Local refinement stores a T-mesh, and the converter cannot combine it
    # with dissolved base edges (a T-mesh dissolve stays inside one base
    # patch). Refuse instead of storing a Form that can no longer convert.
    if getattr(obj, "DissolvedEdges", ()):
        raise ValueError(f"{operation} cannot be combined with edge dissolve")


def reject_form_surface(obj, operation):
    # A Form Surface cage is the USegments x VSegments grid sampled on the
    # replaced face; its filling follows only the positions of the interior
    # controls. Other topology, local refinement and creases would be ignored
    # or break the face mapping, so refuse instead of storing them.
    if str(getattr(obj, "FormType", "")) == "Forms::Surface":
        raise ValueError(f"Part Design Form Surface does not support {operation}")


def validate_local_creases(obj, edges, sharpness):
    # A smooth fitted root patch cannot represent a sharp internal trim seam.
    # Reject before storing a crease instead of reporting a successful no-op.
    # A crease on a refined edge is allowed when the edge lies on a root-face
    # boundary: the two fitted root patches meet there, so the crease is a
    # crease between two BRep faces. A refined edge interior to one root
    # patch (a local insert, or a subdivision edge inside a root face) stays
    # rejected: one smooth fitted patch cannot carry a sharp seam inside it.
    if float(sharpness) <= 0 or not has_local_topology(obj):
        return
    from .topology import cage_edges
    faces = [tuple(map(int, str(face).split())) for face in obj.ControlFaces]
    base_edges = set(cage_edges(faces))
    non_base = [tuple(sorted(edge)) for edge in edges
                if tuple(sorted(edge)) not in base_edges]
    if not non_base:
        return
    encoded = str(getattr(obj, "TMeshData", "") or "")
    if not encoded:
        # Legacy local inserts have no T-mesh: every non-base edge is local.
        raise ValueError("Creases on local subdivision edges are not supported by the surface fitter")
    from .tmesh import HierarchicalTMesh
    mesh = HierarchicalTMesh.decode(encoded)
    roots = {}
    for face in mesh.faces.values():
        for side in face.sides:
            for first, second in zip(side, side[1:]):
                roots.setdefault(tuple(sorted((first, second))), set()).add(face.root)
    if any(len(roots.get(edge, ())) < 2 for edge in non_base):
        raise ValueError("Creases on local subdivision edges are not supported by the surface fitter")
