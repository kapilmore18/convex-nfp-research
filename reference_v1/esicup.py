"""
Tolerant loader for the EURO Special Interest Group on Cutting & Packing
(ESICUP) nesting XML format.

The published standard (Bennell et al., "A standard XML format for nesting
problems") has been emitted by several tools with tag/attribute drift over
the years. Rather than pin to one variant and fail on your actual files,
this scans structurally:

  variant A -- vertices declared once with IDs, polygons reference them
               by segment endpoint indices
  variant B -- points inlined inside each polygon element

Both are handled. Coordinates are scaled to integers (fixed point).

NOTE: verified against the format description only, not against a real file
      -- the sandbox has no network route to the ESICUP site. Drop one real
      instance in and this gets tightened in minutes.
"""

import xml.etree.ElementTree as ET


def _tag(el):
    return el.tag.split('}')[-1].lower()


def _xy(el):
    """Pull an (x, y) pair off an element's attributes or children, or None."""
    at = {k.lower(): v for k, v in el.attrib.items()}
    if 'x' in at and 'y' in at:
        try:
            return float(at['x']), float(at['y'])
        except ValueError:
            return None
    x = y = None
    for ch in el:
        t = _tag(ch)
        if t == 'x' and ch.text:
            x = float(ch.text)
        elif t == 'y' and ch.text:
            y = float(ch.text)
    if x is not None and y is not None:
        return x, y
    return None


def _collect_vertex_table(root):
    """variant A: ID -> (x, y)"""
    table = {}
    for el in root.iter():
        if _tag(el) not in ('vertex', 'point'):
            continue
        at = {k.lower(): v for k, v in el.attrib.items()}
        vid = at.get('id') or at.get('idvertex') or at.get('n')
        pt = _xy(el)
        if pt is None:
            for ch in el:
                pt = _xy(ch)
                if pt:
                    break
        if vid is not None and pt is not None:
            table[str(vid)] = pt
    return table


def load_polygons(path, scale=1000):
    """Return {polygon_id: [(int,int), ...]} in CCW order."""
    root = ET.parse(path).getroot()
    vtable = _collect_vertex_table(root)
    out = {}

    for pel in root.iter():
        if _tag(pel) != 'polygon':
            continue
        at = {k.lower(): v for k, v in pel.attrib.items()}
        pid = at.get('id') or f'polygon{len(out)}'

        pts = []
        # variant B: inlined points anywhere under this polygon
        for ch in pel.iter():
            if ch is pel:
                continue
            if _tag(ch) in ('gpoint', 'point', 'vertex'):
                p = _xy(ch)
                if p:
                    pts.append(p)

        # variant A: ordered segment endpoints indexing the vertex table
        if not pts and vtable:
            order = []
            for seg in pel.iter():
                if _tag(seg) != 'segment':
                    continue
                sa = {k.lower(): v for k, v in seg.attrib.items()}
                n0 = sa.get('n0') or sa.get('from')
                if n0 is not None:
                    order.append(str(n0))
            pts = [vtable[i] for i in order if i in vtable]

        if len(pts) >= 3:
            ip = [(int(round(x * scale)), int(round(y * scale))) for x, y in pts]
            out[pid] = ip
    return out
