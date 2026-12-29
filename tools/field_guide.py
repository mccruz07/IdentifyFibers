"""Build the trilingual manual after the flat RC pages. No network access.

Rendered HTML and Markdown come from the same eight chapters. Published
permalinks, including the earlier #topicN anchors, are kept separately.
See CONTRIBUTING.md for the build command.
"""
import html
import json
from pathlib import Path
import re
import shutil
from urllib.parse import unquote, urlsplit

from release_archives import ROOT, VERSION, FILE

D = ROOT / "docs"
ASSETS = D / "if-docs"
LANG = {"pt": "pt-BR", "es": "es", "en": "en"}
NAV = ("home", "start", "preanalysis", "2d", "compare", "3d", "masks",
       "troubleshoot", "metrics", "orientation", "methods", "cite")
TOPIC = {1:"start",2:"2d",3:"3d",4:"masks",5:"troubleshoot",6:"metrics",7:"orientation",8:"methods"}
# Preserve section links used before the survey was introduced.
ALIASES = {"start":[0], "2d":[0,1], "3d":[0,1], "troubleshoot":[1],
           "metrics":[2], "methods":[1,2,3], "cite":[0]}
UI = json.loads((ROOT / "tools/guide_i18n.json").read_text("utf-8"))
ICONS = json.loads((ROOT / "tools/guide_icons.json").read_text("utf-8"))
LABELS = json.loads((ROOT / "tools/site_labels.json").read_text("utf-8"))
LOGO = (ASSETS/"logo.svg").read_text("utf-8").strip()
E = html.escape
GH = 'https://github.com/mccruz07/IdentifyFibers'
WEB = 'https://mccruz07.github.io/IdentifyFibers/'
suffix = {"pt":"português","es":"español","en":"english"}


def out(path, body):
    p = D / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes((body.rstrip()+"\n").encode("utf-8"))


def route(l, key):
    return l + "/" + (key + "/" if key != "home" else "")


def icon(key):
    return ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">'
            '<path d="'+ICONS[key]+'"/></svg>')


def plain(body):
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',body)).split())


def chapters(l):
    """Assemble topics without hardcoding translated titles or line numbers."""
    text=(D/("manual."+LANG[l]+".md")).read_text("utf-8")
    chunks=re.split(r'(?m)^## ',text)
    assert len(chunks)==9
    split={n:re.split(r'(?m)(?=^### )',body) for n,body in enumerate(chunks[1:],1)}
    assert [len(split[k]) for k in split]==[4,6,4,3,4,4,1,7]
    topics={TOPIC[i]:"## "+''.join(s) for i,s in split.items()}
    t=UI[l]
    def heading(key):
        return "## "+t["pages"][NAV.index(key)]+"\n\n"
    topics["home"]=heading("home")+chunks[0].split("\n\n",2)[2].rsplit('\n\n',2)[0].strip()+"\n\n"
    # The field comparison uses a separate TIFF, not the three-fiber phantom.
    topics["compare"]=split[2][3].replace("### ","## ",1)
    topics["2d"]="## "+''.join(split[2][:3]+split[2][4:])
    topics["cite"]=split[8][5].replace("### ","## ",1)+split[8][6]
    topics["methods"]="## "+''.join(split[8][:5])
    # The compatibility check and screenshot stay with the installation guide.
    mark=split[1][2].index("[Fiber2D_demo]")
    at=split[1][2].rindex('\n\n',0,mark)
    topics["start"]="## "+split[1][0]+split[1][2][at+2:]+split[1][3]
    topics["preanalysis"]=(heading("preanalysis")+t["pretext"]+"\n\n"+split[1][1]+
        split[1][2][:at]+"\n\n"+t["warnRange"].replace("FiberSetup_Fallback","`FiberSetup_Fallback`").replace("Image.csv","`Image.csv`")+
        "\n\n### "+t["more3d"]+"\n\n"+ t["stackbody"]+
        "\n\n[Preview.cppipe](../examples/QuickStart/3D/Preview.cppipe) · [Field.ome.tif](../examples/QuickStart/3D/input/Field.ome.tif)\n\n"+
        "!["+t["more3d"]+"](assets/preview3d.png)\n")
    # Keep a specific link back to the short optional preview in the first chapter.
    topics["start"]=topics["start"].replace("\n\n"+split[1][2][at+2:],
        "\n\n**[EstimateFiberWidths · "+t["preview"]+"](guide:preanalysis)**\n\n"+split[1][2][at+2:])
    topics["2d"]=topics["2d"].replace("\n\n### ","\n\n**["+t["compare"]+"](guide:compare)**\n\n### ",1)
    topics["methods"]+="\n\n**["+t["pages"][-1]+"](guide:cite)**\n"
    topics["compare"]+="\n\n### "+t["pilot"]+"\n\n"+t["noteIRM"]+"\n\n**["+t["jumpIRM"]+"](assets/Compare.html)**\n"
    topics["cite"]+="\n\n### "+t["repro"]+"\n\n"+t["rec"]+"\n"
    return topics


