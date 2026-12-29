"""Raw signal and the segmentation evidence must stay separate in both workflows."""
from types import SimpleNamespace
import numpy as np
import pytest
from identifyfibers_engine.probability11 import probability_mask, PROBABILITY


@pytest.mark.parametrize("bad", [np.inf, -np.inf, np.nan, -0.001, 1.001])
@pytest.mark.parametrize("shape", [(6, 4), (2, 6, 4)])
def test_probability_range_checked_on_domain_only(shape, bad):
    p = np.full(shape, .5)
    p.flat[0] = bad
    with pytest.raises(ValueError, match="finite"):
        probability_mask(p, .5)
    domain = np.ones(shape, dtype=bool)
    domain.flat[0] = False
    assert np.array_equal(probability_mask(p, .5, domain), domain)


@pytest.mark.parametrize("cutoff", [0, -1, np.nan, np.inf, 1.01])
def test_threshold_must_be_explicit_and_positive(cutoff):
    with pytest.raises(ValueError):
        probability_mask(np.zeros((5, 5)), cutoff)


def test_inclusive_probability_and_read_only_view():
    p = np.array([[0, .499, .5, 1.]])[:, ::-1]
    p.setflags(write=False)
    assert probability_mask(p, .5).tolist() == [[True, True, False, False]]
    assert probability_mask(p, 1).sum() == 1
    with pytest.raises(ValueError):
        probability_mask(p, .5, np.ones((5, 5)))
    with pytest.raises(ValueError):
        probability_mask(p > 0, .5)


def cp():
    pytest.importorskip("cellprofiler_core")
    from cellprofiler_core.preferences import set_headless
    set_headless()
    from cellprofiler_core.image import Image, ImageSetList
    from cellprofiler_core.object import ObjectSet
    from cellprofiler_core.measurement import Measurements
    from cellprofiler_core.workspace import Workspace
    from cellprofiler_core.pipeline import Pipeline
    from cellprofiler_core.setting import ValidationError
    from identifyfibers import IdentifyFibers
    return SimpleNamespace(**locals())


def create(c, volume):
    m = c.IdentifyFibers()
    m.set_module_num(1)
    m.show_window = True
    m.input_image.value = "Signal"
    m.probability_image.value = "Score"
    m.use_fft.value = False
    if volume:
        m.workflow.value = m.VOLUME
        m.vol_seg.value = PROBABILITY
        m.y_um.value = .25
    else:
        m.threshold_method.value = PROBABILITY
    m.depth_correction.value = m.protect_valleys.value = m.bridge_gaps.value = True
    m.refine_junctions.value = True
    return m


def test_revision17_every_switch_preserved():
    from itertools import product
    c = cp()
    m = c.IdentifyFibers()
    first = [s.value_text for s in m.settings()[:36]]
    for switches in product(["Yes", "No"], repeat=4):
        original = first + list(switches)
        given = tuple(original)
        result, revision = m.upgrade_settings(given, 17, m.module_name)
        assert result == original + ["None", "0.5", "No", "No", "FiberReview", "No", "5.0", "Fixed widths", "None", "No", "No", "0.0", "0.0"]
        assert revision == m.variable_revision_number == 19
        assert m.upgrade_settings(result, revision, m.module_name)[0] == result
    for n in (0, 39, 41):
        with pytest.raises(ValueError, match="revision 17"):
            m.upgrade_settings([""]*n, 17, m.module_name)


@pytest.mark.parametrize("vol",[False,True])
def test_probability_controls(vol):
    c = cp()
    m = create(c, vol)
    names = [s.key() for s in m.visible_settings()]
    assert m.probability_image.key() in names and m.probability_cutoff.key() in names
    assert not any(s.key() in names for s in (m.binary_image, m.stability_percent, m.protect_valleys,
                                               m.bridge_gaps,m.refine_junctions,m.depth_correction))
    m.validate_module(None)
    assert "FiberEvidence" in m.get_categories(None,"Image")
    assert "ProbabilityCutoff" in m.get_measurements(None,"Image","FiberEvidence")
    m.probability_image.value = "Signal"
    with pytest.raises(c.ValidationError, match="separate"):
        m.validate_module(None)
    m.probability_image.value = m.skeleton_image.value
    with pytest.raises(c.ValidationError, match="already"):
        m.validate_module(None)
    m.probability_image.value = "Score"
    m.probability_cutoff.value = 0
    with pytest.raises(c.ValidationError):
        m.validate_module(None)


