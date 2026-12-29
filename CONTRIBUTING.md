# Contributing to IdentifyFibers

Start with [a control image](examples/Workflow11/README.md) in CellProfiler 4.2.8. Report the image dimensions, spacing, analysis mode and expected measurement. For an identity problem, mark the same fiber at both ends. A pixel mask alone cannot establish which branches should continue through a crossing. Share only images and metadata you can publish.

## Preserve the reference

Version 1.0.1 is the fixed reference for this candidate. For an estimation issue include FiberSetup or FiberSurvey, each voxel size, and the mode you compared. Work on a new branch for changes. Keep new methods explicit, retain previous pipeline settings and test any migration. Compare output labels, centerline paths and exported measurements. Report failures in dense parallel bundles and weak 3D bends alongside improvements. Explain any new parameter in terms of image formation or geometry.

The plugin runs with libraries available in CellProfiler 4.2.8. It must work without network access, trained weights, MATLAB or extra binary packages. Keep research tools, data loaders and documentation dependencies outside `active_plugins`. Do not include private paths or images that lack permission for redistribution.

## Check the reference checkout

```bash
python -B verify_package.py
python -B tools/verify_release.py
```

These two checks are pinned to the distributed files. The second verifies historical equivalence and requires the full repository. On a development branch, a change to implementation files is expected to fail the frozen hashes. Review each change and set new baselines only for a new version. Never silently replace the published archives.

Use `python -m pytest -q -rs` with the appropriate developer environment. [Validation](VALIDATION.md) covers running the native application. Native application runs are a separate test.

## Reproduce the interactive width comparison

`docs/assets/Compare.html` is already built. To recheck the 12 views, use the Python 3.8 reference environment and the extracted 2.0.0rc1 validation supplement. Run `python -B tools/build_pilot.py PATH_TO_VALIDATION`. The tool reads the bundled IRM field and the saved settings. It reruns the engine and checks each label and path digest and both Dice scores. Only use `--write` when intentionally rebuilding. The HTML template is in `tools/pilot_template.html.in`. Keep the reference data credit and adaptation notes.

## Maintain the interactive guide

The 39 pages and the [Markdown index](docs/wiki/Home.md) share three source manuals, `docs/manual.{en,es,pt-BR}.md`. Edit these, `tools/guide_i18n.json`, `tools/field_guide.py` and the shared styles and scripts in `docs/if-docs/`. The build retains the eight numbered files per language to support links from the first candidate. The public theme, mark and comparison traces come from the [IdentifyFibers documentation](https://github.com/mccruz07/IdentifyFibers/tree/main/docs/if-docs) under the repository license (source tree `8aa8b0e8228c41bdcbb56a4ce2fb03eae4434498`). The three sets of paths are checked against `demo/linux_exports.json`.

To change the compact introduction, see `tools/pocket.py` and `tools/site_labels.json`. The CSV reader lives in `docs/survey.js`. Keep `docs/.nojekyll` and the generated pages in Git. Keep example pipelines in the source tree and release assets outside Pages. Privacy pages use the three `docs/privacy.*.md` sources. See [notices](NOTICE.txt) for attribution.

For maintainers, use Python with `markdown-it-py` 4.4.0 to rebuild the site. The published pages and the plugin do not use this development tool. Run the commands from the repository root.

```bash
python -B tools/build_pages.py
python -B tools/verify_release.py
python -B tools/portable_guide.py
```

The last two commands use the Python standard library. The last command writes the portable HTML next to the repository. It includes the guide and CSV reader in three languages. Follow [the release checklist](PUBLICAR.md) to verify the original installers and publish them as GitHub release assets. Run `python -B tools/verify_release.py /path/to/Releases` to check both installers. A local rebuild with `python -B tools/release_archives.py` writes to `dist/` only when the bytes match the frozen release.
