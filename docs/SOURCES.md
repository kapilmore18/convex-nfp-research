# Sources and scope

## User-supplied sources

- `nfp_prototype.zip`: the original V1 application (all 17 original files are in
  `reference_v1/`).
- `files (2).zip`: matching V1 code copies and a nested prototype ZIP.
- `NFP_Acceleration_Prototype_v0_2.zip`: earlier native project, consulted for its
  hole-regression fixture and previous limitations. No Linux-built native binary
  is required or represented as a Windows binary in this package.

## Upstream sources checked for this implementation

- pyclipr 0.1.8 project, API examples and Windows x86-64 wheel listings:
  https://pypi.org/project/pyclipr/0.1.8/
- Shapely installation and binary-wheel guidance:
  https://shapely.readthedocs.io/en/stable/installation.html
- Clipper2 overview, coordinate-range caveats and output winding convention:
  https://www.angusj.com/clipper2/Docs/Overview.htm
- Official Python Windows installers:
  https://www.python.org/downloads/windows/

The pyclipr package wraps Clipper2, not Clipper1. The UI does not relabel
`pyclipper` as Clipper2. Shapely remains a required package for GEOS, validation
and geometry conversion. The presence of upstream Windows wheels is not itself
proof that this application was executed on a Windows system.


## Sources checked for backend 1.2

The immediately preceding deliverable `NFP_V1_Improved_UI_Windows.zip` is the
baseline. Its three backend source files are preserved in `reference_previous/`.
The exact partition certificate and search-order reasoning in BACKEND_DESIGN.md
are implementation derivations in this update, not claims copied from CGAL.

Primary API documentation consulted:

- Shapely 2.1.2 polygon array creation and indexed holes:
  https://shapely.readthedocs.io/en/stable/reference/shapely.polygons.html
- Shapely linearrings, flat-coordinate indices and closure behavior:
  https://shapely.readthedocs.io/en/stable/reference/shapely.linearrings.html
- Shapely union_all, axis dispatch, ignored None entries, precision semantics:
  https://shapely.readthedocs.io/en/stable/reference/shapely.union_all.html
- pyclipr author's API and supported output structures:
  https://github.com/drlukeparry/pyclipr

No upstream statement is treated as benchmark evidence for this application.
Current timings, tests and screenshots are generated from the delivered code.