def render(l, topics, renderer):
    docs={}
    for k, body in topics.items():
        body=body.replace('](guide:','](https://guide.invalid/')
        h=renderer(body,D/("manual."+LANG[l]+".md"),LANG[l],1)
        h=h.replace('href="https://guide.invalid/','href="guide:')
        title,rest=h.split('</h1>',1)
        head=re.match(r'<h1 id="([^"]+)">(.+)$',title)
        assert head,(l,k,title)
        ident,name=head.groups()
        rest=rest.replace('<div class="scroll"','<div class="table"')
        rest=rest.replace('<h2 id="','<h2 class="subhead" id="')
        # Alias targets for shared public links such as /pt/3d/#topic0.
        index=[0]
        def alias(m):
            n=index[0]
            index[0]+=1
            prior=ALIASES.get(k,[])
            anchor=('<span id="topic%d" class="old-anchor"></span>'%prior.index(n)) if n in prior else ''
            return m.group(0)+anchor
        rest=re.sub(r'<h2 class="subhead" id="[^"]+">',alias,rest)
        docs[k]=(ident,re.sub(r'^\d+\. ','',name),rest)
    return docs


def wiki(l,topics):
    t=UI[l]
    for k,key in enumerate(NAV):
        alt=' · '.join(('**'+j.upper()+'**') if j==l else '['+j.upper()+']('+j+'-'+key+'.md)' for j in LANG)
        links='['+t['pages'][0]+']('+l+'-home.md) · ['+t['guideTitle']+']('+WEB+route(l,key)+')'
        title,body=topics[key].split('\n',1)
        title=re.sub(r'^## (?:\d+\. )?', '# ',title)
        body=re.sub(r'\]\(guide:(\w+)\)',r']('+l+r'-\1.md)',body)
        def local(m):
            link=m.group(1)
            if link.startswith(('https:', 'http:', '#',l+'-')):return m.group(0)
            return '](../'+link+')'
        body=re.sub(r'\]\(([^)]+)\)',local,body)
        if key=="home":
            body+="\n\n"+'\n'.join('- ['+t['pages'][i]+']('+l+'-'+x+'.md)' for i,x in enumerate(NAV) if i)
        if key in ("home","start"):
            links+=' · ['+t['download']+'](../downloads/'+FILE+')'
        if key=="compare":body+='\n\n['+t['compare']+']('+WEB+route(l,key)+')'
        if key=="metrics":body+='\n\n['+t['csv']+']('+WEB+route(l,key)+'#survey)'
        after=(k+1)%len(NAV)
        out('wiki/'+l+'-'+key+'.md',title+'\n\n'+alt+'\n\n'+links+'\n\n'+body.strip()+'\n\n'+
            '---\n\n['+t['pages'][k-1]+']('+l+'-'+NAV[k-1]+'.md) · ['+t['pages'][after]+' →]('+l+'-'+NAV[after]+'.md)\n')


def index_data(l, docs):
    records=[]
    for n,k in enumerate(NAV):
        ident,title,body=docs[k]
        parts=re.split(r'<h2 class="subhead" id="([^"]+)">',body)
        label=UI[l]['pages'][n]
        if k=="home": title=UI[l]['lead']
        records.append([k,'',label,title+' '+plain(parts[0])])
        for i in range(1,len(parts),2):
            heading,content=parts[i+1].split("</h2>",1)
            records.append([k,parts[i],plain(heading),plain(content)])
        if k=='metrics':records.append([k,"survey",UI[l]["csv"],"Image.csv FiberSetup_Fallback FiberSurvey_Supported FWHM"])
    return records


