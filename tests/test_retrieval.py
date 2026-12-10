import unittest
from types import SimpleNamespace
from unittest.mock import patch,MagicMock
import json
from advising.retrieval import search
from advising.chat_planner import request_model

class RetrievalTests(unittest.TestCase):
    def test_school_and_year_isolation(self):
        docs=[dict(id=str(i),title='Finance requirements',school=school,year=year,url='https://bulletins.iu.edu/'+str(i),chunks=[dict(id=str(i)+':0',text='Finance major requires these courses.')]) for i,(school,year) in enumerate([('Kelley','2026-2027'),('Luddy','2026-2027'),('Kelley','2024-2025'),('GenEd','2026-2027')])]
        catalog=SimpleNamespace(program=lambda _:dict(school='Kelley',year='2026-2027'),bulletin_documents=docs)
        self.assertEqual({p['source_id'] for p in search(catalog,'p','finance')},{'0','3'})
        self.assertEqual(search(catalog,'p','unfindabletoken'),[])

    def test_major_search_does_not_mix_other_kelley_majors(self):
        from advising.catalog import Catalog
        c=Catalog()
        for major,code in [('Accounting','ACTGBSB'),('Management','MGMTBSB'),('Finance','FINBSB')]:
            p=next(p for p in c.programs.values() if p['title']==major and p['year']=='2026-2027')
            hits=search(c,p['id'],major+' major requirements electives')
            self.assertTrue(hits)
            for hit in hits:
                if '/Plan/Detail?' in hit['url']:self.assertIn('planCode='+code,hit['url'])

    def test_local_request_never_requires_or_sends_hosted_key(self):
        response=MagicMock();response.__enter__.return_value.read.return_value=json.dumps(dict(choices=[dict(finish_reason='stop',message=dict(content='Hello'))])).encode()
        with patch.dict('os.environ',{'LLM_PROVIDER':'local'},clear=True),patch('advising.chat_planner.urllib.request.urlopen',return_value=response) as send:
            request_model([],[],lambda:True)
        req=send.call_args.args[0]
        self.assertEqual(req.full_url,'http://127.0.0.1:8081/v1/chat/completions')
        self.assertIsNone(req.get_header('Authorization'))
        self.assertNotIn('reasoning_effort',json.loads(req.data))

    def test_local_endpoint_cannot_send_records_to_remote_host(self):
        with patch.dict('os.environ',{'LLM_PROVIDER':'local','LOCAL_LLM_URL':'http://example.com/chat'}),patch('advising.chat_planner.urllib.request.urlopen') as send:
            with self.assertRaises(ValueError):request_model([],[],lambda:True)
        send.assert_not_called()
