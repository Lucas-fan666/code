"""Replace rendered plot images with the exact vector sources; keep the mechanism artwork."""
from pathlib import Path
import argparse,json
import fitz
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn

def finalize(rendered,docx,names,figures,output,review_dir=None):
    rendered,docx,figures,output=map(Path,[rendered,docx,figures,output])
    document=Document(docx)
    if len(document.inline_shapes)!=len(names):raise RuntimeError('DOCX drawing count mismatch')
    used_ids={h.get(qn('r:id')) for h in document.element.xpath('.//w:hyperlink')}
    original_links={v.target_ref for key,v in document.part.rels.items() if key in used_ids and v.reltype==RT.HYPERLINK}
    pdf=fitz.open(rendered);before=[p.get_text() for p in pdf]
    count=0;placements=[]
    for page in pdf:
        positions=page.get_image_info(xrefs=True)
        for position in positions:
            if count>=len(names):raise RuntimeError('More rendered images than authored figures')
            name=names[count];count+=1
            rect=fitz.Rect(position['bbox']);native=figures/(name+'.pdf')
            if not page.rect.contains(rect):raise RuntimeError('Figure outside page')
            vector=native.exists()
            if vector:
                page.add_redact_annot(rect,fill=(1,1,1),cross_out=False)
                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_REMOVE,graphics=0,text=fitz.PDF_REDACT_TEXT_NONE)
                with fitz.open(native) as source:page.show_pdf_page(rect,source,0,keep_proportion=True,overlay=True)
            placements.append(dict(page=page.number+1,name=name,vector_source=vector,bbox=list(rect)))
        if before[page.number] not in page.get_text():raise RuntimeError('Body text changed during vector insertion')
    if count!=len(names):raise RuntimeError('Missing rendered figures')
    pdf.set_metadata(dict(pdf.metadata,title=document.core_properties.title,subject=document.core_properties.subject))
    if output.exists():output.unlink()
    pdf.save(output,garbage=4,deflate=True);pdf.close()
    with fitz.open(output) as result:
        result_links={v['uri'] for p in result for v in p.get_links() if v.get('uri')}
        if result_links!=original_links:raise RuntimeError('External reference links changed')
        for i,page in enumerate(result):
            if before[i] not in page.get_text():raise RuntimeError('Saved PDF body mismatch')
            if review_dir:
                folder=Path(review_dir);folder.mkdir(exist_ok=True,parents=True)
                page.get_pixmap(matrix=fitz.Matrix(1200/page.rect.width,1200/page.rect.width)).save(folder/f'page-{i+1}.png')
        pages=len(result)
    report=dict(status='passed',pages=pages,inline_drawings=len(names),
        vector_plot_insertions=sum(p['vector_source'] for p in placements),
        retained_raster_artwork=[p['name'] for p in placements if not p['vector_source']],
        references=len([p for p in document.paragraphs if p.style.name=='Manuscript Reference']),
        preserved_external_links=len(original_links),native_equations=len(document.element.xpath('.//m:oMath')),
        body_text_preserved=True,placements=placements)
    output.with_suffix('.validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='placements'},ensure_ascii=False))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('rendered',type=Path);p.add_argument('docx',type=Path)
    p.add_argument('figure_names',type=Path);p.add_argument('figure_dir',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--review-dir',type=Path);args=p.parse_args()
    data=json.loads(args.figure_names.read_text())
    names=[r['name'] for r in data if r['kind']=='figure'] if isinstance(data[0],dict) else data
    finalize(args.rendered,args.docx,names,args.figure_dir,args.output,args.review_dir)
