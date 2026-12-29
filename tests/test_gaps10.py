"""2D tentative gap links, ownership, calibrated measurements and abstentions."""
from dataclasses import replace

import numpy as np
import pytest
from scipy import ndimage as ndi
from skimage.draw import line

from identifyfibers_engine import FiberSettings, analyze_fibers
from identifyfibers_engine import gaps10


def settings(**changes):
    cfg = FiberSettings(tracing_method="fire2d", threshold_method="coherence hysteresis",
                        bridge_gaps=True)
    return replace(cfg, **changes)


def horizontal(y, start, stop):
    return np.column_stack(line(y, start, y, stop))


def fixture():
    image = np.zeros((64,112),np.float32)
    image[32,8:105] = .125
    paths = [horizontal(32,8,49), horizontal(32,59,104)]
    for p in paths:
        image[tuple(p.T)] = 1.
    mask = image > .5
    return paths, image, mask, np.ones_like(mask)


@pytest.mark.parametrize("dark", [True,False])
@pytest.mark.parametrize("reversed_inputs", [True,False])
@pytest.mark.parametrize("dtype", [np.uint16,np.float32,np.float64])
def test_pair_never_paints_the_mask_or_changes_signal(dark, reversed_inputs, dtype):
    paths, image, mask, valid = fixture()
    if reversed_inputs:
        paths = [p[::-1] for p in paths[::-1]]
    image = ((1.-image if dark else image)*65535).astype(dtype)
    before = [x.copy() for x in (image,mask,valid,*paths)]
    cfg = settings(polarity="dark" if dark else "bright")
    labels = ndi.label(mask, np.ones((3,3)))[0]
    result = gaps10.join(paths,mask,valid,image,cfg,labels)
    assert len(result) == 1
    path, originals, inferred = result[0]
    assert originals == (0,1) and inferred == 10.
    expected = horizontal(32,8,104)
    np.testing.assert_array_equal(path,expected[::-1] if reversed_inputs else expected)
    for a,b in zip(before,(image,mask,valid,*paths)):
        np.testing.assert_array_equal(a,b)


@pytest.mark.parametrize("reason", [
    "zero", "flat", "masked", "forbidden_flank", "nan", "nearby", "vertical",
    "same_component", "off_axis", "ambiguous", "too_far", "short", "round",
    "multi", "caps", "saddle", "border", "loop", "already_one",
])
def test_unsupported_input_preserves_paths(reason):
    paths, image, mask, valid = fixture()
    cfg = settings()
    if reason == "zero":
        image[32,55] = 0.
    elif reason == "flat":
        image[:] = 1.
    elif reason == "masked":
        valid[32,56] = False
    elif reason == "forbidden_flank":
        valid[36,54] = False
    elif reason == "nan":
        image[32,54] = np.nan
    elif reason == "nearby":
        mask[33,54] = True
    elif reason == "vertical":
        image[:,54] = 1.
    elif reason == "same_component":
        mask[32,50:59] = True
    elif reason == "off_axis":
        paths[1] = np.column_stack(line(32,59,59,59))
        mask[tuple(paths[1].T)] = True
    elif reason == "ambiguous":
        # A second coaxial candidate has a darker signal. Brightness alone
        # must not break a tie in the endpoint assignment.
        paths.append(horizontal(35,59,104))
        mask[tuple(paths[-1].T)] = True
    elif reason == "too_far":
        cfg = replace(cfg,max_width=4)
    elif reason == "short":
        paths[0] = paths[0][-3:]
    elif reason == "round":
        y,x = np.indices(mask.shape)
        image = np.exp(-.5*((y-32)**2 + np.maximum(0.,5-abs(x-54))**2)/4.)
    elif reason == "multi":
        paths.append(paths[0][2:8])
    elif reason == "caps":
        image[28:37,49] = 1.
    elif reason == "saddle":
        image[32,54] = .01
    elif reason == "border":
        paths = [p-[32,0] for p in paths]
        image,mask,valid = [a[32:] for a in (image,mask,valid)]
    elif reason == "loop":
        paths[0] = np.vstack((paths[0],paths[0][-2::-1]))
    elif reason == "already_one":
        paths = paths[:1]
    result = gaps10.join(paths,mask,valid,image,cfg)
    assert len(result) == len(paths)
    for i,(path, parents, length) in enumerate(result):
        assert path is paths[i] and parents == (i,) and length == 0.


