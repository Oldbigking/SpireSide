import unittest
from pilot import confirm
from campaign import next_character, ASC
from verified_screens import choose, received

class StrictExecution(unittest.TestCase):
    def test_only_exact_slot_and_card(self):
        line='Player 1 playing card BLIGHT_STRIKE (targeting 树枝史莱姆（小） (index 2))'
        self.assertTrue(confirm(line,'BLIGHT_STRIKE','2'))
        self.assertTrue(confirm(line,'BLIGHT_STRIKE','2','树枝史莱姆（小）'))
        self.assertFalse(confirm(line,'BLIGHT_STRIKE','2','偷窃草蜢'))
        self.assertFalse(confirm(line,'BLIGHT_STRIKE','3'))
        self.assertFalse(confirm(line,'STRIKE_NECROBINDER','2'))
        self.assertFalse(confirm(line,'BLIGHT_STRIKE',''))
        self.assertFalse(confirm(line+'\n'+line,'BLIGHT_STRIKE','2'))
        self.assertFalse(confirm(line+'\nMonster X performing move Y',None,None))
    def test_no_fallback_to_skip(self):
        f={'state':{'d':5},'best':0,'labels':['领 卡牌奖励','离开']}
        self.assertIsNone(choose(f,[('搜刮！',388,120),('跳过',700,345)]))
    def test_wrong_item_never_confirms(self):
        self.assertFalse(received(dict(type='take',id='DEFEND_NECROBINDER'),'obtained CARD.SOMETHING_ELSE from card reward',[]))
    def test_retries(self):
        rows=[dict(role='FOOL',won=False,abandoned=False)]*3
        self.assertEqual(next_character(rows),'FOOL')
        self.assertEqual(next_character(rows+rows[:1]),'NECROBINDER')
        self.assertIsNone(next_character([dict(role=r,won=False,abandoned=False) for r in ASC for _ in range(4)]))
if __name__=='__main__':unittest.main()
