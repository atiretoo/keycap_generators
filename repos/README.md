# Tracked Fork Junctions

This directory holds **gitignored Windows directory junctions** pointing to the sibling repository clones in the parent directory (`../keycap_playground_web` and `../sculpt-keycaps`), following an Option C layout:

- `../keycap_playground_web` (`origin` -> `atiretoo/keycap_playground_web`, `upstream` -> `sa20001/keycap_playground_web`)
- `../sculpt-keycaps` (`origin` -> `atiretoo/sculpt-keycaps`, `upstream` -> `ergohaven/sculpt-keycaps`)
- `../z-butt` (`origin` -> `atiretoo/Z-Butt`, silicone mold master system; excluded from upstream monitoring)

Run `powershell -ExecutionPolicy Bypass -File .\scripts\setup_repos.ps1` from the repository root to clone any missing sibling repositories, configure their `upstream` remotes (where `watch_upstream` is enabled), and create the junctions here.

Neither junction is tracked by Git.

## License Boundaries

- **`keycap_playground_web`**: MIT License
- **`sculpt-keycaps`**: GNU GPLv3 License
- **`z-butt`**: Creative Commons Attribution-NonCommercial-ShareAlike 4.0 (CC BY-NC-SA 4.0)
- **`keycap_generators` (`src/`)**: GNU AGPLv3 License (compatible with GPLv3 and MIT for combined scripts in `src/`)

> **Important:**
> - Do **not** copy GPLv3 code from `sculpt-keycaps` into `keycap_playground_web` (MIT) when preparing upstream pull requests unless you write an independent implementation or upstream agrees to relicense.
> - Keep `z-butt` strictly isolated as a reference/tooling repo for silicone mold masters; do **not** copy CC BY-NC-SA 4.0 assets into `keycap_generators` (which uses AGPLv3 / CC BY-SA 4.0).
