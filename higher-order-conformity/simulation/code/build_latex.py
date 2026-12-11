"""Generate native LaTeX equations, floats, tables, references and source figures."""
from pathlib import Path
import json,re,shutil
from docx import Document
from store import ROOT

OUT=ROOT/'latex'
AUTHORS={'Kahle':'Kahle','Schawe 和 Hernández':'Schawe','Noonan 和 Lambiotte':'Noonan','Almaatouq':'Almaatouq','Becker':'Becker','Boyd 和 Richerson':'Boyd','Denton':'Denton',
         'Golub 和 Jackson':'Golub','Heinrich Mora':'HeinrichMora','Hickok':'Hickok','Iacopini':'Iacopini',
         'Lorenz':'Lorenz','Mastrandrea':'Mastrandrea','Navajas':'Navajas','Neuhäuser':'Neuhauser','Vanhems':'Vanhems'}
LITERATURE_MAP=ROOT/'reference_revision_20261210/citation_map.json'
if LITERATURE_MAP.exists():AUTHORS.update(json.loads(LITERATURE_MAP.read_text()))
GREEK={'λ':r'\lambda','η':r'\eta','γ':r'\gamma','β':r'\beta','μ':r'\mu','µ':r'\mu','θ':r'\theta',
       'δ':r'\delta','σ':r'\sigma','Λ':r'\Lambda','Δ':r'\Delta','κ':r'\kappa','π':r'\pi','Γ':r'\Gamma'}
SUB=dict(zip('₀₁₂₃₄₅₆₇₈₉ᵢⱼᵣₑₕₗₛₜ','0123456789ijrehlst'))
SUP=dict(zip('⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺','0123456789-+'))

