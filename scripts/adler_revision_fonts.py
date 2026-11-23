"""Prepare licensed, static font subsets for the book's actual source text."""
from pathlib import Path
import json,urllib.request
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools import subset
from adler_build import WORK,load_pages

folder=WORK/'assets/fonts';folder.mkdir(parents=True,exist_ok=True)
source=json.dumps(load_pages(),ensure_ascii=False,default=str)
source+=''.join((WORK/'review'/name).read_text(encoding='utf-8') for name in ['semantic-overrides.json','source-corrections.json'])
characters=source+''.join(chr(n) for n in range(32,592))+''.join(chr(n) for n in range(0x2000,0x2200))
for family,filename,weights in [('Serif','NotoSerifSC-VF.ttf',[400,600]),('Sans','NotoSansSC-VF.ttf',[400,600])]:
    license_url=f'https://raw.githubusercontent.com/google/fonts/main/ofl/noto{family.lower()}sc/OFL.txt'
    license_text=urllib.request.urlopen(license_url).read().decode('utf-8')
    (folder/f'{family}-OFL.txt').write_text(license_text,encoding='utf-8')
    for weight in weights:
        font=TTFont(Path('C:/Windows/Fonts')/filename)
        assert any('SIL Open Font License' in n.toUnicode() for n in font['name'].names if n.nameID==13)
        font=instantiateVariableFont(font,{'wght':weight},inplace=True)
        options=subset.Options();options.name_IDs=['*'];options.name_legacy=True;options.name_languages=['*']
        worker=subset.Subsetter(options=options);worker.populate(text=characters);worker.subset(font)
        for record in font['name'].names:
            value={1:f'Adler {family}',16:f'Adler {family}',2:'Regular' if weight==400 else 'Semibold',17:'Regular' if weight==400 else 'Semibold',4:f'Adler {family} {weight}',6:f'Adler{family}-{weight}',13:license_text}.get(record.nameID)
            if value is not None:record.string=value.encode(record.getEncoding(),errors='replace')
        target=folder/f'Adler{family}-{weight}.ttf';font.save(target)
        print(target.name,target.stat().st_size,flush=True)
