#!/usr/bin/env python
'''
A simple python based proxy for serving the viewer for the EPICS Archiver Appliance.
The EPICS archiver appliance bundles a copy of this viewer; however, use this proxy as a starting point if you want a separate deployment of the viewer.

If you are using Apache to front your appliances; you could use Apache to do a similar thing.

<Directory /location_where_you_have_a_copy_of_the/svg_viewer>
    Options None
    AllowOverride None
    Order allow,deny
    Allow from all
    ExpiresActive On
    ExpiresDefault "access plus 5 minutes"
</Directory>
Alias "/archiveviewer/retrieval/ui/viewer" "/location_where_you_have_a_copy_of_the/svg_viewer"
ProxyPassMatch "^/archiveviewer/retrieval/(data|bpl)/(.+)" balancer://archiver/$1/$2

The viewer URL then becomes http://your_web_server/archiveviewer/retrieval/ui/viewer/archViewer.html.
'''

import socketserver
import http.server
from urllib import request, parse, error
import argparse

# set default values for the port and URL
port = 16000
retrievalURL = 'http://localhost:17668/retrieval'

# set allowed paths (to avoid path/directory traversal security issues)
ALLOWED_PATHS = {'/retrieval/data/getData.qw': '/data/getData.qw', '/retrieval/bpl/getMatchingPVs': '/bpl/getMatchingPVs'}

class Proxy(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/retrieval/ui/viewer/'):
            filename = self.path[len('/retrieval/ui/viewer/'):].split('?')[0]
            # print(filename)
            self.path = filename
            http.server.SimpleHTTPRequestHandler.do_GET(self)
        else:
            parts = parse.urlsplit(self.path)
            target = ALLOWED_PATHS.get(parts.path)
            if target is None:
                self.send_error(404)
                return
            query = parse.urlencode(parse.parse_qsl(parts.query, keep_blank_values=True))
            proxiedurl = retrievalURL + target + '?' + query
            print(proxiedurl)
            try:
                upstream = request.urlopen(proxiedurl)
            except error.HTTPError as e:
                upstream = e
            except error.URLError:
                self.send_error(502)
                return
            with upstream:
                # send status line and headers
                self.send_response(upstream.status)
                self.send_header('Content-Type', upstream.headers.get('Content-Type', 'application/json'))
                self.end_headers()
                # stream the archiver's reply to the browser
                while chunk := upstream.read(64 * 1024):
                    self.wfile.write(chunk)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='A python based proxy for serving the viewer for the EPICS Archiver Appliance')
    parser.add_argument('port', type=int, help='Port that the proxy listens on')
    parser.add_argument('retrievalURL', help='The data retrieval URL (data_retrieval_url) for the appliance; for example, http://archiver.lab.edu:17668/retrieval')
    args = parser.parse_args()

    port = args.port
    retrievalURL = args.retrievalURL

    httpd = socketserver.ForkingTCPServer(('', port), Proxy)
    print("Listening on port", args.port, " and proxying", args.retrievalURL)
    httpd.serve_forever()
