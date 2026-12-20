"""Render a standalone historical demo from a clean fixture database, filtered by local permissions."""
import sqlite3,tempfile,contextlib,json
from pathlib import Path
import workflow
DEFAULT_DB = Path(__file__).resolve().parent/'state'/'local.sqlite3'

def render(path=None):
    root=Path(__file__).resolve().parent/'web'
    with tempfile.TemporaryDirectory() as f:
        db=Path(f)/'fresh.db';workflow.init(db)
        with contextlib.closing(sqlite3.connect(db)) as con:
            if path is not None or DEFAULT_DB.exists():
                uri = Path(path or DEFAULT_DB).resolve().as_uri() + '?mode=ro'
                with contextlib.closing(sqlite3.connect(uri, uri=True)) as staff:
                    staff.execute('BEGIN')
                    for doc in workflow.many(con, 'SELECT doc FROM revisions'):
                        visible = staff.execute('SELECT 1 FROM visible WHERE id=? AND v=1',
                                                (doc['id'],)).fetchone()
                        if not visible or not workflow.usable(staff, doc, 'manual', 'preview', 'export'):
                            con.execute('DELETE FROM visible WHERE id=?', (doc['id'],))
            data=workflow.public(con)
    s=(root/'reader.html').read_text()
    js=(root/'reader.js').read_text()
    left=js.index('const response=await fetch(')
    right=js.index('if(seq!==loadId)',left)
    js=js[:left]+'const payload='+json.dumps(data,ensure_ascii=False).replace('<','\\u003c')+';\n'+js[right:]
    s=s.replace('<link rel="stylesheet" href="/theme.css">','<style>'+(root/'theme.css').read_text()+'</style>')
    s=s.replace('<script src="/reader.js" defer></script>','').replace('</body>','<script>'+js+'</script></body>')
    assert '/api/' not in s and '/editor' not in s and 'IN-OFFLINE' not in s
    return s
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('output', nargs='?', type=Path, default=Path('reader-demo.html'))
    parser.add_argument('--db', type=Path)
    args=parser.parse_args()
    args.output.write_text(render(args.db),encoding='utf-8')