def text(t):
    keep=[]
    def hold(s):
        if s.startswith(r'\(') and s.endswith(r'\)'):s=r'\allowbreak{}'+s+r'\allowbreak{}'
        keep.append(s);return f'ZZZPLACEHOLDER{len(keep)-1}ZZZ'
    # Existing author-year citations become BibTeX/natbib citations.
    def parent(m):
        content=m.group(1);keys=[]
        for part in content.split('；'):
            found=None
            for author,key in AUTHORS.items():
                if re.match(re.escape(author)+r'(?: 等)?，',part.strip()):
                    years=re.findall(r'20\d{2}|19\d{2}',part)
                    if years:found=[key+y for y in years]
                    break
            if found is None:return m.group(0)
            keys.extend(found)
        note='[版本 7.1]' if '版本 7.1' in content else ''
        return hold(r'\citep'+note+'{'+','.join(keys)+'}')
    t=re.sub(r'（([^（）]{3,180})）',parent,t)
    for author,key in sorted(AUTHORS.items(),key=lambda v:-len(v[0])):
        pattern=re.escape(author)+r'(?: 等)?（((?:19|20)\d{2})）'
        t=re.sub(pattern,lambda m:hold(r'\citet{'+key+m.group(1)+'}'),t)
    # Numbered cross references are generated from the structured manuscript.
    t=re.sub(r'图\s*(S\d+)([a-f]?)',lambda m:hold('图~'+m.group(1)+m.group(2)),t)
    t=re.sub(r'图\s*([1-7])([a-f]?)',lambda m:hold(r'图~\ref{fig:'+m.group(1)+'}'+m.group(2)),t)
    t=re.sub(r'表\s*([1-5])',lambda m:hold(r'表~\ref{tab:'+m.group(1)+'}'),t)
    t=re.sub(r'式（(\d+)）',lambda m:hold('式~'+r'\eqref{eq:'+m.group(1)+'}' if int(m.group(1))<=15 else '式（'+m.group(1)+'）'),t)
    formulas={
      'A₀＝(m₀−θ)²−(c₀−θ)²':r'A_0=(m_0-\theta)^2-(c_0-\theta)^2',
      'ΔMSE＝δ²＋2(m₀−θ)δ':r'\Delta\mathrm{MSE}=\delta^2+2(m_0-\theta)\delta',
      'rσ＝σ知情/σ无信息':r'r_\sigma=\sigma_{\mathrm{informed}}/\sigma_{\mathrm{uninformed}}',
      'rσ＝σ知情/σ偏差':r'r_\sigma=\sigma_{\mathrm{informed}}/\sigma_{\mathrm{biased}}',
      'W＝∑ᵢwᵢzᵢ(0)':r'W=\sum_i w_i z_i(0)','xR':r'x_R','λG':r'\lambda_G','μe':r'\mu_e',
      'λ*ₑ＝λ₁＋cₑλ₂/2':r'\lambda_e^*=\lambda_1+c_e\lambda_2/2',
      'θfb':r'\theta_{\mathrm{fb}}','θfb＝0.5':r'\theta_{\mathrm{fb}}=0.5',
      'RMean−R模型＝−ΔR':r'R_{\mathrm{Mean}}-R_{\mathrm{model}}=-\Delta R','MSE₀':r'\mathrm{MSE}_0','ΔMSE':r'\Delta\mathrm{MSE}',
      'm(T)−m₀':r'm(T)-m_0','t≤2':r't\leq2','P*':r'\mathrm{P}^{*}',
      't½':r't_{1/2}', 'xℓ':r'x_\ell', 'N⁻¹∑ᵢ1{fᵢ＞0}':r'N^{-1}\sum_i\mathbf{1}\{f_i>0\}',
      'N⁻¹∑ᵢfᵢ＝3|F|/N':r'N^{-1}\sum_i f_i=3|F|/N',
      'N⁻¹Σᵢxᵢ':r'N^{-1}\sum_i x_i','N⁻¹∑ᵢxᵢ':r'N^{-1}\sum_i x_i',
      'μ∑ᵢ∈G(xR−xᵢ)/N':r'\mu\sum_{i\in G}(x_R-x_i)/N',
      'μΣᵢ∈G(xR−xᵢ)/N':r'\mu\sum_{i\in G}(x_R-x_i)/N',
      'vG＝|G|⁻¹Σᵢ∈G(xᵢ−g)²':r'v_G=|G|^{-1}\sum_{i\in G}(x_i-g)^2',
      'vG＝|G|⁻¹∑ᵢ∈G(xᵢ−g)²':r'v_G=|G|^{-1}\sum_{i\in G}(x_i-g)^2',
      'm̄G':r'\bar x_G','x̄可见':r'\bar x_{\mathrm{visible}}'}
    for a,b in sorted(formulas.items(),key=lambda v:-len(v[0])):t=t.replace(a,hold(r'\('+b+r'\)'))
    # Mathematical Unicode subscripts/superscripts use the same math font as equations.
    pattern=r'([A-Za-zλμθηγβδσκΛΔ])([₀₁₂₃₄₅₆₇₈₉ᵢⱼᵣₑₕₗₛₜ]+)([⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]*)'
    def sub(m):
        base=GREEK.get(m.group(1),m.group(1));bottom=''.join(SUB[c] for c in m.group(2))
        top=''.join(SUP.get(c,c) for c in m.group(3))
        return hold(r'\('+base+'_{'+bottom+'}'+('^{'+top+'}' if top else '')+r'\)')
    t=re.sub(pattern,sub,t)
    t=re.sub(r'(10)([⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+)',lambda m:hold(r'\(10^{'+''.join(SUP[c] for c in m.group(2))+'}'+r'\)'),t)
    t=re.sub(r'[λμµθηγβδσκΛΔπΓ]',lambda m:hold(r'\('+GREEK[m.group(0)]+r'\)'),t)
    t=t.replace('＜','<').replace('＞','>').replace('＝','=').replace('＋','+').replace('−',hold(r'\(-\)'))
    for char,cmd in {'≥':r'\(\geq\)','≤':r'\(\leq\)','∈':r'\(\in\)','∝':r'\(\propto\)','Σ':r'\(\Sigma\)',
                      '∑':r'\(\sum\)','×':r'\(\times\)','→':r'\(\to\)','²':r'\(^{2}\)','³':r'\(^{3}\)'}.items():
        t=t.replace(char,hold(cmd))
    t=''.join({'&':r'\&','%':r'\%','#':r'\#','_':r'\_','{':r'\{','}':r'\}','$':r'\$','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}.get(c,c) for c in t)
    t=t.replace('MATCH-A',r'MATCH-\allowbreak{}A').replace('MATCH-B',r'MATCH-\allowbreak{}B')
    t=t.replace('\n',r'\newline ')
    for punc in ['，','。','；','、','）',']']:t=t.replace(punc,punc+r'\allowbreak{} ')
    for i,v in enumerate(keep):t=t.replace(f'ZZZPLACEHOLDER{i}ZZZ',v)
    return t

def blocks_tex(blocks,si=False):
    lines=[];eq=0;table=0;fig=0
    for b in blocks:
        kind=b['kind']
        if kind in ['h1','h2']:
            t=b['text']
            if si and (t.startswith('补充材料：') or re.fullmatch(r'补充图 S\d+',t)):
                if t.startswith('补充图'):lines.append(r'\clearpage')
                continue
            if t in ['数据与代码可用性','参考文献']:
                if t=='数据与代码可用性':lines.append(r'\section*{数据与代码可用性}')
                continue
            if si:
                match=re.match(r'补充材料 ([ABC])\s*(.*)',t)
                if match:lines.append(r'\section*{补充材料 '+match.group(1)+r'\quad '+text(match.group(2))+'}')
                else:lines.append(r'\subsection*{'+text(t)+'}')
            else:
                title=re.sub(r'^\d+(?:\.\d+)?\s*','',t)
                # Section boundaries keep figures local; subsection barriers can
                # strand one paragraph on a page after a large figure/table.
                prefix=(r'\FloatBarrier'+'\n') if kind=='h1' else ''
                lines.append(prefix+('\\section{' if kind=='h1' else '\\subsection{')+text(title)+'}')
        elif kind=='p':lines.extend([text(b['text']),''])
        elif kind=='eq':
            eq+=1;key='S'+str(eq) if si else str(eq)
            lines.extend([r'\begin{equation}',b['latex'],r'\label{eq:'+key+'}',r'\end{equation}'])
        elif kind=='display':lines.extend([r'\[',b['latex'],r'\]'])
        elif kind=='figure':
            fig+=1;n=('S'+str(fig)) if si else str(fig)
            caption=re.sub(r'^图\s*S?\d+\s*','',b['caption'])
            lines.extend([r'\begin{figure}['+('H' if si else '!htbp')+']',r'\centering',
              r'\includegraphics[width=\linewidth]{'+b['name']+r'.pdf}',r'\caption{'+text(caption)+'}',r'\label{fig:'+n+'}',r'\end{figure}'])
        elif kind=='table':
            table+=1;n=('S'+str(table)) if si else str(table)
            caption=re.sub(r'^表\s*S?\d+\s*','',b['caption'])
            columns='@{}'+''.join(r'>{\raggedright\arraybackslash}p{\dimexpr'+str(w)+r'\linewidth-2\tabcolsep\relax}' for w in b['widths'])+'@{}'
            lines.extend([r'\begin{table}['+('H' if si else '!htbp')+']',r'\caption{'+text(caption)+'}',r'\label{tab:'+n+'}',r'\centering\small',r'\renewcommand{\arraystretch}{1.22}',r'\begin{tabular}{'+columns+'}',r'\toprule',
                          ' & '.join(r'\textbf{'+text(v)+'}' for v in b['headers'])+r' \\',r'\midrule'])
            def cell(v):
                value=text(str(v)).strip()
                # A leading discretionary break in a p-column can create an
                # empty first line before a mathematical symbol.
                value=re.sub(r'^(?:\\allowbreak\{\})+', '', value)
                return value
            for row in b['rows']:lines.append(' & '.join(cell(v) for v in row)+r' \\')
            lines.extend([r'\bottomrule',r'\end{tabular}',r'\end{table}'])
    return '\n'.join(lines)+'\n'

def main():
    OUT.mkdir(exist_ok=True);(OUT/'figures').mkdir(exist_ok=True)
    src=ROOT/'manuscript/source';front=Document(src/'frontmatter.docx')
    body=json.loads((src/'sections.json').read_text());si=json.loads((src/'si_sections.json').read_text())
    for b in body+si:
        if b['kind']=='figure':shutil.copyfile(ROOT/'figures'/(b['name']+'.pdf'),OUT/'figures'/(b['name']+'.pdf'))
    title=front.paragraphs[0].text;english=front.paragraphs[1].text
    header=[r'\documentclass[11pt,a4paper]{article}',r'\input{preamble.tex}',r'\begin{document}',r'\thispagestyle{plain}',r'\begin{center}',
      r'{\sffamily\bfseries\fontsize{18}{25}\selectfont '+text(title)+r'\\[9pt]}',
      r'{\fontsize{11.5}{15}\selectfont '+text(english)+'}',r'\end{center}',r'\vspace{5pt}',r'\noindent\textbf{摘要}\par',
      text(''.join(front.paragraphs[i].text for i in range(3,8))),r'\par\medskip\noindent\textbf{'+text(front.paragraphs[8].text)+'}',
      r'\section{引言}']
    header += [text(front.paragraphs[i].text)+'\n' for i in range(10,15)]
    (OUT/'main.tex').write_text('\n'.join(header)+'\n'+r'\input{body.tex}'+'\n'+r'\FloatBarrier\bibliographystyle{abbrvnat}\bibliography{references}'+'\n'+r'\end{document}'+'\n')
    (OUT/'body.tex').write_text(blocks_tex(body))
    sht=[r'\documentclass[11pt,a4paper]{article}',r'\input{preamble.tex}',r'\renewcommand{\thefigure}{S\arabic{figure}}',r'\renewcommand{\thetable}{S\arabic{table}}',r'\renewcommand{\theequation}{S\arabic{equation}}',
         r'\begin{document}',r'\begin{center}{\sffamily\bfseries\large 补充材料}\\[5pt]'+text(title.replace('\n',' '))+r'\end{center}',r'\vspace{5pt}']
    # SI refers to the printed main equation numbers, avoiding duplicate labels.
    rendered=blocks_tex(si,si=True)
    rendered=re.sub(r'(?:正文)?式~\\eqref\{eq:(\d+)\}',lambda m:'正文式（'+m.group(1)+'）',rendered)
    rendered=re.sub(r'\\ref\{fig:(\d+)\}',lambda m:m.group(1),rendered)
    (OUT/'supplement.tex').write_text('\n'.join(sht)+'\n'+rendered+'\n'+r'\end{document}'+'\n')
    metadata=dict(title=title,english_title=english,main_figures=sum(b['kind']=='figure' for b in body),supplement_figures=sum(b['kind']=='figure' for b in si),
      main_equations=sum(b['kind']=='eq' for b in body),supplement_equations=sum(b['kind']=='eq' for b in si),numerical_source='analysis.sqlite::observations',
      source_engine='XeLaTeX, native Chinese OpenType fonts, unicode-math, BibTeX/natbib',
      references=len(re.findall(r'@\w+\{', (OUT/'references.bib').read_text())),
      figures=[b['name'] for b in body+si if b['kind']=='figure'])
    (OUT/'source_manifest.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n')
    # Readable prose stays aligned with the canonical structured source.
    for rows,name in [(body,'论文正文.md'),(si,'补充材料.md')]:
        lines=['# '+title,'']
        if name=='论文正文.md':lines += [''.join(front.paragraphs[i].text for i in range(3,8)),'']+[front.paragraphs[i].text for i in range(10,15)]
        for b in rows:
            if b['kind'] in ['p','h1','h2']:lines.extend([('# ' if b['kind']=='h1' else '## ' if b['kind']=='h2' else '')+b['text'],''])
            elif b['kind'] in ['eq','display']:lines.extend(['$$',b['latex'],'$$',''])
            elif b['kind']=='figure':lines.extend([b['caption'],''])
        (ROOT/'manuscript'/name).write_text('\n'.join(lines)+'\n')
    print('Native LaTeX sources generated; 7 main and 13 supplementary figures.')

if __name__=='__main__':main()