@pytest.mark.parametrize("vol", [False, True])
@pytest.mark.parametrize("issue", ["shift", "mask", "blank", "valid", "spacing", "crop", "source_mask"])
def test_actual_probability_pipeline(tmp_path, vol, issue):
    c = cp()
    m = create(c, vol)
    pipe = c.Pipeline()
    pipe.add_module(m)
    images = c.ImageSetList()
    src = images.get_image_set(0)
    shape = (9,48,80) if vol else (48,80)
    dims = len(shape)
    p = np.zeros(shape, np.float32)
    if issue != "blank":
        p[...,21:25,5:75] = .5
        if vol:
            p[:3] = 0
            p[6:] = 0
    # A dark gap must stay empty even with a nonzero legacy closing radius.
    p[...,39:40] = .49
    m.closing_radius.value = 3
    if issue == "valid":
        # Inactive controls must not affect probability segmentation.
        m.threshold_value.value = np.nan
        m.threshold_percentile.value = np.nan
    signal = np.full(shape, .15, np.float32)
    signal[p >= .5] = .63
    orig = signal.copy()
    domain = np.ones(shape, bool)
    domain[..., :8] = False
    extra = np.ones(shape, bool)
    if issue == "mask":
        extra[..., 57:] = False
        p[~extra] = np.nan
    kw = {"spacing": (1.,.25,.25)} if vol else {}
    if issue == "source_mask":
        domain = domain[..., :1, :]
    if issue == "crop":
        kw["crop_mask"] = np.concatenate((domain, np.zeros_like(domain)), axis=-1)
    src.add("Signal", c.Image(signal, mask=domain, dimensions=dims, **kw))
    if issue == "crop":
        kw["crop_mask"] = ~kw["crop_mask"]
    if issue == "shift":
        p = p[...,1:]
        extra = extra[...,1:]
    if issue == "spacing":
        kw = {"spacing": (.8,.25,.25) if vol else (2.,1.)}
    src.add("Score", c.Image(p, mask=extra, dimensions=dims, **kw))
    objects = c.ObjectSet()
    meas = c.Measurements(filename=str(tmp_path/"metrics.h5"))
    workspace = c.Workspace(pipe,m,src,objects,meas,images)
    try:
        if issue in ("shift", "spacing", "crop", "source_mask"):
            with pytest.raises(ValueError, match="shape|spacing|crop|mask"):
                m.run(workspace)
            return
        m.run(workspace)
        labels = objects.get_objects("Fibers").segmented
        assert bool(labels.max()) == (issue != "blank")
        assert not np.any((labels > 0) & ~((p >= .5) & extra & domain))
        assert np.array_equal(signal,orig)
        for output in m._image_outputs():
            assert np.array_equal(src.get_image(output.value).mask, domain & extra)
        assert meas.get_current_image_measurement("FiberEvidence_ProbabilityCutoff") == .5
        key = ("Fiber3D_" if vol else "Fiber_")+"IntensityIntegrated"
        got = meas.get_current_measurement("Fibers",key)
        expected = np.bincount(labels.ravel(),weights=orig.ravel())[1:]
        assert np.allclose(got,expected)
        if vol:
            assert m.enhanced_image.value not in src.names
    finally:
        meas.close()


def test_review_legend_and_distinct_paths():
    cp()
    from identifyfibers_engine.options11 import review_image
    d=np.zeros((5,6),bool)
    d[:,0]=True
    data=SimpleNamespace(label_image=np.zeros_like(d,int),binary_mask=d,rejected_short=d.copy(),
                         uncovered_skeleton=d.copy(),fibers=[])
    data.rejected_short[0]=False
    data.fibers=[SimpleNamespace(coordinates=np.array([[1,1],[2,2],[2,2]])),
                 SimpleNamespace(coordinates=np.array([[2,2],[3,3]]))]
    out=review_image(data)
    np.testing.assert_allclose(out[0,0],[1,.1,.8])
    np.testing.assert_allclose(out[1,0],[1,.82,0])
    assert np.array_equal(out[2,2],np.ones(3))
    assert np.count_nonzero(np.all(out==1,axis=-1))==1
    np.testing.assert_allclose(out[1,1],[0,.85,1])


