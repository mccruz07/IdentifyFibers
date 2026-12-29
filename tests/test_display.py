"""Run the real display method against Matplotlib axes, without wxPython."""
import ast
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from identifyfibers_engine.fft_orientation import draw_distribution, fft_orientation


def display_class():
    source = Path(__file__).parents[1] / 'active_plugins' / 'identifyfibers_engine' / 'cellprofiler_module.py'
    tree = ast.parse(source.read_text())
    klass = next(n for n in tree.body if isinstance(n, ast.ClassDef))
    methods = [n for n in klass.body if isinstance(n, ast.FunctionDef) and n.name in
               {'display', '_make_summary_rows', '_linear_statistics', '_axial_orientation_statistics'}]
    subset = ast.Module(body=[ast.ClassDef(name='DisplayOnly', bases=[], keywords=[], body=methods, decorator_list=[])], type_ignores=[])
    namespace = dict(np=np, draw_distribution=draw_distribution)
    exec(compile(ast.fix_missing_locations(subset), str(source), 'exec'), namespace)
    return namespace['DisplayOnly']


class FigureAdapter:
    def __init__(self):
        self.figure = Figure(figsize=(12, 8), layout='constrained')
        self.canvas = FigureCanvasAgg(self.figure)
    def set_subplots(self, shape, dimensions=2):
        self.figure.clear()
        self.axes = self.figure.subplots(shape[1], shape[0])
    def subplot(self, x, y):
        return self.axes[y, x]
    def subplot_imshow_grayscale(self, x, y, image, title='', sharexy=None):
        ax = self.subplot(x, y)
        ax.imshow(image, cmap='gray'); ax.set_title(title, fontsize=11)
        return ax
    def subplot_imshow_color(self, x, y, image, title='', sharexy=None):
        ax = self.subplot(x, y)
        ax.imshow(image); ax.set_title(title, fontsize=11)
        return ax


def test_display_uses_native_fft_and_path_length_not_raster_thumbnail():
    from identifyfibers_engine.core import analyze_fibers, FiberSettings
    y, x = np.indices((64, 64))
    mask = (abs(y-32) < 3) & (x > 5) & (x < 59)
    image = mask.astype(float)
    result = analyze_fibers(image, segmentation_mask=mask,
        settings=FiberSettings(tracing_method='fire2d', closing_radius=0))
    mod = display_class()()
    rows = mod._make_summary_rows(result.fibers)
    assert any(r[0] == 'Centerline length' for r in rows)
    assert not any(r[0] == 'Object major axis' for r in rows)
    angle, alignment, dist = fft_orientation(image, return_distribution=True)
    data = SimpleNamespace(input_image=image, enhanced=image,
        fiber_overlay=np.repeat(image[..., None], 3, axis=2),
        centerline_overlay=np.repeat(image[..., None], 3, axis=2),
        dimensions=2, fiber_count=len(result.fibers), summary_rows=rows,
        setting_rows=[['Threshold', 'Otsu']], fft_values=(dist, angle, alignment))
    fig = FigureAdapter(); workspace = SimpleNamespace(display_data=data)
    mod.display(workspace, fig); fig.canvas.draw()
    assert len(fig.figure.axes) == 6
    fft = fig.subplot(2, 1)
    assert len(fft.patches) == 36 and len(fft.images) == 0
    assert fft.get_xlim() == (0, 180)
    table = fig.subplot(1, 1).tables[0]
    cells = table.get_celld()
    assert len(cells) == (len(rows) + 1) * 3
    assert cells[1, 0].get_text().get_text() == 'Fiber count'
    assert cells[1, 1].get_text().get_text() == str(len(result.fibers))
    assert all(c.get_linewidth() > 0 for c in cells.values())
    assert all('beta' not in ax.get_title().lower() for ax in fig.figure.axes)
    renderer = fig.canvas.get_renderer()
    for cell in cells.values():
        text_box = cell.get_text().get_window_extent(renderer)
        cell_box = cell.get_window_extent(renderer)
        assert text_box.x0 >= cell_box.x0 - 1
        assert text_box.x1 <= cell_box.x1 + 1
    # Same figure can be redrawn without retaining old bars, widgets or axes.
    data.fft_values = None
    mod.display(workspace, fig); fig.canvas.draw()
    assert len(fig.figure.axes) == 6 and not fig.subplot(2, 1).patches
