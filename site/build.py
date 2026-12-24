from pathlib import Path
import re, html, shutil, sys
from urllib.parse import quote
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT/'_site'
BASE='https://github.com/iromna/incy-settings/blob/main/'
URL='https://iromna.github.io/incy-settings/'

DOWNLOAD_ICON='<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/></svg>'

def esc(s): return html.escape(s, quote=True)
def inline(s):
    tokens=[]
    def hold(v):
        tokens.append(v); return f'\x00{len(tokens)-1}\x00'
    s=re.sub(r'`([^`]+)`',lambda m:hold('<code>'+esc(m[1])+'</code>'),s)
    s=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',lambda m:hold('<a href="'+esc(m[2] if m[2].startswith(('https://','#')) else BASE+m[2])+'">'+esc(m[1]).replace('&amp;nbsp;','&nbsp;')+'</a>'),s)
    s=re.sub(r'<strong><ins>([^<>]+)</ins></strong>',lambda m:hold('<strong><u>'+esc(m[1])+'</u></strong>'),s)
    s=s.replace('<strong>.txt</strong>',hold('<strong>.txt</strong>'))
    s=esc(s).replace('&amp;nbsp;','&nbsp;')
    s=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',s)
    return re.sub(r'\x00(\d+)\x00',lambda m:tokens[int(m[1])],s)
def slug(s): return re.sub(r'[^\w\s-]','',s.lower()).replace(' ','-')
def imports(file):
    data=(ROOT/'routing'/file).read_text(encoding='utf-8'); result={}
    for name,link in re.findall(r'^## (.+)\s*\n```text\s*\n(incy://[^\s]+)\s*\n```',data,re.M): result[name]=link
    if len(result)!=3: raise ValueError(f'Unexpected profiles in {file}')
    return result

def build():
    auto,once=imports('autoupdate.md'),imports('one-time.md')
    text=(ROOT/'README.md').read_text(encoding='utf-8').split('## TL;DR',1)[1].split('\n---\n',1)[0]
    lines=('## TL;DR'+text).splitlines(); parts=[]; i=0
    while i<len(lines):
        line=lines[i]; i+=1
        if not line.strip(): continue
        if line.startswith('#'):
            h,name=line.split(' ',1); level=len(h); parts.append(f'<h{level} id="{esc(slug(name))}">{esc(name)}</h{level}>'); continue
        if line.startswith('|'):
            headers=[x.strip() for x in line.strip('|').split('|')]; i+=1; rows=[]
            while i<len(lines) and lines[i].startswith('|'):
                rows.append([x.strip() for x in lines[i].strip('|').split('|')]); i+=1
            if headers[0]=='Профиль':
                parts.append('<div class="profiles">')
                for name,install,desc in rows:
                    title=re.search(r'\[([^]]+)\]',name)[1]
                    buttons=[]
                    for label,link in [('Автообновление',auto[title]),('Разовый импорт',once[title])]:
                        buttons.append(f'<div class="install"><a class="button" href="{esc(link)}">{DOWNLOAD_ICON}{label}</a><button type="button" data-copy="{esc(link)}" aria-label="Копировать ссылку: {label}, {esc(title)}">Копировать</button></div>')
                    parts.append(f'<article class="profile"><h3>{inline(name)}</h3><p>{inline(desc)}</p><div class="actions">'+''.join(buttons)+'</div></article>')
                parts.append('</div>')
            else:
                kind='backups' if headers[0].startswith('Устройство') else 'updates' if headers[0]=='Что обновляется' else 'dns'
                if kind=='backups': headers[0]='Устройство'
                parts.append(f'<div class="table-wrap {kind}"><table><thead><tr>'+''.join('<th scope="col">'+inline(x)+'</th>' for x in headers)+'</tr></thead><tbody>')
                for row in rows:
                    cells=[]
                    for j,x in enumerate(row):
                        v=inline(x)
                        if headers[0].startswith('Устройство') and j==0:
                            filename=re.search(r'backup/([^)]*)',x)[1]; v+=f'<a class="download" href="backup/{esc(filename)}" download>{DOWNLOAD_ICON}Скачать JSON</a>'
                        cells.append(f'<td data-label="{esc(headers[j])}">{v}</td>')
                    parts.append('<tr>'+''.join(cells)+'</tr>')
                parts.append('</tbody></table></div>')
            continue
        if re.match(r'^\d+\. ',line):
            items=[line];
            while i<len(lines) and re.match(r'^\d+\. ',lines[i]): items.append(lines[i]); i+=1
            parts.append('<ol>'+''.join('<li>'+inline(re.sub(r'^\d+\. ','',x))+'</li>' for x in items)+'</ol>'); continue
        if line.startswith('- '):
            items=[line]
            while i<len(lines) and lines[i].startswith('- '): items.append(lines[i]); i+=1
            parts.append('<ul>'+''.join('<li>'+inline(x[2:])+'</li>' for x in items)+'</ul>'); continue
        parts.append('<p>'+inline(line)+'</p>')
    body='\n'.join(parts).replace('Выбрать способ установки в таблице, скопировать всю строку, начинающуюся с <code>incy://</code>, вставить её в адресную строку браузера и разрешить открытие INCY.','Выбрать способ установки и разрешить открытие INCY. Если приложение не открылось, скопировать ссылку кнопкой «Копировать» и вставить её в адресную строку браузера.').replace('Для скачивания достаточно открыть нужный файл на GitHub и нажать <strong>Download raw file</strong>.','Для скачивания достаточно нажать «Скачать JSON».')
    body=body.replace(BASE+'routing/autoupdate.md#всё-кроме-рф','#профили-маршрутизации')
    template=(ROOT/'site/index.html').read_text(encoding='utf-8'); OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'index.html').write_text(template.replace('{{CONTENT}}',body),encoding='utf-8')
    for f in ('style.css','script.js','favicon.svg','sitemap.xml','social-preview.webp'): shutil.copyfile(ROOT/'site'/f,OUT/f)
    (OUT/'.nojekyll').touch(); (OUT/'backup').mkdir(exist_ok=True)
    for f in ('desktop.json','mobile.json'): shutil.copyfile(ROOT/'backup'/f,OUT/'backup'/f)
    print(f'Site generated: {OUT}')
if __name__=='__main__': build()