@pytest.mark.parametrize("ndim",[2,3])
@pytest.mark.parametrize("channels",[0,1,3,4])
def test_no_implicit_probability_conversion(ndim,channels):
    c=cp()
    from identifyfibers_engine.probability11 import external_foreground
    from identifyfibers_engine.volume_module import _relative_spacing
    m=create(c, ndim==3)
    images=c.ImageSetList().get_image_set(0)
    a=np.ones((4,12,20)[-ndim:],np.float32)
    p=np.repeat(a[...,None],channels,axis=-1) if channels else a.astype(bool)
    images.add("Score",c.Image(p,dimensions=ndim))
    with pytest.raises(ValueError,match="one grayscale"):
        external_foreground(m, SimpleNamespace(image_set=images), c.Image(a,dimensions=ndim),
                            None, _relative_spacing if ndim==3 else None)

@pytest.mark.parametrize("dtype,cutoff",[(np.float32,1e-50),(np.float16,1e-8),(np.float32,.50000002)])
def test_cutoff_never_rounds_onto_a_lower_sample(dtype,cutoff):
    data=np.array([[0.,.5,1]],dtype=dtype)
    np.testing.assert_equal(probability_mask(data,cutoff),data.astype(float)>=cutoff)


def test_no_overwrite_of_an_unrelated_channel():
    c=cp()
    from cellprofiler_core.module import Module
    from cellprofiler_core.setting.text import ImageName, LabelName

    class ChannelProvider(Module):
        module_name = "ChannelProvider"
        variable_revision_number = 1
        def create_settings(self):
            self.channel = ImageName("Other channel", "Cells")
            self.objects = LabelName("Other objects", "Tissue")
        def settings(self):
            return [self.channel, self.objects]
        def visible_settings(self):
            return self.settings()
        def run(self, workspace):
            pass

    pipe=c.Pipeline()
    first=ChannelProvider()
    first.set_module_num(1)
    pipe.add_module(first)
    m=create(c,False)
    m.set_module_num(2)
    m.save_review.value=True
    m.review_name.value="Cells"
    pipe.add_module(m)
    with pytest.raises(c.ValidationError, match="Cells.*already"):
        m.validate_module(pipe)
    m.review_name.value="QC"
    m.validate_module(pipe)
    m.output_objects.value="Tissue"
    with pytest.raises(c.ValidationError, match="Tissue.*already"):
        m.validate_module(pipe)


@pytest.mark.parametrize("ndim", [2,3])
def test_masking_objects_on_one_grid_can_differ(ndim):
    c=cp()
    from cellprofiler_core.object import Objects
    from identifyfibers_engine.probability11 import external_foreground
    from identifyfibers_engine.volume_module import _relative_spacing
    m=create(c, ndim==3)
    images=c.ImageSetList().get_image_set(0)
    data=np.ones((4,12,20)[-ndim:],np.float32)
    signals=[]
    for x in (0,-1):
        obj=Objects()
        labels=np.ones_like(data,dtype=np.int32)
        labels[...,x]=0
        obj.segmented=labels
        signals.append(c.Image(data,dimensions=ndim,masking_objects=obj,mask=labels>0))
    images.add("Score",signals[1])
    support,domain=external_foreground(m,SimpleNamespace(image_set=images),signals[0],signals[0].mask,
                                       _relative_spacing if ndim==3 else None)
    assert domain.sum()==int(data.size*18/20)
    np.testing.assert_equal(support,domain)

@pytest.mark.parametrize("vol",[False,True])
@pytest.mark.parametrize("extra",[0,1,3,4])
def test_signal_for_map_must_be_one_intensity_channel(vol, extra):
    c=cp()
    m=create(c,vol)
    pipe=c.Pipeline()
    pipe.add_module(m)
    sets=c.ImageSetList()
    images=sets.get_image_set(0)
    shape=(5,12,20) if vol else (12,20)
    src=np.ones(shape,np.float32)
    data=np.repeat(src[...,None],extra,axis=-1) if extra else src.astype(bool)
    images.add("Signal",c.Image(data,dimensions=len(shape)))
    images.add("Score",c.Image(src,dimensions=len(shape)))
    meas=c.Measurements(mode="memory")
    try:
        with pytest.raises(ValueError,match="grayscale intensity"):
            m.run(c.Workspace(pipe,m,images,c.ObjectSet(),meas,sets))
    finally:
        meas.close()
