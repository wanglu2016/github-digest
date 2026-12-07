import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from collect import normalize, rank, pages

class Tests(unittest.TestCase):
    def test_event_types_and_rank(self):
        t=datetime(2026,12,6,tzinfo=timezone.utc)
        def event(id,typ,payload,actor,repo='a/b',days=0):
            return normalize({'id':id,'type':typ,'payload':payload,'repo':{'name':repo},'created_at':(t-timedelta(days=days)).isoformat()},actor)
        a=event(1,'CreateEvent',{'ref_type':'repository'},'a')
        b=event(2,'WatchEvent',{'action':'started'},'b')
        c=event(3,'PushEvent',{},'a','a/c',1)
        d=event(4,'WatchEvent',{'action':'started'},'c','old/repo',11)
        self.assertIsNone(event(5,'CreateEvent',{'ref_type':'branch'},'a'))
        out=rank([a,b,c,d],t-timedelta(days=10))
        self.assertEqual([x['repo'] for x in out],['a/b','a/c'])
        self.assertEqual(out[0]['actors'],['a','b'])
        self.assertEqual(out[0]['event_count'],2)
    @patch('collect.api')
    def test_pagination(self,api):
        api.side_effect=[[{'login':str(i)} for i in range(100)],[{'login':'last'}]]
        self.assertEqual(len(list(pages('/users/x/following',5))),101)
        self.assertEqual(api.call_count,2)
if __name__=='__main__': unittest.main()