def page(l, key, docs, prefix, spacing, batch):
    t=UI[l]
    f=LABELS[LANG[l]]
    n=NAV.index(key)
    def url(topic,language=l):
        return prefix+route(language,topic)+'index.html'
    def resource(path):
        return prefix+path
    def localize(m):
        a,b=m.groups()
        if b.startswith(('https://','http://','#','mailto:')):return m.group()
        if b.startswith('guide:'):
            b=url(b[6:])
        elif re.match(r'^(?:pt-BR|es|en)-\d+\.html',b):
            u=urlsplit(b)
            dest=next((k for k,(ident,h,body) in docs.items()
                       if u.fragment and (ident==unquote(u.fragment) or 'id="'+unquote(u.fragment)+'"' in body)),None)
            dest=dest or TOPIC[int(u.path.split('-')[-1].split('.')[0])]
            b=url(dest)+('#'+u.fragment if u.fragment else '')
        else:
            b=resource(b)
        return a+'="'+b+'"'
    def link(topic,label):
        return '<a href="'+url(topic)+'">'+E(label)+'</a>'
    def download(path,label):
        return '<a href="'+resource(path)+'" download>'+E(label)+'</a>'
    def cite():
        return (f'<a href="{resource("read-VALIDATION.html")}#{suffix[l]}">{t["confidence"]}</a>'+
         f'<a href="{resource("read-RELATORIO.html")}">{t["reportLabel"]}</a>'+
         download('files/CITATION.cff','CITATION.cff')+f'<a href="{resource("files/NOTICE.txt")}">{f["attribution"]}</a>'+
         f'<a href="{resource("files/LICENSE.txt")}">BSD-3-Clause</a><a href="{resource("files/LICENSE_FIRE.txt")}">FIRE</a>')
    def button(topic,desc,style):
        return f'<a class="btn {style}" href="{url(topic)}">{icon(topic)}{E(desc)}</a>'
    def installer():
        return f'<a class="btn install" download href="{resource("downloads/"+FILE)}">{icon("download")}{t["download"]}</a>'
    langs=''.join('<a href="'+url(key,j)+'" hreflang="'+LANG[j]+'" lang="'+LANG[j]+'" title="'+LABELS[LANG[j]]['language']+'"'+
                  (' aria-current="page"' if j==l else '')+'>'+j.upper()+'</a>' for j in LANG)
    alternates=''.join(f'<link rel="alternate" hreflang="{LANG[j]}" href="{url(key,j)}">' for j in LANG)
    sidebar=''
    headers=dict(zip([0,3,8,10],t['sections'].split(',')))
    for i,slug in enumerate(NAV):
        if i in headers:sidebar+='<h2>'+headers[i]+'</h2>'
        sidebar+='<a href="'+url(slug)+'"'+(' aria-current="page"' if slug==key else '')+'>'+icon(slug)+E(t['pages'][i])+'</a>\n'
    sidebar+=f'<footer><a href="{GH}" class="github">{icon("github")}{t["repo"]}</a>CellProfiler 4.2.8</footer>'
    ident,title,source=docs[key]
    body=re.sub(r'(href|src)="([^"]+)"',localize,source)
    js=''.join(f'<script src="{resource(s)}" defer></script>' for s in (
            ['if-docs/content.js','if-docs/search-'+l+'.js']+
            (['if-docs/traces.js'] if key in ('home','compare') else [])+
            (['survey.js'] if key=='metrics' else [])+['if-docs/manual.js']))
    viewer=(f'<div class="viewer" id="viewer"><div class="cap"><h2>{t["compare"]}</h2>'
        '<div class="tabs" role="group" aria-label="'+E(t['compare'])+'">'+
        ''.join(f'<button data-mode="{i}" aria-pressed="false">{m}</button>' for i,m in
                enumerate(('Otsu','Directional hysteresis','Ridge hysteresis')))+
        '</div></div><div class="frame"><div class="scope" id="split-view"></div><div class="meta" aria-live="polite"></div></div>'+
        f'<div class="foot"><span>{t["tip"]}</span>'+
        (link("compare",t["explain"]+" →") if key=="home" else '<a href="#annotated">'+t["pilot"]+' ↓</a>')+
        '</div></div>')
    if key=='home':
        cards=''
        for name,slug in [('try','start'),('width','preanalysis'),('stack','3d'),('dim','2d'),('error','troubleshoot'),
                          ('csv','metrics'),('pilot','compare'),('report','cite'),('orientation','orientation')]:
            label,sub=(t['pages'][9],t['fft']) if name=='orientation' else (t[name],t[name+'d'])
            dest=url(slug)+('#annotated' if name=='pilot' else '#survey' if name=='csv' else '')
            cards+=f'<a class="card" href="{dest}"><span>{icon(slug)}</span><span><b>{E(label)}</b><small>{E(sub)}</small></span></a>'
        content=f'''<div class="inner">
<div class="key">IdentifyFibers / {t["guideTitle"]} <span class="version">{VERSION}</span></div>
<div class="row"><h1 id="{ident}">{E(t["lead"])}</h1>{button("start",t["pages"][1],"primary")}</div>
<p class="sub">{E(t["subtitle"])}</p>
<div class="start-links">{installer()}<a href="{url("preanalysis")}">{icon("preanalysis")}{t["width"]}</a>
<a href="{url("metrics")}#survey">{icon("metrics")}{t["csv"]}</a></div>
{viewer}
<noscript><img class="fallback" src="{resource("assets/compare.png")}" alt="{t["compare"]}"><p>{link("compare",t["compare"])}</p></noscript>
<h2>{t["tasks"]}</h2><div class="grid">{cards}</div>
<section class="before"><h2>{t["before"]}</h2>{body}</section>
<div class="reference">{cite()}</div></div>'''
    else:
        if key=='start':
            body=f'<div class="toplinks">{installer()} {link("preanalysis",t["width"])}</div>'+body
        if key=='compare':
            body=(viewer+f'<p class="caption"><b>2B_D9_ROI2</b> · {t["context"]}</p>'+body)
            body=body.replace('<h2 class="subhead"', '<div id="annotated" class="old-anchor"></div><h2 class="subhead"',1)
        if key=='metrics':
            body=re.sub(r'(<div class="table" tabindex="0"><table>\s*<thead>\s*<tr>\s*<th>[^<]+</th>\s*<th>[^<]*2D[^<]*</th>)',
                    '<h2 class="subhead" id="columns">'+t['find']+'</h2><div id="column-filter"></div>'+r'\1',body)
            if 'id="column-filter"' not in body: raise ValueError("No measurement table for "+l)
            panel=re.sub(r'(href|src)="([^"]+)"',localize,batch(f))
            body=panel+body
        if key=='3d':
            body=spacing(f).replace('class="box"','class="calc"').replace('</form>','<button type="reset">'+t['reset']+'</button></form>')+body
        if key=='preanalysis':
            body+=f'<p><a href="{url("metrics")}#survey">{t["csv"]} →</a></p>'
        if key=='cite':
            body+='<div class="reference">'+cite()+'</div>'
        def move(i,txt):
            return '<a href="'+url(NAV[i])+'"><small>'+txt+'</small>'+E(t['pages'][i])+'</a>'
        content=f'''<div class="inner article">
<div class="crumb">{link("home", t["guideTitle"])}<div>
<button id="copyurl" title="{E(t["copyLink"])}" aria-label="{E(t["copyLink"])}">{icon("link")}<span>{t["copyLink"]}</span></button>
<button id="print" class="icon" title="{E(t["print"])}" aria-label="{E(t["print"])}">{icon("print")}</button></div></div>
<h1 id="{ident}">{title}</h1>
<section class="chapter">{body}</section>
<div class="jump">{move(n-1,"← "+t["back"])}{move((n+1)%len(NAV),t["next"]+" →")}</div></div>'''
    description=E(t['subtitle'] if not n else plain(source)[:185])
    return f'''<!doctype html>
<html lang="{LANG[l]}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(t["pages"][n])} · IdentifyFibers {VERSION}</title>
<meta name="description" content="{description}">
<link rel="stylesheet" href="{resource("if-docs/manual.css")}"><link rel="icon" href="{resource("if-docs/logo.svg")}">
{alternates}
<noscript><style>#burger,#theme,#search,.crumb button,.viewer,.survey,.calc{{display:none}} @media(max-width:980px){{aside#side{{position:static;width:100%;transform:none;padding:8px}}nav{{display:flex;flex-direction:row;flex-wrap:wrap}}nav h2,nav footer{{display:none}}}}</style></noscript>
{js}</head><body data-root="{prefix}" data-language="{l}" data-topic="{key}">
<a class="skip" href="#main">{t["jump"]}</a>
<header><button id="burger" class="icon" aria-label="{E(t["menu"])}" aria-controls="side" aria-expanded="false">{icon("menu")}</button>
<a id="brand" href="{url("home")}">{LOGO}IdentifyFibers<span title="{E(t["label"])}">{VERSION}</span></a>
<div class="utilities"><button id="search" aria-label="{E(t["search"])}" aria-haspopup="dialog">{icon("search")}<span>{t["search"]}</span><kbd>Ctrl K</kbd></button>
<div id="lang">{langs}</div><button id="theme" class="icon" aria-label="{E(t["night"])}">{icon("moon")}</button></div></header>
<div id="veil" hidden></div><aside id="side"><nav aria-label="{E(t["guideTitle"])}">{sidebar}</nav></aside>
<main id="main" tabindex="-1"><noscript><p>{t["nojs"]}</p></noscript>{content}</main>
<dialog id="finder" aria-label="{E(t["search"])}"><form method="dialog">{icon("search")}<input type="search" id="ask" autocomplete="off" aria-label="{E(t["search"])}" placeholder="{E(t["search"])}">
<button class="icon" id="quit" aria-label="{E(t["close"])}">{icon("close")}</button></form><div id="hits"></div></dialog>
<dialog id="light" aria-label="{E(t["more"])}"><div class="lbar"><button id="resize"></button><button class="icon" id="close" aria-label="{E(t["close"])}">{icon("close")}</button></div><div id="stage"></div></dialog>
<div role="status" id="toast"></div>
</body></html>'''