def test_two_gaps_can_contribute_to_one_ordered_centerline():
    a, image, mask, valid = fixture()
    paths = [a[1][-1:27:-1], a[0], a[1][:20]]
    image[32,79:87] = .125
    mask[32,79:87] = False
    [(joined, sources, inferred)] = gaps10.join(paths,mask,valid,image,settings())
    assert set(sources) == {0,1,2}
    assert inferred == 19.
    np.testing.assert_array_equal(joined,horizontal(32,8,104)[::-1])


def test_two_tentative_crossing_links_veto_each_other(monkeypatch):
    horizontal_paths, image, mask, valid = fixture()
    vertical = [np.column_stack(line(a,54,b,54)) for a,b in [(4,27),(37,59)]]
    for p in vertical:
        mask[tuple(p.T)] = True
    # Isolate the geometry veto even if image evidence could favor both.
    monkeypatch.setattr(gaps10, "_evidence", lambda *args: True)
    paths = horizontal_paths + vertical
    assert len(gaps10.join(paths,mask,valid,image,settings())) == 4


def test_cycles_are_not_converted_to_an_open_trace():
    paths, _, _, _ = fixture()
    stub = np.array([[0,0]])
    links = {0:(2,stub,1.),2:(0,stub,1.),1:(3,stub,1.),3:(1,stub,1.)}
    assert all(p is paths[i] for i,(p,_,_) in enumerate(gaps10._chains(paths,links)))


def test_exact_diagonal_survives_a_zero_deflection_limit():
    t = np.arange(8,59)
    p = np.stack((t,t),axis=1)
    image = np.zeros((72,72))
    image[t,t] = 1.
    image[t[20:27],t[20:27]] = .125
    mask = image > .5
    cfg = settings(crossing_max_angle=0.)
    [(out, _, added)] = gaps10.join([p[:20],p[27:]],mask,np.ones_like(mask),image,cfg)
    np.testing.assert_array_equal(out,p)
    assert added == pytest.approx(8*np.sqrt(2.))


def faded_image():
    y,x = np.indices((96,128))
    y,x = y-48,x-64
    return (.25 + np.exp(-.5*(y/1.2)**2)*np.where(abs(x)<=5,.14,1.)*
            (abs(x)<44)).astype(np.float32)


@pytest.mark.parametrize("dark", [True,False])
def test_integration_raw_intensity_width_and_minimum_observed_length(dark):
    image = faded_image()
    if dark:
        image = 2.-image
    cfg = settings(pixel_size=.25, minimum_length=4., polarity="dark" if dark else "bright")
    base = analyze_fibers(image,settings=replace(cfg,bridge_gaps=False))
    test = analyze_fibers(image,settings=cfg)
    assert len(base.fibers)==2
    [fiber] = test.fibers
    np.testing.assert_array_equal(base.binary_mask,test.binary_mask)
    np.testing.assert_array_equal(base.label_image>0,test.label_image>0)
    assert test.label_image[48,64] == 0 and test.skeleton[48,64]
    assert fiber.inferred_length > 0
    assert fiber.observed_length == pytest.approx(sum(f.centerline_length for f in base.fibers))
    assert fiber.centerline_length == pytest.approx(fiber.observed_length+fiber.inferred_length)
    owned = image[test.label_image==1]
    assert fiber.intensity_integrated == pytest.approx(owned.sum(dtype=float))
    assert fiber.intensity_mean == pytest.approx(owned.mean())
    path = fiber.coordinates
    distance = ndi.distance_transform_edt(test.binary_mask)[tuple(path.T)]
    assert fiber.width_mean == pytest.approx(2*cfg.pixel_size*distance[distance>0].mean())
    cutoff = (fiber.observed_length + fiber.centerline_length)/2
    rejected = analyze_fibers(image,settings=replace(cfg,minimum_length=cutoff))
    assert len(rejected.fibers) == 0


@pytest.mark.parametrize("reason",["separate_parents","mask","nan","external_binary"])
def test_never_fill_acquisition_exclusions(reason):
    image = faded_image()
    kw = {}
    if reason == "external_binary":
        with pytest.raises(ValueError,match="grayscale"):
            analyze_fibers(image,settings=settings(),segmentation_mask=image>.5)
        return
    if reason == "separate_parents":
        kw["labels"] = np.ones(image.shape,int)
        kw["labels"][:,64:] = 1000007
    elif reason == "mask":
        kw["mask"] = np.ones(image.shape,bool)
        kw["mask"][:,64] = False
    elif reason == "nan":
        image[:,64] = np.nan
    result = analyze_fibers(image,settings=settings(),**kw)
    assert len(result.fibers) == 2
    assert all(f.inferred_length==0 and f.observed_length==f.centerline_length
               for f in result.fibers)
