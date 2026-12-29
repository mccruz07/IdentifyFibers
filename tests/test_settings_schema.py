"""Exercise actual settings methods without CellProfiler's wx dependency."""
import ast
from pathlib import Path

class Setting:
    def __init__(self, text, value, **kwargs):
        self.text=text;self.value=value[0] if isinstance(value,list) else value
    def __bool__(self):return bool(self.value)


def module_settings():
    source=Path(__file__).parents[1]/'active_plugins'/'identifyfibers_engine'/'cellprofiler_module.py'
    tree=ast.parse(source.read_text())
    klass=next(n for n in tree.body if isinstance(n,ast.ClassDef))
    methods=[n for n in klass.body if isinstance(n,ast.FunctionDef) and n.name in
             {'create_settings','settings','visible_settings','upgrade_settings','_planar_options','_extra_planar_attributes'}]
    subset=ast.Module(body=[ast.ClassDef(name='SettingsOnly',bases=[],keywords=[],body=methods,decorator_list=[])],type_ignores=[])
    namespace={k:Setting for k in ['ImageSubscriber','Choice','LabelSubscriber','LabelName','ImageName','Float','Integer','Binary']}
    from identifyfibers_engine.probability11 import PROBABILITY
    namespace["PROBABILITY"] = PROBABILITY
    exec(compile(ast.fix_missing_locations(subset),str(source),'exec'),namespace)
    cls=namespace['SettingsOnly'];cls.MODE_OBJECTS='Within objects';cls.MODE_WHOLE='Entire image'
    result=cls();result.create_settings();return result


def old_fixture():
    import json
    return json.loads((Path(__file__).parent/'fixtures/settings_revision13.json').read_text())


def test_only_sato_fire_is_exposed_and_revision13_values_keep_their_meaning():
    m=module_settings();fixture=old_fixture()
    expected=[v for i,v in enumerate(fixture['values']) if i not in (15,16,30)]
    for method in ['Sato + FIRE-inspired (experimental)','Skeleton (current)','Distance-guided (experimental)']:
        old=list(fixture['values']);old[30]=method
        values,revision=m.upgrade_settings(old,13,'IdentifyFibers')
        assert revision==14 and values==expected and len(values)==len(m.settings())
    assert not hasattr(m,'tracing_method') and not hasattr(m,'reconstruct_crossings')
    assert not hasattr(m,'crossing_search_radius')
    assert len(m.settings())==len({id(x) for x in m.settings()})==30
    assert m.input_image.text == 'Select the input fiber image'


def test_older_revision_migrations_preserve_retained_fields():
    m=module_settings();f=old_fixture()
    for revision,length in [(8,29),(11,31),(12,32)]:
        old=f['values'][:length]
        values,new=m.upgrade_settings(old,revision,'IdentifyFibers')
        assert new==14 and len(values)==30
        retained=[v for i,v in enumerate(old) if i not in (15,16,30)]
        assert values[:len(retained)]==retained
        assert values[-2:]==['FiberUncoveredSkeleton','1.0']
    original=[str(x.value) for x in m.settings()]
    values,new=m.upgrade_settings(original,14,'IdentifyFibers')
    assert new==14 and values==original


def test_manual_threshold_and_advanced_controls():
    m=module_settings();m.threshold_method.value='Manual'
    assert m.neighbor_radius not in m.visible_settings()
    m.show_advanced.value=True; settings=m.visible_settings()
    assert m.threshold_correction not in settings
    assert m.crossing_max_angle in settings and m.neighbor_radius in settings
    assert m.boundary_direction_weight in settings
    assert all(getattr(s,'doc','') for s in m.settings())
    assert all(len(s.doc.split())<65 for s in m.settings())


def test_help_text_is_attached_to_the_class_cellprofiler_uses():
    source=Path(__file__).parents[1]/'active_plugins/identifyfibers_engine/cellprofiler_module.py'
    tree=ast.parse(source.read_text())
    klass=next(n for n in tree.body if isinstance(n,ast.ClassDef))
    assignments=[n for n in klass.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='__doc__']
    namespace={'__doc__':ast.get_docstring(tree)}
    subset=ast.Module(body=[ast.ClassDef(name='DocOnly',bases=[],keywords=[],body=assignments,decorator_list=[])],type_ignores=[])
    exec(compile(ast.fix_missing_locations(subset),str(source),'exec'),namespace)
    text=namespace['DocOnly'].__doc__
    assert text==ast.get_docstring(tree) and 'Getting started' in text and '10.1111/j.1365-2818.2008.02141.x' in text
    assert len(text.split())<450
