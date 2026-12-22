import http.server,os,sys
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
os.chdir('/home/claude/work/n3d'); H.extensions_map['.js']='text/javascript'
http.server.ThreadingHTTPServer(('127.0.0.1',8766),H).serve_forever()
