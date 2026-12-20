import unittest
from datetime import date
from copy import deepcopy
import council, guard, launch
from test_guard import trade, doc
from test_desk import config


class Committee(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture=launch.make(launch.DEFAULT,{})

    def setUp(self):
        self.a,self.x=deepcopy(self.fixture)

    def test_complete(self):
        for c in self.a['council'].values():
            self.assertEqual(tuple(v['name'] for v in c['views']),council.NAMES)
            self.assertEqual(len(set(council.NAMES)),12)
        self.assertEqual(self.a['council']['GROVE']['action'],'AVOID')
        self.assertTrue(self.a['council']['ARUNA']['held'])

    def test_context(self):
        r=dict(available='2025-01-01',symbol='INDIA',metric='repo_change_bp',value=25,source='A')
        end=date(2025,1,10)
        rows=[r,dict(r,available='2025-01-11',value=-100),dict(r,available='2024-10-01')]
        self.assertEqual(list(council.context(rows,end,{}).values())[0][1],25)
        self.assertFalse(council.context([rows[-1]],end,{}))
        for bad in ([r,r],[dict(r,value='nan')],[dict(r,symbol='XYZ')],[dict(r,source='')]):
            with self.assertRaises(ValueError):
                council.context(bad,end,{})

    def test_import(self):
        p=config()
        a,x=launch.make(p,dict(p['files'],context=council.SCHEMA+'\n2025-05-30,TEST,institution_change_pp,-2,Statement\n'))
        c=a['council']['TEST']
        self.assertEqual(c['views'][5]['stance'],'CAUTION')
        self.assertEqual(c['views'][2]['stance'],'ABSTAIN')
        self.assertTrue(c['veto'])

    def test_positive_and_forensic_veto(self):
        a,x=self.a,self.x
        a['guard']['positions']=[]
        a['blocked']=False
        x['screen']['ARUNA']=('REVIEW','breakout')
        a['prices']['ARUNA']=list(range(1,320))
        council.attach(a,x)
        self.assertEqual(a['council']['ARUNA']['action'],'RESEARCH')
        a['facts']['ARUNA']['cfo']=-10
        council.attach(a,x)
        c=a['council']['ARUNA']
        self.assertGreaterEqual(sum(v['stance']=='SUPPORT' for v in c['views']),4)
        self.assertEqual(c['action'],'AVOID')
        self.assertEqual(next(r[1] for r in a['watch'] if r[0]=='ARUNA'),'HOLD BACK')

    def test_option_scope(self):
        a,x=self.a,self.x
        o=dict(a['options'][0],date=a['asof'],expiry='2030-01-01',skew_pp=9,symbol='ARUNA')
        a['options']=[o]
        council.attach(a,x)
        self.assertEqual(a['council']['ARUNA']['views'][7]['stance'],'CAUTION')
        self.assertEqual(a['council']['HELIO']['views'][7]['stance'],'ABSTAIN')

    def test_budget_overrides(self):
        a,x=self.a,self.x
        guard.bind(a,x,doc(trade(date=a['asof'],symbol='ARUNA',price=9999,review='2030-01-01')))
        c=a['council']['ARUNA']
        self.assertEqual(c['action'],'EXIT REVIEW')
        self.assertIn('Lost customer',c['views'][10]['reason'])

    def test_no_premature_grading(self):
        a=self.a
        council.track(a)
        self.assertNotIn('scorecard',a)
        a.update(demo=False,quality=[])
        council.track(a)
        state=a['scorecard']
        for i in range(10):
            a['days'].append('2030-01-%02d'%(i+1))
            a['asof']=a['days'][-1]
            for p in a['prices'].values():
                p.append(p[-1]*.99)
            council.track(a,state)
            self.assertFalse(state['groups'])
            state=a['scorecard']
        self.assertTrue(state['misses'])
        self.assertTrue(all(g['scored']==0 for g in state['groups'].values()))
        with self.assertRaises(ValueError):
            council.track(a,state)

    def test_prior_only_calibration(self):
        a=self.a
        a.update(demo=False,quality=[])
        key='Technical analyst|above|SUPPORT'
        old=dict(version=council.VERSION,groups={key:dict(n=30,up=15,errors=15,scored=0,brier_sum=0)},
                 pending={},skipped=0,misses=[])
        for s in ('ARUNA','GROVE'):
            old['pending'][s]=dict(date=a['days'][-11],close=a['prices'][s][-11],regime='above',
                                    stances=['ABSTAIN']*4+['SUPPORT']+['MIXED']*7)
        council.track(a,old)
        g=a['scorecard']['groups'][key]
        self.assertEqual((g['scored'],g['brier_sum']),(2,.5))
        self.assertEqual(old['groups'][key]['n'],30)
