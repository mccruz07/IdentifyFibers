"""Build the small browser-only companion shipped with the plugin ZIP."""
from base64 import b64encode
from html import escape
from pathlib import Path

from release_archives import ROOT, VERSION

COPY = {
"pt-BR": (
    "Qual largura usar para detectar as fibras?",
    "Uma imagem basta para começar. Escolha o canal com fibras claras e defina o menor comprimento que interessa ao seu estudo. O IdentifyFibers estima a faixa de larguras.",
    "Instalar e testar", "Conferir um volume", "Revisar um CSV",
    "1. Rode o exemplo 2D",
    """1. Extraia todo o ZIP. Em **Preferences → Plugins Directory**, selecione a pasta `active_plugins`. Guarde versões antigas em outra pasta. Reinicie o CellProfiler.
2. Abra `examples/QuickStart/2D/Run.cppipe` e adicione apenas `2D/input/Field.tif`, dentro de `QuickStart`, em **Images**.
3. Ative o olho do **IdentifyFibers**, entre em **Test Mode** e clique em **Step** até ver as três fibras. Deixe **Parameter setup → Estimate per image**.
4. Para exportar, escolha uma pasta de saída vazia. Saia do modo de teste e use **Analyze Images**.""",
    "2. Confira onde a largura foi medida",
    """Abra `Preview.cppipe` com a mesma imagem para inspecionar os perfis antes de extrair objetos. Cada círculo identifica um perfil transversal. A mediana mede a largura aparente à meia altura do sinal (FWHM). O desfoque e os feixes afetam essa medida.""",
    "3 fibras, 57 perfis. A mediana de 7,24 px orientou o filtro de 1 a 13 px. A prévia é opcional.",
    "3. Escolha o que vai repetir no lote",
    """**Para explorar** deixe **Estimate per image**. Para comparar tratamentos, inspecione campos de todos os grupos. Examine feixes, cruzamentos e pontas fracas.

**Para manter uma faixa comum** execute **IdentifyFibers** com estimativa em **Test Mode**. Após uma estimativa aceita, selecione o módulo de novo, clique em **Fix last estimate** e salve outra cópia do pipeline. Os limiares automáticos continuam adaptativos.

**Para usar outra imagem** escolha **Estimate from reference** e forneça um campo separado com a mesma amostragem em cada ciclo. Uma referência sem suporte interrompe a análise. Para campo pequeno ou feixe denso, verifique a faixa com cuidado. Considere usar **Fixed widths**.""",
    "4. Confira as distâncias em 3D",
    """Teste `examples/QuickStart/3D/Run.cppipe` só com `3D/input/Field.ome.tif`. Espere duas fibras. No exemplo X = 0,50 µm, Y = 0,25 µm e Z = 0,80 µm. Para suas imagens, use as medidas da aquisição e ative **Process as 3D?** em **NamesAndTypes**. A calculadora abaixo começa com pixels quadrados.""",
    "5. Examine os campos antes de comparar",
    "Confira os 57 círculos nas três fibras simuladas e a mediana do gráfico.",
    "Os cálculos do plugin rodam no CellProfiler. Esta página local só lê medidas exportadas. Os dados do exemplo IRM foram derivados de Koddenbrock et al. (2026), sob CC BY 4.0. Consulte NOTICE.txt.",
),
"en": (
    "Which fiber widths should I use?",
    "Start with one image. Select the channel with bright fibers and set the shortest path relevant to your question. IdentifyFibers estimates the width range.",
    "Install and test", "Check a volume", "Review CSV",
    "1. Run a 2D example",
    """1. Unzip everything. Under **Preferences → Plugins Directory**, choose `active_plugins`. Move older copies elsewhere and restart CellProfiler.
2. Open `examples/QuickStart/2D/Run.cppipe`. In **Images**, add only `2D/input/Field.tif` from `QuickStart`.
3. Turn on the **IdentifyFibers** eye icon. Enter **Test Mode** and use **Step** until you see the three fibers. Keep **Parameter setup → Estimate per image**.
4. To export, choose an empty output folder, exit test mode and click **Analyze Images**.""",
    "2. Check where the widths came from",
    """Open `Preview.cppipe` with the same image to inspect the profiles before tracing. Each ring marks one cross section. The median summarizes the apparent full width at half maximum (FWHM). Optical blur and bundles affect this measurement.""",
    "3 fibers, 57 profiles. The median of 7.24 px guided the filter range of 1–13 px. Preview is optional.",
    "3. Choose what to keep across images",
    """**For exploration** use **Estimate per image**. To compare treatments, inspect fields from every group. Check bundles, crossings and dim tips.

**To keep the same range** run **IdentifyFibers** with estimation in **Test Mode**. After a successful estimate, reselect it and click **Fix last estimate**. Save a new pipeline. Automatic intensity thresholds remain adaptive.

**To use another image** select **Estimate from reference** and provide a separate field with the same sampling in each cycle. An unsupported reference stops processing. For small crops and dense bundles check the range carefully. Consider **Fixed widths**.""",
    "4. Check distances in 3D",
    """Try `examples/QuickStart/3D/Run.cppipe` with just `3D/input/Field.ome.tif`. Expect two fibers. This example uses X = 0.50 µm, Y = 0.25 µm and Z = 0.80 µm. For your own data, use acquisition metadata and enable **Process as 3D?** in **NamesAndTypes**. The calculator below starts with square pixels.""",
    "5. Inspect fields before comparing them",
    "The 57 sampled sites across three simulated fibers and the median in the plot.",
    "The plugin runs in CellProfiler. This local page only reads exported measurements. IRM example statistics derived from Koddenbrock et al. (2026), CC BY 4.0. See NOTICE.txt.",
),
"es": (
    "¿Qué anchura debo usar para detectar las fibras?",
    "Empiece con una imagen. Seleccione el canal con fibras brillantes y la longitud mínima pertinente para su pregunta. IdentifyFibers estima el intervalo de anchuras.",
    "Instalar y probar", "Revisar un volumen", "Revisar un CSV",
    "1. Ejecute el ejemplo 2D",
    """1. Extraiga el ZIP completo. En **Preferences → Plugins Directory** elija `active_plugins`. Guarde versiones antiguas en otra carpeta y reinicie CellProfiler.
2. Abra `examples/QuickStart/2D/Run.cppipe` y añada solo `2D/input/Field.tif` de `QuickStart` en **Images**.
3. Active el icono del ojo en **IdentifyFibers**, entre en **Test Mode** y pulse **Step** hasta ver las tres fibras. Mantenga **Parameter setup → Estimate per image**.
4. Para exportar, elija una carpeta de salida vacía, salga del modo de prueba y pulse **Analyze Images**.""",
    "2. Compruebe dónde se midieron las anchuras",
    """Abra `Preview.cppipe` con la misma imagen para inspeccionar los perfiles antes del trazado. Cada círculo marca una sección transversal. La mediana resume la anchura aparente a media altura (FWHM). El desenfoque óptico y los haces afectan a esta medida.""",
    "3 fibras, 57 perfiles. La mediana de 7,24 px orientó el intervalo de 1 a 13 px. La vista previa es opcional.",
    "3. Elija qué mantener en todo el lote",
    """**Para explorar** elija **Estimate per image**. Para comparar tratamientos, inspeccione campos de cada grupo. Revise haces, cruces y extremos tenues.

**Para mantener un intervalo común** ejecute **IdentifyFibers** con la estimación en **Test Mode**. Tras una estimación válida, seleccione de nuevo el módulo, pulse **Fix last estimate** y guarde otra copia del pipeline. Los umbrales automáticos siguen siendo adaptativos.

**Para usar otra imagen** elija **Estimate from reference** y proporcione un campo independiente con el mismo muestreo en cada ciclo. Una referencia insuficiente detiene el procesamiento. Para recortes pequeños o haces densos revise el intervalo con cuidado. Considere **Fixed widths**.""",
    "4. Revise las distancias en 3D",
    """Pruebe `examples/QuickStart/3D/Run.cppipe` solo con `3D/input/Field.ome.tif`. Debería ver dos fibras. Este ejemplo usa X = 0,50 µm, Y = 0,25 µm y Z = 0,80 µm. Para sus imágenes, use los datos de adquisición y active **Process as 3D?** en **NamesAndTypes**. La calculadora empieza con píxeles cuadrados.""",
    "5. Examine los campos antes de compararlos",
    "Los 57 puntos de muestreo en tres fibras simuladas y la mediana del gráfico.",
    "El plugin funciona en CellProfiler. Esta página local solo lee medidas exportadas. Datos del ejemplo IRM derivados de Koddenbrock et al. (2026), CC BY 4.0. Consulte NOTICE.txt.",
)}


