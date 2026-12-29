# IdentifyFibers 2.0.0rc1 · Pre-analysis for CellProfiler

**Pre-release for testing** · CellProfiler 4.2.8 · 29 December 2026

Which filter widths should you try first? On a grayscale image, the new **IdentifyFibers** samples cross sections before tracing. It estimates the range for the chosen detector, records that range and reports when there is insufficient evidence. Use the original intensity channel for a fully classical analysis. No added runtime libraries, trained weights, external service or MATLAB are required.

### Distribution and authorship

Mário Costa Cruz and contributors developed IdentifyFibers for microscopy research. See [software citation](CITATION.cff) and [privacy](docs/privacy.en.md). Get the plugin from [GitHub Releases](https://github.com/mccruz07/IdentifyFibers/releases) under **Assets** and check [SHA-256](SHA256SUMS.txt) before extraction. This documentation revision preserves the original installer bytes, including the collective citation shipped with RC1.

### Interactive guide

[Português](https://mccruz07.github.io/IdentifyFibers/pt/) · [English](https://mccruz07.github.io/IdentifyFibers/en/) · [Español](https://mccruz07.github.io/IdentifyFibers/es/) · [Markdown index](docs/wiki/Home.md)

Open `docs/pt/index.html`, `docs/en/index.html` or `docs/es/index.html` in the updated source package for the 2.0.0rc1 guide before the Pages site is updated. The installer and scientific validation files are unchanged.

### Try it

1. Extract `IdentifyFibers-2.0.0rc1-Plugin.zip`. Open `Start.html` for a guide in English, Portuguese or Spanish. Point CellProfiler to the new `active_plugins` folder and restart.
2. Open `examples/QuickStart/2D/Run.cppipe` with `2D/input/Field.tif`. Expect three paths. Use `Preview.cppipe` to inspect the sampled sites without extracting objects.
3. In **IdentifyFibers** choose per-image estimation, a calibration image supplied in each cycle, or fixed widths. In Test Mode reselect the module after a supported run to use **Fix last estimate**. Save as a new pipeline.
4. Check the source channel, minimum length and calibration. In a Z-stack, use the acquired voxel spacing. For rectangular pixels, enter all three physical spacings directly in the module.

### What to watch

Resolution, contrast and staining affect the apparent width. An unresolved bundle can give a single peak. A narrow crop may have too few profiles. In paired comparisons the setting helped some microtubule and corneal-nerve measurements, reduced the segmented area score on skin patches and left continuity almost unchanged on the main 3D panel. Inspect weak tips and crossings before comparing biological conditions.

Version 1.0.1 pipelines upgrade to fixed widths. Native command-line tests ran on Linux. Desktop interaction and the native Mac and Windows builds still require direct tests. The old release remains available separately.

[Full study in Portuguese](RELATORIO.md) · [Test matrix](VALIDATION.md) · [Manual](docs/manual.en.md) · [Português](docs/manual.pt-BR.md) · [Español](docs/manual.es.md)
