"""Launch the separate local preview and desk in the system browser."""
import threading,webbrowser
from server import start, ROOT
if __name__ == '__main__':
    folder=ROOT/'state'
    folder.mkdir(mode=0o700,exist_ok=True)
    r,w=start(folder/'local.sqlite3')
    try:
        for u in [r.origin,w.origin+'/editor',w.origin+'/research']:print(u,flush=True)
        for url in (r.origin,w.origin+'/editor'):webbrowser.open_new_tab(url)
        print('只在本机运行，关闭窗口或按 Ctrl+C 停止。',flush=True)
        threading.Event().wait()
    except KeyboardInterrupt:pass
    finally:
        for srv in [r,w]:srv.shutdown();srv.server_close()
