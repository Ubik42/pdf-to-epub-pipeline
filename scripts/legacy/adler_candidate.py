"""Build and check the complete candidate after page extraction and rescue finish.

This command does not publish. Assistant source and reader review remain required.
"""
from pathlib import Path
import json,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[2];WORK=ROOT/'work/adler-orchestration-zh'

def ready():
    pages=[]
    for folder in (WORK/'extraction/structured').glob('pages-*'):
        if (folder/'complete.json').is_file():
            pages.extend(p['page_idx']+1 for p in json.loads((folder/'structured_content.json').read_text(encoding='utf-8'))['pages'])
    for n in range(1,813):
        p=WORK/f'review/residual-text-v2/page-{n:04d}.json'
        if not p.exists() or not (WORK/f'source-scans/page-{n:04d}.display-fixed').exists():return False
        try:
            result=json.loads(p.read_text(encoding='utf-8'))
            if result['pdf_page']!=n or 'blocks' not in result:return False
        except (ValueError,KeyError):return False
    return sorted(pages)==list(range(1,813))

def main():
    while not ready():time.sleep(15)
    print('ALL 812 pages ready; build complete candidate',flush=True)
    subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts/adler_build.py')],cwd=ROOT,check=True)
    candidate=WORK/'exports/配器法教程（第三版·上下册）-自制EPUB校对稿.epub'
    subprocess.run([str(ROOT/'tools/java/jdk-21.0.12.1+1-jre/bin/java.exe'),'-jar',str(ROOT/'tools/epubcheck/epubcheck-5.4.0/epubcheck.jar'),str(candidate),'--json',str(WORK/'review/epubcheck.json')],check=True)
    subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts/adler_audit.py')],cwd=ROOT,check=True)
    print('COMPLETE candidate structural checks; source and reader review remain',flush=True)

if __name__=='__main__':main()
