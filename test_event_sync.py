import unittest,tempfile,json,time,sys
from pathlib import Path
from unittest.mock import patch,Mock
from concurrent.futures import Future
import follow as f
import event_sync as s
import shopvision as v
from history import infer
from coach import Coach

class Rules(unittest.TestCase):
    def test_group(self):
        self.assertEqual(f.parse('Player 1 chose cards [CARD.A, B,A]'),('group',('A','B','A')))
    def test_empty(self):self.assertEqual(s.chosen('Player 1 chose cards []'),())
    def test_bad(self):self.assertIsNone(s.chosen('Player 1 chose cards [A,]'))
    def test_bundle(self):
        self.assertEqual(s.bundle(['卡包 A+A+B','卡包 B+B+A'],['A','B','B']),1)
        self.assertIsNone(s.bundle(['卡包 A+B','卡包 B+A'],['A','B']))
    def test_bundle_history(self):
        self.assertEqual(infer(dict(labels=['卡包 A+B','卡包 C+D'],state=dict(g=[0,1])),{1:dict(player_stats=[dict(cards_gained=[dict(id='CARD.D'),dict(id='CARD.C')])])},[]),1)
    def test_bundle_screen(self):
        pos=v.pack_positions([['打击','护卫'],['打击','出击']],[('护卫',.3,.3),('打击',.4,.3),('出击',.6,.3)])
        self.assertEqual(v.pack_hit(pos,(.61,.35)),1)
        self.assertIsNone(v.pack_hit(pos,(.4,.33)))
    @patch('shopvision.time.monotonic',side_effect=[1+i*.01 for i in range(100)])
    def test_grid_frames(self,clock):
        cal=s.validate_grid(dict(board=[.2,.2,.8,.8],size=[3,3],tools={'小':[0,0,.1,.1],'大':[.1,0,.2,.1]}))
        b=v.Buttons();b.pool.shutdown();b.pool=Mock()
        def sample(value):
            b.tag=1;b.started=time.monotonic()
            b.future=Future();b.future.set_result(v.np.full((180,320),value,dtype=float))
            return b.grid(1,['小 (1,1)','大 (1,1)'],cal)
        sample(0);b.click=(time.monotonic(),(.15,.05));sample(0)
        b.click=(time.monotonic(),(.5,.5));self.assertIsNone(sample(0))
        self.assertIsNone(sample(90));self.assertEqual(sample(90),1)
        self.assertIsNone(sample(90))
    def test_dynamic(self):
        self.assertEqual(v.locate(['给他{Gold}金币','接受这颗{Relic}'],[('给他60金币',.5,.2),('接受这颗宝石',.5,.4)]),{0:(.5,.2),1:(.5,.4)})
    def test_overlap(self):
        self.assertEqual(v.locate(['给他{Relic}','给他{Potion}'],[('给他物品',.5,.2)]),{})
    def test_potion_order(self):
        self.assertEqual(v.locate(['放入{Rarity}药水']*2,[('放入普通药水',.6,.7),('放入普通药水',.6,.4)]),{0:(.6,.4),1:(.6,.7)})
    def test_loop_text(self):
        k='SLIPPERY_BRIDGE.pages.HOLD_ON_LOOP'
        self.assertIsNone(v.branch([k+'.options.HOLD_ON_LOOP'],f.events,[f.events[k+'.description']]))
    @patch('shopvision.time.monotonic',side_effect=[1+i*.01 for i in range(100)])
    def test_loop_click(self,clock):
        b=v.Buttons();b.pool.shutdown();b.pool=Mock()
        k='SLIPPERY_BRIDGE.pages.HOLD_ON_LOOP.options.HOLD_ON_LOOP'
        def sample(hp):
            b.tag=1;b.started=time.monotonic()
            b.future=Future();b.future.set_result([('再撑一会',.6,.45),(f'{hp}/70',.1,.04)])
            return b.poll(1,['再撑一会'],[k],f.events,hp=(60,70))
        self.assertIsNone(sample(60))
        b.click=(time.monotonic(),(.6,.45))
        self.assertIsNone(sample(60));self.assertIsNone(sample(58))
        self.assertEqual(sample(58),0)
        self.assertIsNone(sample(58));self.assertIsNone(sample(58))
    def test_grid(self):
        cal=s.validate_grid(dict(board=[.2,.2,.8,.8],size=[3,3],tools={'小':[0,0,.1,.1],'大':[.1,0,.2,.1]}))
        labels=['小 (1,1)','大 (1,1)']
        self.assertEqual(s.grid_action(labels,cal,(.5,.5),'大'),1)
        self.assertIsNone(s.grid_action(labels,cal,(.5,.5),None))
        self.assertIsNone(s.grid_action(labels,cal,(.8,.8),'大'))
        with self.assertRaises(ValueError):s.validate_grid(dict(cal,board=[0,0,.5,.5]))
    def test_reload_reject(self):
        save=dict(rng=dict(seed='X'),visited_map_coords=[dict(col=2,row=3)],current_act_index=1)
        r=[dict(source='MapVote coord: (2, 3)',act=0)]
        self.assertIsNone(s.rewind(r,5,'X',save))
        self.assertIsNone(s.rewind(r,5,'Y',save))
    def test_repeat_history(self):
        k='EV.pages.LOOP.options.A'
        frame=dict(labels=[k],state=dict(g=[0,1]))
        history={1:dict(rooms=[],player_stats=[dict(event_choices=[dict(title=dict(key=k+'.title'))]*2)])}
        self.assertEqual(infer(frame,history,[k]),0)
        self.assertIsNone(infer(frame,history,[k,k]))

