"""Render a standalone historical demo from a clean fixture database, never from staff data."""
import sqlite3,tempfile,contextlib,json
from pathlib import Path
import workflow
def render():
    root=Path(__file__).resolve().parent/'web'
    with tempfile.TemporaryDirectory() as f:
        db=Path(f)/'fresh.db';workflow.init(db)
        with contextlib.closing(sqlite3.connect(db)) as con:data=workflow.public(con)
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
    import sys
    Path(sys.argv[1] if len(sys.argv)>1 else 'reader-demo.html').write_text(render(),encoding='utf-8')