def inline(path, mime):
    return 'data:'+mime+';base64,'+b64encode(path.read_bytes()).decode('ascii')


def create(labels, md, batch, spacing):
    doc = ROOT/'docs'
    picture = inline(doc/'assets/preview2d.png', 'image/png')
    csv = inline(doc/'assets/irm-survey.csv', 'text/csv')
    parts = []
    for lang, t in COPY.items():
        l=labels[lang]
        area=batch(l).replace('href="assets/irm-survey.csv"',f'href="{csv}"').replace(
            '<a download ', '<a download="irm-survey.csv" ')
        parts.append(f"""<template id="content-{lang}"><article>
<div class="kicker">CellProfiler 4.2.8 · {l['home']}</div>
<h1>{t[0]}</h1><p class="intro">{t[1]}</p>
<div class="actions"><a href="#try" class="button primary">{t[2]}</a>
<a class="button" href="#cal">{t[3]}</a><a class="button" href="#overview">{t[4]}</a></div>
<h2 id="try">{t[5]}</h2>{md.render(t[6])}
<h2>{t[7]}</h2>{md.render(t[8])}<figure><img class="sample" alt="{t[15]}"><figcaption>{t[9]}</figcaption></figure>
<h2>{t[10]}</h2>{md.render(t[11])}<h2 id="cal">{t[12]}</h2>{md.render(t[13])}{spacing(l)}
<h2 id="overview">{t[14]}</h2>{area}<p class="note">{t[16]}</p></article></template>""")
    menu=''.join(f'<a href="#{k}" lang="{k}" data-id="{k}">{escape(v["language"])}</a>' for k,v in labels.items())
    style=(doc/'guide.css').read_text('utf8')
    guide=(doc/'guide.js').read_text('utf8')
    reader=(doc/'survey.js').read_text('utf8')
    body="""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>IdentifyFibers """+VERSION+""" · QuickStart</title>
<style>"""+style+"""
main{max-width:850px;margin:4vh auto 10vh}
header>div{max-width:1100px}
article{background:white;border:1px solid var(--border);border-radius:14px;padding:clamp(16px,4vw,48px);overflow-wrap:anywhere}
.intro{font-size:1.12rem}figure{margin:1em 0}figcaption,.note{font-size:.92rem;color:var(--sub)}
article h1{font-size:clamp(1.8rem,4.4vw,2.65rem)}
.sample{max-width:100%;border-radius:10px;border:1px solid var(--border)}
#survey{border-top:0;padding-top:0;margin-top:0}#survey-title{display:none}
@media(max-width:600px){main{margin:14px auto}.actions{gap:8px}article{font-size:1rem}.actions .button{font-size:.9rem;padding:.45rem .75rem}}
</style></head><body><header><div><a class="logo" href="#">IdentifyFibers <b>v"""+VERSION+"""</b></a>
<nav>"""+menu+"""</nav></div></header>
<main><noscript>INSTALL.txt · examples/QuickStart/README.md</noscript></main>
"""+"".join(parts)+"""
<script>
'use strict';
function initialize() {
""" + guide + "\n" + reader + """
}
const page=document.querySelector("main");
const menu=document.querySelectorAll('nav a');
function switchTo(lang) {
  page.replaceChildren(document.getElementById("content-"+lang).content.cloneNode(true));
  document.documentElement.lang=lang;
  page.querySelector(".sample").src='"""+picture+"""';
  for (const a of menu) {
    if (a.dataset.id===lang) a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  }
  initialize();
}
for (const a of menu) a.onclick=e=>{e.preventDefault();switchTo(a.dataset.id);};
const wanted=navigator.language.toLowerCase().split('-')[0];
switchTo(wanted==='pt'?'pt-BR':wanted==='es'?'es':'en');
</script></body></html>
"""
    (ROOT/'Start.html').write_bytes(body.encode("utf8"))
