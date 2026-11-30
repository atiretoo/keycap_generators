# Parametric Keycap Generators

Workspace for reviewing, customizing, and combining parametric CadQuery keycap generators.

## Project Structure

```
.
├── .github/workflows/
│   └── upstream-watchdog.yml        # Bi-weekly upstream fork monitor
├── assets/                          # Reference drawings, images, and input files
├── exports/                         # Generated STL and STEP files (gitignored)
├── presets/                         # Reusable keyboard/keycap parameter presets
├── repos/                           # Gitignored Windows junctions to sibling clones
│   └── README.md
├── scripts/
│   ├── repos.json                   # Tracked fork & upstream manifest
│   ├── setup_repos.ps1              # Clones sibling forks & creates repos/ junctions
│   ├── check_upstream.ps1           # Local upstream divergence check
│   └── check_upstream_gh.py         # GitHub Actions upstream watchdog script
├── src/
│   ├── __init__.py
│   ├── params.py                    # Parametric dimensions & tolerances
│   ├── paths.py                     # Worktree-safe sibling repository path resolver
│   └── keycap.py                    # CadQuery model definition & print orientation
├── tests/
│   ├── __init__.py
│   ├── test_keycap.py               # Automated geometry verification tests
│   └── test_paths.py                # Path resolver unit tests
├── export_all.py                    # Batch export script
├── CODE_OF_CONDUCT.md
├── COPYING                          # GNU AGPLv3 for Python source code
├── LICENSE                          # CC BY-SA 4.0 for hardware / 3D models
└── README.md
```

## Architecture & Tracked Forks (Option C)

The external keycap and mold repositories are kept as **independent sibling repositories** in the parent directory (`../keycap_playground_web`, `../sculpt-keycaps`, and `../z-butt`) so each retains its own `.git` history and remotes. Gitignored Windows directory junctions under `repos/` expose them inside this single workspace, and [`src/paths.py`](src/paths.py) resolves them safely across normal checkouts and `git worktree` environments (with `KEYCAP_PLAYGROUND_WEB_DIR`, `SCULPT_KEYCAPS_DIR`, and `Z_BUTT_DIR` env var overrides).

| Repository | Fork | Upstream | Default Branch | Watch Upstream | License |
| :--- | :--- | :--- | :--- | :---: | :--- |
| `keycap_playground_web` | `atiretoo/keycap_playground_web` | `sa20001/keycap_playground_web` | `master` | Yes | MIT |
| `sculpt-keycaps` | `atiretoo/sculpt-keycaps` | `ergohaven/sculpt-keycaps` | `main` | Yes | GPL-3.0 |
| `z-butt` | `atiretoo/Z-Butt` | `imyownyear/Z-Butt` | `master` | No | CC-BY-NC-SA-4.0 |

### License Boundaries

- Combined or experimental scripts in `src/` are licensed under **AGPLv3** (compatible with both GPLv3 and MIT).
- When contributing back to `keycap_playground_web` (MIT), do **not** copy GPLv3 code from `sculpt-keycaps` unless you write an independent implementation or upstream agrees to relicense.
- `z-butt` is **CC BY-NC-SA 4.0** (NonCommercial) and serves as the silicone mold master reference system; keep it strictly isolated and do **not** copy Z-Butt assets into `keycap_generators`.

### Local Repository Management

```powershell
# Clone missing sibling forks, wire upstream remotes, and create repos/ junctions
powershell -ExecutionPolicy Bypass -File .\scripts\setup_repos.ps1

# Fetch origin & upstream for both forks and report new upstream commits
powershell -ExecutionPolicy Bypass -File .\scripts\check_upstream.ps1
```

### Automated Upstream Watchdog (GitHub Actions)

[`.github/workflows/upstream-watchdog.yml`](.github/workflows/upstream-watchdog.yml) runs every **2 weeks** (even ISO weeks on Tuesday at `06:37 UTC` / `1:37 AM EST` / `2:37 AM EDT`, plus manual `workflow_dispatch`). It compares both forks against their upstreams via `gh api` and opens, updates, or closes an `upstream-watchdog` tracking issue when new upstream commits appear.

## Modeling Guidelines & Best Practices

When designing parts and assemblies in this project:

- **BRep over CSG**: Prioritize Boundary Representation modeling (selecting faces/edges and applying features such as extrude, hole, fillet, shell) over pure CSG boolean operations (`union`, `cut`) to maintain robust, parametric geometry.
- **Coordinate Systems & Workplanes**:
  - Remember the right-hand cyclic order ($X \rightarrow Y \rightarrow Z \rightarrow X$).
  - Planes `"XY"`, `"YZ"`, and `"ZX"` have $+Z$, $+X$, and $+Y$ normal vectors respectively.
  - Avoid `"XZ"` if positive $+Y$ extrusion is expected; use `"ZX"` instead (where local coordinates map as $(z, x)$) or select faces directly with `.faces(">Y").workplane()`.
- **Selectors**:
  - Prefer stable geometric selectors (`>Z`, `<Z`, `|X`, etc.) and tagging (`.tag("name")`) over fragile numeric indices (`>>Z[0]`).
  - Explicitly specify `centerOption` (e.g. `CenterOfBoundBox` or `ProjectedOrigin`) when face centering behavior is critical.

## Running Tests & Exports

### Run Unit Tests
```bash
python -m unittest discover tests
```

### Export STL and STEP Files
```bash
python export_all.py
```

﻿## Development & AI Policy: The "Centaur" Approach

This project is developed using a collaborative human-AI workflow. The code, architecture, and documentation were written and refined with the assistance of advanced AI models. 

I approach AI not as a tool for blind self-automation, but as a collaborative interaction. I aspire to be a [centaur](https://mitsloan.mit.edu/ideas-made-to-matter/3-ways-to-use-ai-are-you-a-cyborg-a-centaur-or-a-self-automator), "... maintain[ing] structured and controlled interactions with AI, harnessing it as a tool for targeted efficiency". I acknowledge that when learning a new domain I might be a cyborg "... collaborat[ing] closely with the AI tool -- probing its suggestions, allowing it to lead the way, and taking its advice on some occasions while pushing back against it on others." Both are OK. In this model, the AI acts as a high-powered pair-programming partner. It helps me rapidly explore and develop my own understanding of complex topics. Meanwhile, I hold the strategic vision, conduct the physical testing/validation, and apply and build domain knowledge as I go.

For rules regarding AI-assisted contributions from the community, please see the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

This project utilizes a **Dual License** structure to comply with both software and open-source hardware best practices. These specific open-source licenses were chosen to support the transition to an anarchist economy—promoting mutual aid, free distribution of information, and breaking down artificial scarcity.

*   **Software (Python Code):** All source code in this repository is licensed under the [GNU Affero General Public License v3.0 (AGPLv3)](COPYING). This ensures that any modifications to the code remain open-source and provides explicit patent protections.
*   **Hardware (3D Models):** The generated output files (STL and STEP files) are licensed under the [Creative Commons Attribution-ShareAlike 4.0 International License (CC BY-SA 4.0)](LICENSE). This is the standard license for the 3D printing community.
