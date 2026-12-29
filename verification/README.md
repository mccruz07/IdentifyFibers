# IdentifyFibers 1.0.1 · Verification

Release tag `v1.0.1` keeps the image processing code and settings revision 18 from 1.0.1rc12. Of the 47 plugin files, 45 are unchanged. Only the package version and the heading displayed in CellProfiler Help changed. The file manifest in this folder records the original hashes. The main manifest records the installed version.

## Local checks

From the extracted full distribution, run the following commands with Python 3.8 or newer.

```bash
python -B verify_package.py
python -B tools/verify_release.py
```

The checks compare the active files to their recorded hashes, undo both version strings in memory to verify provenance, inspect imports and the install archive, compare the recorded Linux exports and validate local manual links. They do not require a network connection or a Python installation of CellProfiler. To test an installed application, follow [the native checks](../VALIDATION.md#commands).

- The two CellProfiler 4.2.8 runs used Linux x86-64 with Python 3.8.18 and 3.9.25. Both exercised 23 pipelines. The 3.8 run blocked `skimage.graph`. Two additional 3.12 environments tested the standalone engine. The standalone test sets overlap with the application tests.
- We repeated the three 2D tracing modes on 66 annotated IRM fields. The 198 checks compare object labels, centerline coordinates and instance measurements. For Oriented tracks we also exported and checked 1,763 objects in CellProfiler. A missing sensitivity range remains undefined.
- We compared all 12,641 second-harmonic generation (SHG) patches using Oriented tracks and the same field masks as in RC12. This panel evaluates area. It cannot establish individual fiber identity.
- The DIADEM tests cover 25 volumes or subvolumes in four configurations and the same 1,375 annotated branches in each. They compare physical sampling, labels, coordinates and branch scores. The comparison is a software regression test on previously examined acquisitions. A match does not establish identity in an unresolved bundle.
- The separate validation archive contains data tables, scoring code and the original development report. It distinguishes fresh runs from historical panels. Source images from external collections are subject to their own terms. The 3D Rossen controls test execution only.

### What “without machine learning” means here

The plugin operates on each supplied image, stack, mask or score array. All tracing and measurements use numerical filters, intensity profiles and geometry. The plugin does not call a classifier, use learned weights or contact an inference service. Optical overlap and weak contrast can still produce ambiguous objects. A supplied map may originate from any method. For an end-to-end classical workflow, use the image itself or a mask from a documented threshold.

The developer environment at `ci/cp428-linux.txt` includes scikit-learn because CellProfiler 4.2.8 declares it as a dependency. No IdentifyFibers module imports it. The compact installation has no such requirements file. Developers can run the standalone tests in the smaller numerical environments without scikit-learn.