def build(renderer,spacing,batch):
    out('if-docs/content.js','const manual='+json.dumps(dict(slugs=NAV,ui=UI,icons=ICONS),ensure_ascii=False)+';')
    for l in LANG:
        topics=chapters(l)
        pages=render(l,topics,renderer)
        wiki(l,topics)
        out('if-docs/search-'+l+'.js','const searchRows='+json.dumps(index_data(l,pages),ensure_ascii=False)+';')
        for key in NAV:
            out(route(l,key)+'index.html',page(l,key,pages,'../' if key=='home' else '../../',spacing,batch))
        name='index'+('' if l=='en' else '.'+LANG[l])+'.html'
        out(name,page(l,'home',pages,'',spacing,batch))
        # Flat links from the first RC still work with and without JavaScript.
        for i, key in TOPIC.items():
            dest=D/(LANG[l]+'-'+str(i)+'.html')
            current=dest.read_text(encoding='utf8')
            anchors={a:k for k,(ident,h,s) in pages.items() for a in [ident]+re.findall(r' id="([^"]+)"',s)}
            redirect={h:route(l,k) for h,k in anchors.items()
                      if k!=key and not re.fullmatch(r'topic\d+',h)}
            data=E(json.dumps(redirect,ensure_ascii=False))
            block=f'<script src="if-docs/legacy.js" data-route="{route(l,key)}" data-anchors="{data}"></script>'
            out(dest,current.replace('</head>',block+'</head>',1))
    out('wiki/Home.md','# IdentifyFibers '+VERSION+'\n\n'+'\n\n'.join(
        f'## [{LABELS[LANG[l]]["language"]}]({l}-home.md)\n\n'+
        ' · '.join('['+UI[l]['pages'][i]+']('+l+'-'+k+'.md)' for i,k in enumerate(NAV))
        for l in LANG))
    for name in ('2B_D9_ROI2.tif','fiber_phantom.ome.tif','gel_sources.json','phantom_views.png',
                 'LICENSE.txt','LICENSE_FIRE.txt','NOTICE.txt','compare.png','representative.png',
                 'geometry.en.svg','geometry.pt-BR.svg','geometry.es.svg'):
        candidates=(D/'assets'/name,D/'files'/name,ROOT/'tests/fixtures'/name,ROOT/'demo'/name,ROOT/name)
        shutil.copyfile(next(p for p in candidates if p.is_file()),ASSETS/name)
    # Keep the supplemental materials self-contained on a /docs-only host.
    for example in ('Checks', 'QuickStart'):
        name = 'examples/' + example + '/README.md'
        text = (ROOT/name).read_text('utf-8')
        out('files/'+name, text.replace('](../../docs/manual.', '](../../../manual.'))
    validation = (ROOT/'VALIDATION.md').read_text('utf-8')
    out('if-docs/VALIDATION.md', validation.replace('](examples/', '](../files/examples/').replace(
        '](demo/', '](../files/demo/'))
    for file in (ROOT/'demo').glob('*.cppipe'):
        shutil.copyfile(file,ASSETS/file.name)