class Engine(unittest.TestCase):
    def test_saved_copy(self):
        fixture=json.loads((Path(__file__).parent/'fixtures/defy-selection.json').read_bytes())
        c=Coach(fixture['seed'],fixture['ascension'])
        try:
            for index in fixture['actions']:
                c.step(index)
            ids=[i for i,x in enumerate(c.o.labels) if x=='选 DEFY']
            self.assertEqual(len(ids),2)
            self.assertIsNone(s.selection_path(c,('DEFY',)))
            for i in ids:
                with s.checkpoint(c,9):
                    c.step(i);expected=s.player(c)
                self.assertEqual(s.selection_path(c,('DEFY',),expected),[i])
        finally:c.env.close()
    def test_real_multi(self):
        c=Coach('P9GU6USZKTQN',6)
        try:
            c.step(next(i for i,x in enumerate(c.o.labels) if x.endswith('PRECARIOUS_SHEARS')))
            orig=c.o.labels.copy()
            ids=('BODYGUARD','UNLEASH')
            self.assertIsNone(s.selection_path(c,('BODYGUARD','MISSING')))
            path=s.selection_path(c,ids)
            self.assertEqual(c.o.labels,orig)
            self.assertEqual(len(path),2)
            for i,id in zip(path,ids):
                self.assertEqual(c.o.labels[i],'选 '+id);c.step(i)
            self.assertTrue(all(x.startswith('→') for x in c.o.labels))
        finally:c.env.close()
    def test_production_loop(self):
        seed='P9GU6USZKTQN'
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);log=d/'synthetic.log';journal=d/'journal'
            log.write_text('Embarking on a singleplayer NECROBINDER run. Ascension: 6 Seed: '+seed+'\n')
            def add(line):
                with log.open('a') as fp:fp.write(line+'\n')
            h=Mock();h.read.return_value={};h.settled.return_value=None;h.stamp=1
            h.save=dict(rng=dict(seed=seed),current_act_index=0,visited_map_coords=[dict(col=3,row=1)])
            make=lambda:Coach(seed,6)
            with patch.multiple(f,D=d,LOG=log,journal=journal,seed=seed,restore=make,History=lambda _:h),patch.object(sys,'argv',['test','--from-start']),patch('compact.card'),patch.object(v.Buttons,'poll',return_value=None),patch.object(v.Buttons,'mouse'),patch.object(v,'capture',side_effect=AssertionError('capture forbidden')):
                c=make()
                try:
                    app=f.Follow(Mock(),c)
                    add('Player 1 chose cards [BODYGUARD, UNLEASH]')
                    add('MapVote (gen: 1 coord: (3, 1))')
                    app.poll();self.assertIsNone(app.block)
                    self.assertTrue(app.f['state']['g'][8])
                    before=app.f['state'];app.manual(0)
                    add('Continuing Standard run with character: CHARACTER.NECROBINDER')
                    app.poll();self.assertIsNone(app.block)
                    self.assertEqual(before,app.f['state'])
                    self.assertEqual(f.rows()[-1]['source'],'verified room reload')
                    self.assertTrue(list(d.glob('*.bak')))
                    app.poll();self.assertEqual(before,app.f['state'])
                finally:c.env.close()
if __name__=='__main__':unittest.main(verbosity=2)
