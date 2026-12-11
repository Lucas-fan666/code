"""Render the final PDFs for page-by-page visual inspection."""
from pathlib import Path
import json
import fitz
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'qa/editorial_render'

def main():
    OUT.mkdir(exist_ok=True)
    overview=[]
    for stem,name in [('main','高阶从众_完整修订稿'),('supplement','高阶从众_补充材料')]:
        with fitz.open(ROOT/'manuscript'/(name+'.pdf')) as d:
            pages=[]
            for i,p in enumerate(d):
                pix=p.get_pixmap(matrix=fitz.Matrix(.9,.9),alpha=False)
                path=OUT/f'{stem}_{i+1:02d}.png';pix.save(path);pages.append(path)
                overview.append(dict(document=stem,page=i+1,text_characters=len(p.get_text()),images=len(p.get_images()),first_text=p.get_text().splitlines()[:3]))
            for start in range(0,len(pages),9):
                sheet=Image.new('RGB',(3*390,3*575),'#e5e7eb');draw=ImageDraw.Draw(sheet)
                for j,path in enumerate(pages[start:start+9]):
                    im=Image.open(path);im.thumbnail((374,536))
                    x=(j%3)*390+8;y=(j//3)*575+28
                    sheet.paste(im,(x,y));draw.text((x,y-20),f'{stem} p{start+j+1}',fill='black')
                sheet.save(OUT/f'{stem}_sheet_{start//9+1}.png')
            selected=[0,1,11,13,14,15,16] if stem=='main' else [0,1,2]
            for i in selected:
                if i<len(d):d[i].get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).save(OUT/f'{stem}_detail_{i+1:02d}.png')
    (ROOT/'qa/editorial_page_inventory.json').write_text(json.dumps(overview,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(rendered_pages=len(overview),directory=str(OUT)),ensure_ascii=False))

if __name__=='__main__':main()
