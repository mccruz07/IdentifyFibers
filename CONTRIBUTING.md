# Contributing to IdentifyFibers

Start with [a control image](examples/Workflow11/README.md) in CellProfiler 4.2.8. Report the image dimensions, spacing, analysis mode and expected measurement. For an identity problem, mark the same fiber at both ends. A pixel mask alone cannot establish which branches should continue through a crossing. Share only images and metadata you can publish.

## Preserve the reference

Version 1.0.1 is a fixed reference. Work on a new branch for changes. Keep new methods explicit, retain previous pipeline settings and test any migration. Compare output labels, centerline paths and exported measurements. Report failures in dense parallel bundles and weak 3D bends alongside improvements. Explain any new parameter in terms of image formation or geometry.

The plugin runs with libraries available in CellProfiler 4.2.8. It must work without network access, trained weights, MATLAB or extra binary packages. Keep research tools, data loaders and documentation dependencies outside `active_plugins`. Do not include private paths or images that lack permission for redistribution.

## Check the reference checkout

```bash
python -B verify_package.py
python -B tools/verify_release.py
```

These two checks are pinned to the distributed files. The second verifies historical equivalence and requires the full repository. On a development branch, a change to implementation files is expected to fail the frozen hashes. Review each change and set new baselines only for a new version. Never silently replace the published archives.

Use `python -m pytest -q -rs` with the appropriate developer environment. [Validation](VALIDATION.md) covers running the native application. CI configuration in `.github/workflows` separates the Linux CellProfiler run from numerical portability and launcher checks on Windows, Linux and macOS. Native application runs are a separate test.

## Site and translations

Edit the three Markdown manuals in `docs`, the linked examples, `tools/site_labels.json`, `docs/guide.css` and `docs/guide.js` as appropriate. For documentation development, install `markdown-it-py==4.4.0` in a separate Python 3.12 environment. No documentation package is required for plugin use.

```bash
python -B tools/build_pages.py
python -B tools/verify_release.py
```

Open [the guide](docs/index.html) locally in a browser. Test the language switcher, search, spacing inputs and compact download. Keep the generated HTML, examples, search indexes, `docs/.nojekyll` and download files in the repository. See [notices](NOTICE.txt) for attribution.
