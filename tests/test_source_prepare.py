import unittest
from control_center.source_prepare import prepare_route

class SourcePrepareTests(unittest.TestCase):
    def checker(self,source,mode,slug):
        return {"status":"detected","addon":{"slug":"repo_ha_bandwidth"}}
    def fetch(self,path,token):
        self.assertEqual(path,"/addons/repo_ha_bandwidth/info")
        return {"result":"ok","data":{"slug":"repo_ha_bandwidth","state":"started","ingress":True,"ingress_url":"/api/hassio_ingress/abcdefghijklmnop/","options":{"password":"secret"}}}
    def test_scoped_route(self):
        result=prepare_route("bandwidth","auto","",self.checker,self.fetch)
        self.assertEqual(result,{"slug":"repo_ha_bandwidth","path":"/api/hassio_ingress/abcdefghijklmnop/api/migration/prepare","header":"X-HA-Bandwidth-Migration"})
    def test_reject_external_and_stopped(self):
        for change in ({"ingress_url":"https://external.example/"},{"state":"stopped"},{"slug":"other"}):
            def fetch(path,token):
                result=self.fetch(path,token)
                result["data"].update(change)
                return result
            with self.assertRaises(ValueError):
                prepare_route("bandwidth","auto","",self.checker,fetch)

    def test_ingress_without_trailing_slash(self):
        def fetch(path,token):
            result=self.fetch(path,token)
            result["data"]["ingress_url"]=result["data"]["ingress_url"].rstrip("/")
            return result
        self.assertEqual(prepare_route("bandwidth","auto","",self.checker,fetch)["path"],"/api/hassio_ingress/abcdefghijklmnop/api/migration/prepare")
