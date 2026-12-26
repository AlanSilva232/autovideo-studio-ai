import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest import mock

import web_app


class WebSecurityTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), web_app.StudioHandler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.port = self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(method, path, body=body, headers=headers or {})
        res = conn.getresponse()
        data = res.read().decode("utf-8", "replace")
        conn.close()
        return res.status, data

    def post(self, payload, path="/api/videos/delete", **headers):
        headers = {"Content-Type": "application/json", **headers}
        return self.request("POST", path, json.dumps(payload), headers)

    def test_rejects_foreign_origin_host_and_content_type(self):
        with mock.patch.object(web_app, "_delete_video_folder") as delete:
            self.assertEqual(self.post({}, Origin="https://site-malicioso.example")[0], 403)
            self.assertEqual(self.post({}, Origin="null")[0], 403)
            self.assertEqual(self.post({}, Host="rebind.example")[0], 403)
            self.assertEqual(self.post({}, **{"Content-Type": "text/plain"})[0], 415)
            delete.assert_not_called()
        self.assertEqual(self.request("GET", "/api/status", headers={"Host": "rebind.example"})[0], 403)

    def test_accepts_the_panel_itself(self):
        with mock.patch.object(web_app, "_delete_video_folder", return_value={"ok": True}) as delete:
            status, _ = self.post({"folder": "x"}, Origin=f"http://127.0.0.1:{self.port}")
            self.assertEqual(status, 200)
            delete.assert_called_once()

    def test_unknown_profile_never_falls_back(self):
        with mock.patch.object(web_app, "_delete_video_folder") as delete:
            for key in ("profile_id", "source_profile_id", "target_profile_id"):
                self.assertEqual(self.post({key: "nao_existe", "folder": "x"})[0], 404)
            delete.assert_not_called()

    def test_oauth_error_is_escaped(self):
        status, body = self.request("GET", "/oauth/tiktok/callback?error=%3Cscript%3E1%3C/script%3E")
        self.assertEqual(status, 400)
        self.assertNotIn("<script>", body)

    def test_sibling_folder_is_not_served(self):
        with mock.patch.object(web_app.StudioHandler, "_serve_video_file") as serve:
            status, _ = self.request("GET", "/output/..%2Foutput_backup%2Fv.mp4")
            self.assertEqual(status, 404)
            serve.assert_not_called()


if __name__ == "__main__":
    unittest.main()
